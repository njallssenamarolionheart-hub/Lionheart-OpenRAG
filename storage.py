"""SQLite document snapshots and persistent local embedding cache."""
import hashlib
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS passages (
                    collection TEXT NOT NULL, ordinal INTEGER NOT NULL,
                    source TEXT NOT NULL, start_offset INTEGER NOT NULL,
                    end_offset INTEGER NOT NULL, text TEXT NOT NULL,
                    PRIMARY KEY(collection, ordinal));
                CREATE TABLE IF NOT EXISTS embeddings (
                    model TEXT NOT NULL, digest TEXT NOT NULL, vector TEXT NOT NULL,
                    PRIMARY KEY(model, digest));
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def replace(self, collection, passages):
        """Replace one collection atomically; other collections remain intact."""
        if not collection:
            raise ValueError("Collection identifier is required")
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM passages WHERE collection=?", (collection,))
            db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?)",
                           [(collection, i, p.source, p.start, p.end, p.text)
                            for i,p in enumerate(passages)])

    def load(self, collection):
        from openrag import Passage
        with closing(self.connect()) as db:
            rows = db.execute("""SELECT source,start_offset,end_offset,text
                FROM passages WHERE collection=? ORDER BY ordinal""", (collection,)).fetchall()
        return [Passage(*r) for r in rows]

    def cached_embed(self, texts, model, embedder=None):
        if not model:
            raise ValueError("Model identifier required")
        if embedder is None:
            from semantic import embed
            embedder = embed
        keys = [hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts]
        values = {}
        missing = {}
        with closing(self.connect()) as db:
            for key, txt in zip(keys, texts):
                row = db.execute("SELECT vector FROM embeddings WHERE model=? AND digest=?",
                                 (model,key)).fetchone()
                if row:
                    values[key] = json.loads(row[0])
                else:
                    missing[key] = txt
        if missing:
            vectors = embedder(list(missing.values()), model)
            if len(vectors) != len(missing):
                raise ValueError("Unexpected embedding count")
            for key, vector in zip(missing, vectors):
                if not vector or not all(math.isfinite(x) for x in vector):
                    raise ValueError("Invalid embedding vector")
                values[key] = vector
            with closing(self.connect()) as db, db:
                db.executemany("INSERT OR REPLACE INTO embeddings VALUES (?,?,?)",
                               [(model,k,json.dumps(values[k],allow_nan=False)) for k in missing])
        return [values[k] for k in keys]

    def clear(self, collection=None):
        """Delete one snapshot, or clear ALL snapshots and embeddings if collection is None."""
        with closing(self.connect()) as db, db:
            if collection is None:
                db.execute("DELETE FROM passages")
                db.execute("DELETE FROM embeddings")
            else:
                db.execute("DELETE FROM passages WHERE collection=?", (collection,))
