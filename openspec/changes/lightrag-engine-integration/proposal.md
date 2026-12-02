# Proposal

## Why

Synapse-RAG currently uses a hand-rolled vector store (cosine similarity over pgvector chunks) and basic text/image extraction. LightRAG offers graph-based retrieval, reranking, multimodal parsing (RAG-Anything), and PG-backed storage while still running on Ollama. Swapping the retrieval/ingestion engine to LightRAG (one instance per account, workspace = account_id) improves answer quality and parsing coverage without giving up the product layer (auth, accounts, RLS, audit, UI, sessions, decision triage, external FAQ API).

## What Changes

- Add LightRAG as a dependency and instantiate one LightRAG per account (workspace = account_id) using PG storage (PGKV/PGVector/PGDocStatus/PGGraph), backed by the existing Ollama models.
- Route ingestion through LightRAG (insert/delete) instead of manual chunking; keep the PG job table and worker polling model.
- Route retrieval through LightRAG (query modes) instead of cosine search; keep account/internal scope enforcement.
- Keep external storage, auth, accounts, audit, sessions, decision triage, and UI unchanged.
- No breaking API changes: endpoints and response shapes stay the same.

## Capabilities

### New Capabilities

- (none: user-facing requirements unchanged; this is an engine swap)

### Modified Capabilities

- (none: requirements in document-ingestion and rag-answering remain satisfied by the new engine)

## Impact

- Affected code: worker/worker.py, api/app/rag.py, api/app/store.py (search path), api/app/routers/documents.py, chat, external.
- Dependencies: add lightrag-hku (pinned), verify PG extension availability.
- Systems: PostgreSQL (additional LightRAG tables), Ollama (unchanged).
- Risk: memory growth from per-account LightRAG instances; need LRU eviction matching existing pattern.
