import base64
import json
import tempfile
import unittest
from types import SimpleNamespace
from studio_library import Library
from research_tools import preview_document
from model_manager import ModelManager
from benchmark_auditor import evaluate


class BetaTests(unittest.TestCase):
    def test_context_and_thread_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Library(d); a=lib.create("A")
            lib.upload(a,"source.txt",base64.b64encode(b"Saturn has rings.").decode())
            r=lib.ask(a,"Saturn")
            follow=lib.ask(a,"Tell me more",thread=r["thread"],followup=True)
            self.assertTrue(follow["evidence"])
            other=lib.ask(a,"Tell me more",followup=True)
            self.assertEqual(other["evidence"],[])
            self.assertNotEqual(other["thread"],r["thread"])
            self.assertEqual(Library(d).history(a)[1]["thread"],r["thread"])

    def test_preview_and_export_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Library(d); a=lib.create("A"); b=lib.create("B")
            lib.upload(a,"source.txt",base64.b64encode(b"Saturn has rings.").decode())
            self.assertIn("Saturn",preview_document(lib,a,"source.txt")["parts"][0]["text"])
            with self.assertRaises(ValueError):preview_document(lib,b,"source.txt")
            with self.assertRaises(ValueError):preview_document(lib,a,"../source.txt")
            lib.ask(a,"Saturn")
            i=lib.history(a)[0]["id"]
            report=lib.report(a,i)
            self.assertIn("Source evidence",report);self.assertIn("Saturn",report)
            with self.assertRaises(ValueError):lib.report(b,i)

    def test_model_manager_allowlist(self):
        calls=[];loaded=[]
        def runner(argv,**kw):
            calls.append(argv)
            if argv[1]=="load":
                loaded.append({"identifier":"audit","modelKey":"local-model"})
            return SimpleNamespace(returncode=0,stdout=json.dumps(loaded))
        m=ModelManager({"audit":"local-model"},runner=runner,executable="lms")
        m.ensure("audit");m.ensure("audit")
        self.assertEqual(sum(x[1]=="load" for x in calls),1)
        self.assertIn("off",next(x for x in calls if x[1]=="load"))
        with self.assertRaises(RuntimeError):m.ensure("not-approved")

    def test_benchmark_blocks_false_accepts(self):
        def judge(payload):
            d=json.loads(payload)
            return json.dumps({"verdict":"supported","claims":[{"evidence_id":1,"quote":d["evidence"][0]["text"],"claim":"test"}]})
        r=evaluate(judge)
        self.assertEqual(r["false_accepts"],0)
        self.assertGreater(r["uncertain"],0)
        self.assertEqual(r["total"],10)
