"""Local semantic search, using an explicitly selected LM Studio embedding model."""
import json
import math
import urllib.request


def embed(texts, model, batch_size=8):
    if not model or batch_size < 1:
        raise ValueError("Embedding model and positive batch size required")
    vectors = []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        req = urllib.request.Request(
            "http://127.0.0.1:1234/v1/embeddings",
            data=json.dumps({"model": model, "input": batch}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with opener.open(req, timeout=120) as response:
            records = sorted(json.load(response)["data"], key=lambda x: x["index"])
        if [r["index"] for r in records] != list(range(len(batch))):
            raise ValueError("Embedding response has missing or duplicate indices")
        vectors.extend(r["embedding"] for r in records)
    return vectors


def cosine(a, b):
    if not a or len(a) != len(b) or not all(math.isfinite(x) for x in [*a, *b]):
        raise ValueError("Incompatible or non-finite embedding vectors")
    norm = math.hypot(*a) * math.hypot(*b)
    if not norm:
        raise ValueError("Zero-norm embedding vector")
    return sum(x * y for x, y in zip(a, b)) / norm


def hybrid_search(index, query, model, limit=5, embedder=embed, min_similarity=0.35, nomic_prefix=False):
    """Combine BM25 and semantic ranks via reciprocal rank fusion.

    Semantic thresholds are provisional, not calibrated confidence estimates.
    Pass nomic_prefix=True for Nomic Embed Text retrieval prompts.
    """
    if limit < 1:
        raise ValueError("limit must be positive")
    if not index.passages or not query.strip():
        return []
    query_text = ("search_query: " if nomic_prefix else "") + query
    documents = [("search_document: " if nomic_prefix else "") + p.text for p in index.passages]
    vectors = embedder([query_text, *documents], model)
    if len(vectors) != len(documents) + 1:
        raise ValueError("Unexpected embedding count")
    semantic = [(p, cosine(vectors[0], v)) for p, v in zip(index.passages, vectors[1:])]
    semantic = sorted((x for x in semantic if x[1] >= min_similarity), key=lambda x: -x[1])
    lexical = index.search(query, len(index.passages))
    scores = {}
    for ranking in (lexical, semantic):
        for rank, (p, _) in enumerate(ranking, 1):
            scores[p] = scores.get(p, 0.0) + 1 / (60 + rank)
    return sorted(scores.items(), key=lambda x: -x[1])[:limit]
