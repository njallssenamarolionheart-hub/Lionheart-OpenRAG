"""Local studio library: private collections, bounded uploads, durable research history."""
import base64
import binascii
import json
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from documents import SUPPORTED
from workspace import Workspace

MAX_FILE = 10 * 1024 * 1024
MAX_FILES = 100
MAX_LIBRARY = 40


class Library:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.catalog = self.root / "catalog.sqlite"
        with closing(self.connect()) as db, db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS collections(id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE);
              CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, collection TEXT NOT NULL,
                created TEXT NOT NULL, question TEXT NOT NULL, model TEXT, result TEXT NOT NULL,
                FOREIGN KEY(collection) REFERENCES collections(id));
            """)

    def connect(self):
        db = sqlite3.connect(self.catalog, timeout=30)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def collections(self):
        with closing(self.connect()) as db:
            return [{"id": i, "name": n} for i,n in db.execute("SELECT id,name FROM collections ORDER BY name")]

    def create(self, name):
        if not isinstance(name,str) or not name.strip() or len(name.strip())>80:
            raise ValueError("Enter a library name (1–80 characters).")
        ident = uuid.uuid4().hex
        with closing(self.connect()) as db, db:
            if db.execute("SELECT count(*) FROM collections").fetchone()[0]>=MAX_LIBRARY:
                raise ValueError("Library limit reached.")
            try:
                db.execute("INSERT INTO collections VALUES (?,?)",(ident,name.strip()))
            except sqlite3.IntegrityError:
                raise ValueError("A library with that name already exists.") from None
            (self.root / ident / "documents").mkdir(parents=True)
        return ident

    def base(self, ident):
        if not isinstance(ident,str) or not re.fullmatch(r"[0-9a-f]{32}",ident):
            raise ValueError("Invalid library ID.")
        with closing(self.connect()) as db:
            if not db.execute("SELECT 1 FROM collections WHERE id=?",(ident,)).fetchone():
                raise ValueError("Unknown library.")
        p = (self.root / ident).resolve()
        if p.parent != self.root:
            raise ValueError("Invalid library path.")
        return p

    def workspace(self, ident):
        p = self.base(ident)
        docs = p / "documents"
        if docs.is_symlink() or docs.resolve().parent != p:
            raise ValueError("Invalid document location.")
        return Workspace(docs,p/"index.sqlite")

    def files(self, ident):
        return [{"name":p.name,"size":p.stat().st_size} for p in sorted(self.workspace(ident).directory.iterdir())
                if p.is_file() and not p.is_symlink() and p.suffix.lower() in SUPPORTED]

    def upload(self, ident, name, encoded):
        workspace = self.workspace(ident)
        if (not isinstance(name,str) or len(name)>120 or not re.fullmatch(r"[\w .()-]+",name)
                or name.startswith(".") or name.endswith((".", " ")) or Path(name).suffix.lower() not in SUPPORTED
                or re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",name,re.I)):
            raise ValueError("Unsupported or unsafe filename.")
        if not isinstance(encoded,str) or len(encoded)>4*((MAX_FILE+2)//3):
            raise ValueError("File exceeds 10 MiB.")
        try:
            data = base64.b64decode(encoded,validate=True)
        except (ValueError,binascii.Error):
            raise ValueError("Invalid upload encoding.") from None
        if not data or len(data)>MAX_FILE:
            raise ValueError("File must contain 1 byte to 10 MiB.")
        if len(self.files(ident))>=MAX_FILES:
            raise ValueError("Document limit reached.")
        path = workspace.directory / name
        try:
            with path.open("xb") as f:
                f.write(data)
        except FileExistsError:
            raise ValueError("A document with that name already exists.") from None
        try:
            count=workspace.refresh()
        except Exception:
            path.unlink(missing_ok=True)
            raise ValueError("Document could not be extracted; upload rejected.") from None
        return {"count":count,"files":self.files(ident)}

    def ask(self, ident, question, model=None, embedding=None, auditor=None, nomic_prefix=False):
        if not isinstance(question,str):
            raise ValueError("Invalid question.")
        w = self.workspace(ident)
        result=w.ask(question,model=model,embedding_model=embedding,auditor_model=auditor,nomic_prefix=nomic_prefix)
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO history(collection,created,question,model,result) VALUES (?,?,?,?,?)",
                       (ident,datetime.now(timezone.utc).isoformat(),question,model,json.dumps(result)))
        return result

    def history(self, ident):
        self.base(ident)
        with closing(self.connect()) as db:
            rows=db.execute("SELECT id,created,question,model,result FROM history WHERE collection=? ORDER BY id DESC LIMIT 50",(ident,)).fetchall()
        return [{"id":i,"created":d,"question":q,"model":m,"result":json.loads(r)} for i,d,q,m,r in rows]

    def clear_history(self, ident):
        self.base(ident)
        with closing(self.connect()) as db,db:
            db.execute("DELETE FROM history WHERE collection=?",(ident,))
