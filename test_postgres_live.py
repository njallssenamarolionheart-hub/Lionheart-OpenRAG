"""Opt-in live database tests: only against an explicitly designated test database."""
import os
import unittest
import uuid
from openrag import Passage


@unittest.skipUnless(os.environ.get("OPENRAG_TEST_POSTGRES_DSN"),"dedicated pgvector test database not configured")
class PgvectorIntegration(unittest.TestCase):
    def test_roundtrip(self):
        from postgres_store import PostgresStore
        s=PostgresStore(os.environ["OPENRAG_TEST_POSTGRES_DSN"],3)
        s.initialize()
        ident="test_"+uuid.uuid4().hex
        model="test_"+uuid.uuid4().hex
        try:
            p=Passage("test.txt",0,4,"tree")
            s.replace(ident,[p])
            self.assertEqual(s.load(ident),[p])
            s.put_vector(model,"a",[1,0,0])
            s.put_vector(model,"b",[0,1,0])
            self.assertEqual(s.nearest(model,[1,0,0],1)[0][0],"a")
            self.assertEqual(s.cached_embed(["tree"],model,lambda t,m:[[1,0,0]]),[[1,0,0]])
            self.assertEqual(s.cached_embed(["tree"],model,lambda t,m: self.fail("cache miss")),[[1,0,0]])
        finally:
            with s.driver.connect(s.dsn) as db:
                db.execute("DELETE FROM openrag.passages WHERE collection=%s",(ident,))
                db.execute("DELETE FROM openrag.embeddings WHERE model=%s",(model,))
