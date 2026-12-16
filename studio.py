"""Local-only document studio server. Never bind this interface to a public address."""
import argparse
import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from studio_library import Library
from model_manager import ModelManager
from research_tools import preview_document

ASSETS={"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),"/style.css":("style.css","text/css")}


def make_handler(library, token, port, models, embedding, auditor, nomic, manager=None):
    lock=Lock()
    class Handler(BaseHTTPRequestHandler):
        def respond(self,data,mime="application/json",status=200):
            if mime=="application/json":
                data=json.dumps(data,ensure_ascii=False)
            data=data.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(data)
        def host_ok(self):
            return self.headers.get("Host") in (f"localhost:{port}",f"127.0.0.1:{port}")
        def do_GET(self):
            if not self.host_ok():
                self.send_error(403);return
            if self.path not in ASSETS:
                self.send_error(404);return
            name,mime=ASSETS[self.path]
            data=(Path(__file__).parent/"studio_web"/name).read_text(encoding="utf-8")
            self.respond(data.replace("__TOKEN__",token) if name=="index.html" else data,mime)
        def do_POST(self):
            origin=self.headers.get("Origin")
            supplied=self.headers.get("X-OpenRAG-Token","")
            if not self.host_ok() or origin not in (f"http://localhost:{port}",f"http://127.0.0.1:{port}") or not secrets.compare_digest(supplied,token):
                self.send_error(403);return
            try:
                n=int(self.headers.get("Content-Length","0"))
                maxsize=14*1024*1024 if self.path=="/api/upload" else 32768
                if not 0<n<=maxsize:
                    raise ValueError("Request too large or empty.")
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError("Expected JSON object.")
                with lock:
                    ident=data.get("library")
                    if self.path=="/api/catalog":
                        result={"libraries":library.collections(),"models":models,"embedding":bool(embedding),"auditor":bool(auditor),"auditor_model":auditor}
                    elif self.path=="/api/create":
                        result={"id":library.create(data.get("name"))}
                    elif self.path=="/api/library":
                        result={"files":library.files(ident),"history":library.history(ident)}
                    elif self.path=="/api/preview":
                        result=preview_document(library,ident,data.get("name"))
                    elif self.path=="/api/report":
                        result={"markdown":library.report(ident,data.get("entry"))}
                    elif self.path=="/api/upload":
                        result=library.upload(ident,data.get("name"),data.get("content"))
                    elif self.path=="/api/clear-history":
                        library.clear_history(ident);result={"ok":True}
                    elif self.path=="/api/ask":
                        model=data.get("model") or None
                        if model and model not in models:
                            raise ValueError("Model not permitted by local configuration.")
                        use_auditor=data.get("audit") is True
                        if use_auditor and (not auditor or not model or auditor==model):
                            raise ValueError("A distinct configured auditor and generator are required.")
                        if manager:
                            for alias in (model,embedding if data.get("hybrid") is True else None,auditor if use_auditor else None):
                                manager.ensure(alias)
                        result=library.ask(ident,data.get("question"),model,
                            embedding if data.get("hybrid") is True else None,
                            auditor if use_auditor else None,nomic,thread=data.get('thread'),followup=data.get('followup') is True)
                    else:
                        self.send_error(404);return
                self.respond(result)
            except ValueError as e:
                self.respond({"error":str(e)},status=400)
            except Exception:
                self.respond({"error":"Local operation failed. Check the document or model service."},status=500)
    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",default="private_documents/studio")
    p.add_argument("--port",type=int,default=8799)
    p.add_argument("--model",action="append",default=[])
    p.add_argument("--embedding-model")
    p.add_argument("--auditor-model")
    p.add_argument("--nomic-prefix",action="store_true")
    p.add_argument("--managed-model",action="append",default=[],help="Explicit alias=installed-model-key; CPU helper loading on demand")
    p.add_argument("--postgres",action="store_true")
    p.add_argument("--embedding-dimensions",type=int,default=768)
    a=p.parse_args()
    managed={}
    for item in a.managed_model:
        if "=" not in item:
            p.error("Managed model must be alias=key")
        alias,key=item.split("=",1)
        if alias not in set(a.model+[a.auditor_model,a.embedding_model]):
            p.error("Managed alias must be explicitly configured")
        managed[alias]=key
    postgres=None
    if a.postgres:
        from postgres_store import PostgresStore
        dsn=os.environ.get("OPENRAG_POSTGRES_DSN")
        if not dsn:
            p.error("Set a dedicated OPENRAG_POSTGRES_DSN")
        postgres=PostgresStore(dsn,a.embedding_dimensions)
        postgres.initialize()
    handler=make_handler(Library(a.data,postgres=postgres),secrets.token_urlsafe(32),a.port,a.model,a.embedding_model,a.auditor_model,a.nomic_prefix,ModelManager(managed) if managed else None)
    with ThreadingHTTPServer(("127.0.0.1",a.port),handler) as server:
        print(f"OpenRAG Studio: http://127.0.0.1:{a.port}",flush=True)
        server.serve_forever()


if __name__=="__main__":
    main()
