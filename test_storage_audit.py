import json
import tempfile
import unittest
from pathlib import Path
from openrag import Passage
from storage import Store
from auditor import check_citations, audit_answer
from workspace import Workspace
from ocr_adapter import read_ocr_result, DeepSeekOCR


class StorageAuditTests(unittest.TestCase):
    def test_snapshot_persists_and_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"db.sqlite"
            a=Passage("a",0,4,"tree")
            s=Store(path)
            s.replace("one",[a])
            s.replace("two",[a])
            s.replace("one",[])
            self.assertEqual(Store(path).load("one"),[])
            self.assertEqual(Store(path).load("two"),[a])

    def test_embedding_cache(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"db.sqlite"
            calls=[]
            def fake(texts,model):
                calls.append((texts,model))
                return [[1.0,2.0] for _ in texts]
            self.assertEqual(Store(path).cached_embed(["a","a"],"m",fake),[[1.0,2.0]]*2)
            Store(path).cached_embed(["a"],"m",fake)
            Store(path).cached_embed(["a"],"other",fake)
            self.assertEqual(calls,[ (["a"],"m"),(["a"],"other")])

    def test_workspace_refresh(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); docs=root/"docs";docs.mkdir()
            (docs/"a.txt").write_text("Saturn has rings")
            w=Workspace(docs,root/"index.sqlite")
            self.assertEqual(w.refresh(),1)
            self.assertEqual(w.ask("Saturn")["evidence"][0]["source"],"a.txt")
            (docs/"a.txt").unlink()
            self.assertEqual(w.refresh(),0)
            self.assertEqual(w.ask("Saturn")["evidence"],[])

    def test_citations(self):
        hits=[(Passage("a",0,4,"tree"),1)]
        self.assertEqual(check_citations("Tree [2]",hits)["invalid"],[2])
        self.assertEqual(check_citations("Tree",hits)["status"],"unverified")
        self.assertFalse(check_citations("Tree [1]",hits)["grounding_verified"])

    def test_audit_quotes(self):
        hits=[(Passage("a",0,4,"tree"),1)]
        judge=lambda _:json.dumps({"verdict":"supported","claims":[{"evidence_id":1,"quote":"tree","claim":"tree"}]})
        self.assertEqual(audit_answer("What?","Tree [1]",hits,judge)["judgment"],"supported")
        self.assertEqual(audit_answer("What?","Tree [1]",hits,lambda _:judge("").replace('"quote": "tree"','"quote": "ocean"'))["judgment"],"uncertain")
        self.assertEqual(audit_answer("What?","Tree [1]",hits,lambda _:"not JSON")["judgment"],"uncertain")

    def test_ocr_requires_local_approval(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"result.mmd";p.write_text("Scanned evidence",encoding="utf-8")
            self.assertEqual(read_ocr_result(p),"Scanned evidence")
            with self.assertRaises(ValueError):
                DeepSeekOCR(d)
            with self.assertRaises(ValueError):
                DeepSeekOCR(d,allow_reviewed_code=True)
