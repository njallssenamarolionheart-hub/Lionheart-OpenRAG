# Lionheart OpenRAG

A local-first, open-source retrieval-augmented generation framework. Start with inspectable evidence retrieval, then optionally generate answers using a local language model.

## Status

Early prototype (pre-release). Python 3.10+; no third-party Python dependencies. No account, paid API, or subscription required. Supports UTF-8 text, Markdown and CSV; optional dependencies add PDF, DOCX and XLSX. Retrieval defaults to BM25; optional LM Studio embeddings enable hybrid search. The optional local model is not required for search.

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

PDF excerpts include one-based page numbers, Excel excerpts include sheet names, and offsets refer to extracted text. Scanned images need an OCR stage (not yet implemented). XLSX extraction uses cached values rather than calculating formulas. Complex document layout is not preserved.

With a local LM Studio embedding model loaded, enable hybrid BM25 + semantic search:

```sh
python openrag.py examples "How does a system find relevant evidence?" --embedding-model YOUR_EMBEDDING_ID --nomic-prefix --backend lmstudio --model YOUR_GENERATOR_ID
```

Use the Nomic prefix flag only for models that require these retrieval task prefixes. The current implementation computes document embeddings on demand in memory; the similarity threshold is provisional. Citation checks detect missing or out-of-range numerical citations but do not establish factual entailment.

## Optional framework interoperability

Haystack: install a compatible version of `haystack-ai` separately (Python 3.11+ recommended), then use `--retriever haystack` for the experimental lexical pipeline. This is not the hybrid backend.

PageIndex: `pageindex_adapter.read_outline(path)` imports a local PageIndex JSON export and preserves section hierarchy and inclusive page ranges. This is outline metadata only; it does not generate PageIndex trees, extract PDF evidence from them, or require a cloud API.

## Roadmap

- [x] Local text/Markdown ingestion, overlapping chunks and BM25 retrieval
- [x] CLI evidence display and optional local generation adapter
- [x] Automated unit test suite and CI configuration
- [ ] Persistent index and incremental ingestion
- [x] Text extraction for PDF, DOCX, XLSX and CSV
- [ ] OCR for scanned documents
- [x] Local embeddings and in-memory hybrid retrieval
- [x] PageIndex outline import
- [ ] Full PageIndex retrieval and validated Haystack integration
- [x] Missing/out-of-range citation ID detection
- [ ] Factual grounding verification and retrieval/generation evaluation
- [ ] Accessible local web interface and security hardening
- [ ] Versioned releases and contribution documentation

Contributions and reproducible bug reports are welcome through GitHub issues and pull requests. Do not include private data or secrets in reports. This project is independent and makes no claim of affiliation or endorsement by OpenAI.

## License

MIT. See LICENSE.
