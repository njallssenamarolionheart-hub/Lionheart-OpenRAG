# Lionheart OpenRAG

A local-first, open-source retrieval-augmented generation framework. Start with inspectable evidence retrieval, then optionally generate answers using a local language model.

## Status

Version 0.1.0-alpha (experimental source preview). Python 3.10+; no third-party Python dependencies. No account, paid API, or subscription required. Supports UTF-8 text, Markdown and CSV; optional dependencies add PDF, DOCX and XLSX. Retrieval defaults to BM25; optional LM Studio embeddings enable hybrid search. The optional local model is not required for search.

## Quick start

```sh
git clone https://github.com/njallssenamarolionheart-hub/Lionheart-OpenRAG.git
cd Lionheart-OpenRAG
python openrag.py examples "What is retrieval augmented generation?"
python -m unittest -v
```

Use a directory containing your own documents instead of examples. Search returns ranked excerpts with relative filenames and character offsets in decoded text.

## Optional local generation

Install Ollama separately and start its local service. Download a model appropriate for your hardware (check its license), for example:

```sh
ollama pull qwen2.5:3b
python openrag.py examples "What is RAG?" --model qwen2.5:3b
```

The generator sends retrieved passages and your question to the service at 127.0.0.1:11434. Downloading models requires internet access; search itself is offline. Only use a trusted local model and service. Model-generated claims and citation IDs are not independently verified. Prompt injection remains a risk; inspect the original excerpts before relying on answers. Do not publish confidential documents.

## LM Studio and DeepSeek

Alternatively, run LM Studio's local API server on loopback (127.0.0.1), port 1234. Load a model such as DeepSeek-R1-Distill-Qwen-7B or Qwen2.5-1.5B-Instruct. Use the exact model identifier returned by the local server's `/v1/models` endpoint.

```sh
python openrag.py examples "What is RAG?" --backend lmstudio --model YOUR_LOCAL_MODEL_ID
```

Model files are not bundled with this repository. Obtain weights from trusted sources, review their individual licenses, and use only models suitable for your hardware. Both supported backends are loopback-only at their configured default ports; use trusted local services. Local inference quality and grounding need separate evaluation.

## Document formats and hybrid retrieval

Install optional document converters into a separate virtual environment:

```sh
python -m pip install pypdf python-docx openpyxl
```

PDF excerpts include one-based page numbers, Excel excerpts include sheet names, and offsets refer to extracted text. Scanned images require the optional, separately provisioned OCR stage. XLSX extraction uses cached values rather than calculating formulas. Complex document layout is not preserved.

With a local LM Studio embedding model loaded, enable hybrid BM25 + semantic search:

```sh
python openrag.py examples "How does a system find relevant evidence?" --embedding-model YOUR_EMBEDDING_ID --nomic-prefix --backend lmstudio --model YOUR_GENERATOR_ID
```

Use the Nomic prefix flag only for models that require these retrieval task prefixes. The basic CLI computes document embeddings on demand; the workspace additionally caches them in its database. the similarity threshold is provisional. Citation checks detect missing or out-of-range numerical citations but do not establish factual entailment.

## Optional framework interoperability

Haystack: install a compatible version of `haystack-ai` separately (Python 3.11+ recommended), then use `--retriever haystack` for the experimental lexical pipeline. This is not the hybrid backend.

PageIndex: `pageindex_adapter.read_outline(path)` imports a local PageIndex JSON export and preserves section hierarchy and inclusive page ranges. This is outline metadata only; it does not generate PageIndex trees, extract PDF evidence from them, or require a cloud API.

## Local web workspace

From the repository directory:

```sh
python webapp.py examples
```

Open http://127.0.0.1:8798. To enable AI, add `--model YOUR_GENERATOR_ID --embedding-model YOUR_EMBEDDING_ID --nomic-prefix`. To request a separate model review, also add `--auditor-model YOUR_DISTINCT_AUDITOR_ID`. The auditor checks cited quotes but is not proof of factual accuracy. The browser interface is experimental and loopback-only; do not expose it as a hosted multi-user service.

The workspace stores extracted passages and embedding vectors in SQLite by default (`private_documents/index.sqlite`). This database is not encrypted. Keep it private, including backups; deleting a source file does not securely erase prior storage. Refresh rebuilds the snapshot; embedding cache entries persist until explicitly cleared. Use `Store.clear()` to clear all snapshots and cached embeddings. Do not reuse an embedding model ID for different weights.

## PostgreSQL and pgvector (experimental, live validation pending)

Create a dedicated PostgreSQL database with the vector extension installed by its administrator. Install `psycopg[binary]` in your OpenRAG environment, configure the `OPENRAG_POSTGRES_DSN` environment variable privately, and run `python webapp.py examples --postgres --embedding-dimensions 768`. The adapter uses an isolated openrag schema and parameterized SQL. Do not point it at an existing production database. Native pgvector nearest-neighbor search is exposed through the adapter; the current workspace hybrid ranking uses cached vectors in memory.

## DeepSeek OCR 2 (experimental, live validation pending)

OCR requires separately obtained and reviewed local DeepSeek OCR 2 weights and model code, a compatible CUDA/PyTorch/Transformers/FlashAttention environment, and pypdfium2 for PDFs. Follow the upstream environment instructions in a separate environment. Never approve unreviewed model code. The adapter does not download weights automatically.

```sh
python ocr_adapter.py scanned.pdf --model-dir PATH_TO_REVIEWED_MODEL --output-dir NEW_OUTPUT_DIRECTORY --allow-reviewed-code
python openrag.py NEW_OUTPUT_DIRECTORY "What does the document say?"
```

The OCR command outputs Markdown for subsequent indexing. Original images and PDFs are not modified. OCR text must be checked against the source.

## Roadmap

- [x] Local text/Markdown ingestion, overlapping chunks and BM25 retrieval
- [x] CLI evidence display and optional local generation adapter
- [x] Automated unit test suite and CI configuration
- [x] Persistent SQLite snapshots and embedding cache
- [ ] Incremental ingestion and secure deletion
- [ ] Live PostgreSQL/pgvector validation
- [x] Text extraction for PDF, DOCX, XLSX and CSV
- [ ] Live OCR inference validation (adapter implemented)
- [x] Local embeddings and in-memory hybrid retrieval
- [x] PageIndex outline import
- [x] Haystack lexical retrieval integration
- [ ] Full PageIndex retrieval
- [x] Missing/out-of-range citation ID detection
- [x] Optional second-model audit and deterministic quote checks
- [ ] Live second-model benchmarking and comprehensive factual grounding evaluation
- [x] Local browser interface
- [ ] Accessibility and security qualification
- [ ] Versioned releases and contribution documentation

Contributions and reproducible bug reports are welcome through GitHub issues and pull requests. Do not include private data or secrets in reports. This project is independent and makes no claim of affiliation or endorsement by OpenAI.

## License

MIT. See LICENSE.
