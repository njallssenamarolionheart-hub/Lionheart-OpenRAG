"""Optional PostgreSQL/pgvector backend. Use a dedicated OpenRAG database.

Provision the vector extension separately with an authorized database administrator.
No credentials or server addresses are bundled.
"""
import math
import hashlib
import json


class PostgresStore:
    def __init__(self, dsn, dimensions):
        if not isinstance(dimensions,int) or not 1 <= dimensions <= 16000:
            raise ValueError("Invalid vector dimension")
        import psycopg
        self.dsn, self.dimensions, self.driver = dsn, dimensions, psycopg

    def initialize(self):
        with self.driver.connect(self.dsn) as db:
            db.execute("CREATE SCHEMA IF NOT EXISTS openrag")
            db.execute("""CREATE TABLE IF NOT EXISTS openrag.passages (
                collection text NOT NULL, ordinal integer NOT NULL, source text NOT NULL,
                start_offset integer NOT NULL, end_offset integer NOT NULL, body text NOT NULL,
                PRIMARY KEY(collection,ordinal))""")
            db.execute("""CREATE TABLE IF NOT EXISTS openrag.embeddings (
                model text NOT NULL, digest text NOT NULL, embedding vector NOT NULL,
                PRIMARY KEY(model,digest))""")

    def replace(self, collection, passages):
        with self.driver.connect(self.dsn) as db:
            db.execute("DELETE FROM openrag.passages WHERE collection=%s",(collection,))
            with db.cursor() as cur:
                cur.executemany("INSERT INTO openrag.passages VALUES (%s,%s,%s,%s,%s,%s)",
                    [(collection,i,p.source,p.start,p.end,p.text) for i,p in enumerate(passages)])

    def load(self, collection):
        from openrag import Passage
        with self.driver.connect(self.dsn) as db:
            rows=db.execute("SELECT source,start_offset,end_offset,body FROM openrag.passages WHERE collection=%s ORDER BY ordinal",(collection,)).fetchall()
        return [Passage(*r) for r in rows]

    def vector_literal(self, vector):
        if len(vector)!=self.dimensions or not all(math.isfinite(v) for v in vector):
            raise ValueError("Invalid vector")
        return "["+",".join(str(float(v)) for v in vector)+"]"

    def put_vector(self, model, digest, vector):
        with self.driver.connect(self.dsn) as db:
            db.execute("""INSERT INTO openrag.embeddings VALUES (%s,%s,%s::vector)
                ON CONFLICT (model,digest) DO UPDATE SET embedding=EXCLUDED.embedding""",
                (model,digest,self.vector_literal(vector)))

    def nearest(self, model, vector, limit=5):
        if limit<1:
            raise ValueError("Positive limit required")
        with self.driver.connect(self.dsn) as db:
            return db.execute("""SELECT digest, 1-(embedding <=> %s::vector) AS similarity
                FROM openrag.embeddings WHERE model=%s AND vector_dims(embedding)=%s
                ORDER BY similarity DESC LIMIT %s""",
                (self.vector_literal(vector),model,self.dimensions,limit)).fetchall()

    def cached_embed(self, texts, model, embedder=None):
        if embedder is None:
            from semantic import embed
            embedder=embed
        keys=[hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts]
        values,missing={},{}
        with self.driver.connect(self.dsn) as db:
            for k,t in zip(keys,texts):
                row=db.execute("SELECT embedding::text FROM openrag.embeddings WHERE model=%s AND digest=%s AND vector_dims(embedding)=%s",
                    (model,k,self.dimensions)).fetchone()
                if row:
                    values[k]=json.loads(row[0])
                else:
                    missing[k]=t
        if missing:
            vectors=embedder(list(missing.values()),model)
            if len(vectors)!=len(missing):
                raise ValueError("Unexpected embedding count")
            for k,v in zip(missing,vectors):
                self.vector_literal(v)
                values[k]=v
            for k in missing:
                self.put_vector(model,k,values[k])
        return [values[k] for k in keys]
