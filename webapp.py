"""Local-only OpenRAG research interface. Run with a chosen document directory."""
import argparse
import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from workspace import Workspace


def make_handler(workspace, options, token, port):
    lock = Lock()
    class Handler(BaseHTTPRequestHandler):
        def send_body(self, data, kind, status=200):
            if isinstance(data,str):
                data=data.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def valid_host(self):
            return self.headers.get("Host") in {f"127.0.0.1:{port}",f"localhost:{port}"}

        def do_GET(self):
            if not self.valid_host():
                self.send_error(403)
                return
            assets={"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),
                    "/style.css":("style.css","text/css")}
            if self.path not in assets:
                self.send_error(404)
                return
            name,kind=assets[self.path]
            body=(Path(__file__).parent/"web"/name).read_text(encoding="utf-8")
            if name=="index.html":
                body=body.replace("__SESSION_TOKEN__",token)
            self.send_body(body,kind+"; charset=utf-8")

        def do_POST(self):
            if not self.valid_host() or self.headers.get("Origin") not in {f"http://127.0.0.1:{port}",f"http://localhost:{port}"} or not secrets.compare_digest(self.headers.get("X-OpenRAG-Token",""),token):
                self.send_error(403)
                return
            if self.path not in {"/api/search","/api/refresh"}:
                self.send_error(404)
                return
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=32768:
                    raise ValueError("Invalid request size")
                request=json.loads(self.rfile.read(length))
                with lock:
                    if self.path=="/api/refresh":
                        result={"count":workspace.refresh()}
                    else:
                        question=request.get("question","")
                        if not isinstance(question,str):
                            raise ValueError("Invalid question")
                        result=workspace.ask(question,**options)
                self.send_body(json.dumps(result),"application/json")
            except (ValueError,TypeError,KeyError):
                self.send_body(json.dumps({"error":"Invalid request or document data."}),"application/json",400)
            except Exception:
                self.send_body(json.dumps({"error":"Local operation failed. Inspect the server and model configuration."}),"application/json",500)
    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory")
    p.add_argument("--db",default="private_documents/index.sqlite")
    p.add_argument("--port",type=int,default=8798)
    p.add_argument("--postgres",action="store_true",help="Use an explicitly configured dedicated PostgreSQL database")
    p.add_argument("--embedding-dimensions",type=int,default=768)
    p.add_argument("--model")
    p.add_argument("--embedding-model")
    p.add_argument("--nomic-prefix",action="store_true")
    p.add_argument("--auditor-model")
    a=p.parse_args()
    if a.auditor_model and (not a.model or a.model==a.auditor_model):
        p.error("Specify distinct generator and auditor models")
    store=None
    if a.postgres:
        from postgres_store import PostgresStore
        dsn=os.environ.get('OPENRAG_POSTGRES_DSN')
        if not dsn:
            p.error('Set OPENRAG_POSTGRES_DSN for your dedicated OpenRAG database')
        store=PostgresStore(dsn,a.embedding_dimensions)
        store.initialize()
    workspace=Workspace(a.directory,a.db,store=store)
    print("Indexed",workspace.refresh(),"passages",flush=True)
    options=dict(model=a.model,embedding_model=a.embedding_model,nomic_prefix=a.nomic_prefix,
                 auditor_model=a.auditor_model)
    handler=make_handler(workspace,options,secrets.token_urlsafe(32),a.port)
    with ThreadingHTTPServer(("127.0.0.1",a.port),handler) as server:
        print(f"OpenRAG: http://127.0.0.1:{a.port}",flush=True)
        server.serve_forever()


if __name__=="__main__":
    main()
