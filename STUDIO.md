# OpenRAG Studio (experimental branch)

The original CLI and alpha application remain available. Studio provides a local, single-user document library with separate persistent SQLite databases, bounded uploads, model selection, saved research history, and clickable source references.

## Start

From the repository, use an isolated Python 3.11+ environment. Install the optional document dependencies from requirements-documents.txt. Start LM Studio on 127.0.0.1:1234 if using local AI.

Run without AI:

    python studio.py --port 8812 --data private_documents/studio

Or explicitly configure local model IDs:

    python studio.py --port 8812 --model GENERATOR_ID --model SECOND_MODEL_ID --embedding-model EMBEDDING_ID --auditor-model SECOND_MODEL_ID --nomic-prefix

Open http://127.0.0.1:8812 on the same machine. Use --nomic-prefix only for Nomic models. The server only accepts loopback connections; don't expose it to the public internet. The browser uses a session token and origin checks. These are defense-in-depth measures, not multi-user authentication.

Create a knowledge library, then choose or drop PDF, DOCX, XLSX, CSV, TXT or MD files (10 MiB per file, 100 files per library). Duplicate filenames are rejected rather than overwritten. Scanned PDFs need separately provisioned OCR; ordinary extraction may return no text. Uploads rebuild the selected library index. Sources, extracted data, cached embeddings and history are stored on disk, unencrypted. Keep the data directory outside public repositories and cloud-sync folders. The history view displays the latest 50 saved exchanges; questions are independently retrieved, not multi-turn conversational context. Clearing history does not guarantee forensic erasure.

## Validation

Run:

    python -m unittest -v
    node --check studio_web/app.js

The optional live PostgreSQL test is skipped unless OPENRAG_TEST_POSTGRES_DSN is explicitly set to a dedicated test database. The supplied compose.pgvector.yml is a provisioning example for Docker hosts; set OPENRAG_TEST_PASSWORD privately before starting it. Create the vector extension using an authorized test database administrator, then install psycopg[binary] and set the test DSN. No production database should be used. Studio library storage itself is currently SQLite; the older webapp.py supports the experimental PostgreSQL adapter. The PostgreSQL test is not evidence of a passing live database until executed.

DeepSeek OCR 2 requires reviewed local weights, a compatible runtime and sufficient memory. The existing ocr_adapter.py supports PDF and image conversion; it does not auto-download or execute unreviewed remote code. OCR-generated Markdown can be uploaded afterward. Live inference remains pending.

The independent auditor supports a distinct local model, accepts plain or single fenced JSON, and validates cited quotes against actual evidence. It is not a guarantee of factual accuracy. Model aliases can refer to the same weights; configure genuinely distinct models. Review all answers against primary sources.

## Status

Experimental studio development branch, not a stable public release. No user documents, model weights, credentials, databases or private histories are part of the distributed source.
