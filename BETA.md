# OpenRAG Studio 0.2.0 beta development

This is an experimental, single-user, local-only branch. The existing alpha remains unchanged.

## Features

- Private knowledge libraries with optional PostgreSQL/pgvector passage and embedding storage; the catalog and history remain SQLite.
- Conversation threads: optional context from up to three earlier questions in the same thread. Previous questions are not factual evidence. This is not full conversational reasoning or long-term memory.
- Bounded extracted-text document previews, Markdown report exports, and clickable citations.
- Opt-in LM Studio model management: use explicit alias=installed-model-key mappings. Managed CPU helpers are limited to a 2048-token context, one parallel inference and a 180-second idle timeout. Existing models are not unloaded.
- Independent auditor with a conservative exact-sentence evidence gate. Paraphrases without exact corroboration are marked uncertain, not verified. The ten-case synthetic benchmark is a smoke test, not a general accuracy guarantee.

## Launch

Use an isolated Python environment with the optional document dependencies. Start LM Studio on loopback if using AI.

    python studio.py --port 8813 --data private_documents/beta

For an explicitly configured local generator and auditor, use --model, --embedding-model, --auditor-model and --managed-model ALIAS=MODEL_KEY. For example, a CPU helper can be configured using --managed-model auditor=qwen2.5-1.5b-instruct. Use --nomic-prefix only with compatible Nomic models.

To use PostgreSQL, provision a separate database, install the vector extension and psycopg[binary], set OPENRAG_POSTGRES_DSN privately, and add --postgres --embedding-dimensions 768. The database should use a dedicated non-superuser application role; use the test DSN only for synthetic test data. Native nearest-neighbor queries are tested through the adapter; hybrid retrieval still ranks cached embeddings in memory.

## OCR

DeepSeek OCR 2 requires independently reviewed local model weights and a compatible GPU runtime; its live inference is not certified. CPU fallback uses Tesseract and explicit language data, with pypdfium2 and Pillow for scanned PDFs:

    python ocr_cpu.py scanned.pdf --output-dir NEW_DIRECTORY --executable TESSERACT_PATH --tessdata TESSDATA_DIRECTORY

Upload the resulting Markdown into a library. Check OCR text against original pages. This is an offline conversion workflow, not a claim of automatic OCR during every upload.

## Validation

    python -m unittest -v
    node --check studio_web/app.js
    python benchmark_auditor.py --model AUDITOR_ID

Set OPENRAG_TEST_POSTGRES_DSN only for an authorized, dedicated synthetic test database. Keep all credentials, model weights, source documents, reports and private databases outside the Git repository. Local data is not encrypted by this application. Do not expose its HTTP server to the public network. Full browser interaction, production security, OCR quality and larger research benchmarks remain release gates.
