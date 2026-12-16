"""Optional Haystack retrieval backend; no hosted LLM or external telemetry required."""
import os


def haystack_search(passages, question, limit=5):
    if limit < 1:
        raise ValueError("limit must be positive")
    if not passages or not question.strip():
        return []
    os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "false"
    from haystack import Document, Pipeline
    from haystack.document_stores.in_memory import InMemoryDocumentStore
    from haystack.components.retrievers.in_memory import InMemoryBM25Retriever

    store = InMemoryDocumentStore()
    store.write_documents([
        Document(id=str(i), content=p.text, meta={"passage_index": i})
        for i, p in enumerate(passages)
    ])
    pipeline = Pipeline()
    pipeline.add_component("retrieve", InMemoryBM25Retriever(document_store=store, top_k=limit))
    result = pipeline.run({"retrieve": {"query": question}})["retrieve"]["documents"]
    return [(passages[d.meta["passage_index"]], d.score) for d in result]
