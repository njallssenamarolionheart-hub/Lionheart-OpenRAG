# Retrieval augmented generation

Retrieval augmented generation (RAG) combines information retrieval with language model generation. A retriever selects relevant document passages; the generator uses them as context. Citations help users inspect the original evidence, but generated citations and factual claims still require verification.

# Local-first operation

Lionheart OpenRAG uses local files and offline keyword retrieval by default. Optional generation uses a locally running Ollama model. No subscription or hosted API key is required for retrieval.
