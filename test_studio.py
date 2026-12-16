import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from studio_library import Library
from studio import make_handler
from auditor import audit_answer
from openrag import Passage


def enc(s):
    return base64.b64encode(s.encode()).decode()


class StudioTests(unittest.TestCase):
    def test_library_isolation_and_history_restart(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Library(d)
            a=lib.create("Astronomy")
            b=lib.create("Botany")
            lib.upload(a,"planet.txt",enc("Saturn has rings."))
            lib.upload(b,"plant.md",enc("Plants need water."))
            r=lib.ask(a,"Saturn")
            self.assertEqual(r["evidence"][0]["source"],"planet.txt")
            self.assertEqual(lib.ask(b,"Saturn")["evidence"],[])
            reopened=Library(d)
            self.assertEqual(reopened.history(a)[0]["question"],"Saturn")
            self.assertEqual(len(reopened.files(b)),1)
            reopened.clear_history(a)
            self.assertEqual(reopened.history(a),[])
            self.assertEqual(len(reopened.history(b)),1)

    def test_upload_guards(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Library(d); a=lib.create("A")
            for name in ("../escape.txt","CON.txt","test.exe","foo/bar.txt",".hidden.txt","a.txt "):
                with self.subTest(name=name),self.assertRaises(ValueError):
                    lib.upload(a,name,enc("hello"))
            with self.assertRaises(ValueError):lib.upload(a,"bad.txt","***")
            lib.upload(a,"good.txt",enc("first"))
            with self.assertRaises(ValueError):lib.upload(a,"good.txt",enc("second"))
            with self.assertRaises(ValueError):lib.files("../")
            with self.assertRaises(ValueError):lib.create("A")
            self.assertEqual(lib.files(a)[0]["name"],"good.txt")

    def test_fenced_audit_json(self):
        hits=[(Passage("a",0,4,"tree"),1)]
        data={"verdict":"supported","claims":[{"evidence_id":1,"quote":"tree","claim":"tree"}]}
        fence=chr(96)*3
        r=audit_answer("What?","Tree [1]",hits,lambda _: fence+"json\n"+json.dumps(data)+"\n"+fence)
        self.assertEqual(r["judgment"],"supported")

    def test_http_workflow_and_security(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Library(d)
            server=ThreadingHTTPServer(("127.0.0.1",0),None)
            port=server.server_port; token="test-token"
            server.RequestHandlerClass=make_handler(lib,token,port,["approved"],None,None,False)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            base=f"http://127.0.0.1:{port}"
            def post(route,payload,origin=base,secret=token):
                req=urllib.request.Request(base+"/api/"+route,data=json.dumps(payload).encode(),
                    headers={"Origin":origin,"X-OpenRAG-Token":secret,"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=5) as r:return json.load(r)
            try:
                with urllib.request.urlopen(base,timeout=5) as r:
                    self.assertIn(b"Lionheart OpenRAG Studio",r.read())
                for route in ("/app.js","/style.css"):
                    with urllib.request.urlopen(base+route,timeout=5) as r:self.assertEqual(r.status,200)
                ident=post("create",{"name":"Test"})["id"]
                post("upload",{"library":ident,"name":"source.txt","content":enc("Saturn has rings")})
                result=post("ask",{"library":ident,"question":"Saturn"})
                self.assertEqual(result["evidence"][0]["source"],"source.txt")
                self.assertEqual(len(post("library",{"library":ident})["history"]),1)
                for kwargs in ({"origin":"https://example.invalid"},{"secret":"wrong"}):
                    with self.assertRaises(urllib.error.HTTPError) as e:post("catalog",{},**kwargs)
                    self.assertEqual(e.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as e:
                    post("ask",{"library":ident,"question":"Saturn","model":"not-allowed"})
                self.assertEqual(e.exception.code,400)
            finally:
                server.shutdown();server.server_close();thread.join()
