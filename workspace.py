"""Shared application service for the command line and local interface."""
from pathlib import Path
from openrag import Index, load_passages, generate
from storage import Store
from semantic import hybrid_search
from auditor import check_citations, audit_answer, local_judge


class Workspace:
    def __init__(self, directory, database, store=None):
        self.directory = Path(directory).resolve(strict=True)
        if not self.directory.is_dir():
            raise ValueError("Document directory required")
        self.store = store if store is not None else Store(database)
        self.collection = str(self.directory)

    def refresh(self):
        passages = load_passages(self.directory)
        self.store.replace(self.collection, passages)
        return len(passages)

    def ask(self, question, *, limit=3, model=None, embedding_model=None, nomic_prefix=False, auditor_model=None):
        if not question.strip() or len(question)>4000:
            raise ValueError("Enter a question of 1–4000 characters")
        index = Index(self.store.load(self.collection))
        if embedding_model:
            hits = hybrid_search(index, question, embedding_model, limit,
                                 embedder=self.store.cached_embed, nomic_prefix=nomic_prefix)
        else:
            hits = index.search(question, limit)
        result = {"evidence":[{"id":i,"source":p.source,"start":p.start,"end":p.end,"text":p.text,"score":score}
                              for i,(p,score) in enumerate(hits,1)],
                  "answer":None,"audit":None}
        if model and hits:
            answer = generate(question,hits,model,"lmstudio")
            result["answer"] = answer
            result["audit"] = check_citations(answer,hits)
            if auditor_model:
                if auditor_model==model:
                    raise ValueError("Select a distinct auditor model")
                result["audit"] = audit_answer(question,answer,hits,local_judge(auditor_model))
        return result
