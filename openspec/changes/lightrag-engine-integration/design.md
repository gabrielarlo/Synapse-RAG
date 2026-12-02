# Design

## Context

Current engine: worker extracts text (PDF via pypdf, image via Ollama vision), chunks, embeds with Ollama, stores chunks in Postgres (in-memory mirror in tests). API search does cosine over chunks. Retrieval is vector-only. See proposal.md for motivation.

Constraints:
- Must keep account/internal scoping and RLS semantics.
- Must keep hermetic test suite (in-memory store + fake Ollama) passing.
- Ollama is the LLM/embedding provider; no cloud APIs.
- PostgreSQL is the only DB; LightRAG PG storage reuses it.

## Goals / Non-Goals

Goals:
- Use LightRAG as the retrieval/ingestion engine per account.
- Keep public API and UI unchanged.
- Keep decision triage, audit, sessions, external FAQ API.
- Keep PG as storage backend (LightRAG PGKV/PGVector/PGDocStatus/PGGraph).

Non-Goals:
- No multi-tenant SaaS inside LightRAG itself; account scoping stays in Synapse.
- No LightRAG WebUI integration into Synapse UI.
- No migration of existing Synapse vector data (fresh start acceptable; re-ingest).
- No cloud LLM bindings.

## Decisions

1. One LightRAG instance per account, workspace = account_id. LightRAG supports a workspace parameter for data isolation. Accounts map 1:1. Internal documents use a reserved workspace (e.g. __internal__).
   Alt: single shared instance with metadata filtering. Rejected: LightRAG's workspace is the supported isolation mechanism; filtering risks leakage.

2. LRU instance pool with cap (e.g. 50) matching existing manager pattern. Evict least-recently-used; re-create on next use (LightRAG loads from PG).
   Alt: instantiate on every request. Rejected: cost.

3. PG storage backend (PGKVStorage, PGVectorStorage, PGDocStatusStorage, PGGraphStorage) to reuse existing Postgres and migrations infra.
   Alt: Json/NanoVector dev storage. Rejected: not production-grade, no concurrency.

4. Worker keeps PG job table. Worker claims job, calls LightRAG.ainsert with file path/content, marks ready/failed. Preserves async ingestion contract and tests job semantics.
   Alt: LightRAG's own task queue. Rejected: would break job table API and tests.

5. Retrieval via LightRAG.aquery with mode configurable (default hybrid). Scope enforced by selecting the account's instance; internal scope selects internal instance.
   Alt: keep cosine fallback. Rejected: defeats purpose.

6. Embedding model: pass Ollama embedding func to LightRAG with dimension EMBED_DIM. Reuse existing Ollama client.

7. Tests: introduce a fake LightRAG (in-memory) implementing ainsert/aquery, injected like fake Ollama, so hermetic tests remain. Real LightRAG used in production.

## Risks / Trade-offs

- Memory growth from per-account instances -> LRU cap + eviction; reload from PG on miss.
- LightRAG PG schema differs from ours -> separate tables, no migration of old data; document re-ingest.
- Test complexity -> fake LightRAG adapter; keep InMemoryStore search as fallback for unit tests where LightRAG not needed.
- Performance -> LightRAG graph extraction adds LLM calls during ingestion; document processing time increases.
- Scope leakage risk -> strict workspace mapping; add tests asserting cross-account isolation.

## Revision (plan-challenger)

Additional decisions from review:

8. Async boundary: LightRAG ainsert/aquery/adelete_by_doc_id are async. Worker run_once and retrieval retrieve() are sync. Add async adapters (run coroutine via asyncio.run in worker thread; FastAPI endpoints already async so await directly). Tests inject FakeLightRAG with sync/async-compatible methods.

9. Env mapping: LightRAG PG client reads POSTGRES_* env and POSTGRES_WORKSPACE can collapse workspaces. Synapse uses DATABASE_*. Map DATABASE_* -> POSTGRES_* at startup (or construct config). Never set POSTGRES_WORKSPACE; rely on LightRAG workspace param.

10. Deletion/replacement: call LightRAG.adelete_by_doc_id on delete and replace (before re-insert). Clean superseded worker writes. Preserve job-gating semantics (finish_job/add_chunks).

11. Read-only document view: store extracted text in documents.extracted_text (new column) so view survives engine swap. (User chose preserve.)

12. Answer category: pass document ids via LightRAG ids/file_paths and map retrieved chunks back to documents.category.

13. Account transfer: delete from source workspace + ainsert into target workspace (full re-ingest). (User chose re-ingest.)

14. LRU eviction: call finalize_storages() on evicted instance to close PG pools.

15. Worker gets its own LightRAG manager and env mapping.

16. Tests: define FakeLightRAG interface (ainsert, aquery, adelete_by_doc_id) and inject into create_app/app.state.ctx; enumerate affected tests (test_rag_isolation, test_document_manage, conftest).

17. v1 scope: LightRAG naive/vector mode only; defer graph extraction (entity/relation) until latency/memory proven. Keep cosine store as read-only view source behind LIGHTRAG_ENABLED for rollback. (User chose vector/naive first.)

18. Async endpoints: convert chat and external FAQ endpoints to async def and await LightRAG directly (user choice). Worker run_once becomes async; tests call via asyncio.run or async test client.

19. Cheaper alternative adopted: after ainsert, populate store.chunks (job-gated) so read-only view and existing tests survive without extracted_text migration. Defer extracted_text column.

20. FakeLightRAG return shape: aquery returns list of dicts with document_id and category (and content) so category mapping and retrieval tests are writable.

21. Orchestration location: adelete_by_doc_id runs in store.delete_document and store.replace_document (and transfer) within the same transactional flow; on partial failure, mark job failed and leave prior state. Transfer re-queues a job after source-delete + target-insert.

22. Worker signature: run_once(store, ollama, lightrag_manager); FakeLightRAG injected via conftest for worker tests.

## Migration Plan

1. Add dependency (lightrag-hku pinned) to api/worker requirements.
2. Create LightRAGManager (LRU pool) in api/app/rag.py (or new module).
3. Wire ingestion: worker uses LightRAG instance per job's account.
4. Wire retrieval: chat/external use LightRAG.aquery.
5. Add tests (fake LightRAG) and update existing search tests.
6. Run full suite + docker compose config.
7. Rollback: revert to cosine path (keep old code behind flag until stable).

## Open Questions

- Default query mode: naive for v1 (resolved; hybrid/mix deferred until latency proven).
- Document category tagging via decision model: keep; store category in LightRAG doc metadata.
- Optimization (user request): LightRAG capability must be optimized for our Ollama models. Spike showed reasoning models (orcarouter/LFM3-1.7B-abliterated) consume the token budget in thinking and break extraction/keyword stages. Mitigations: (a) prefer non-thinking models for extract/keyword/query roles (e.g. qwen2.5-coder:7b or llama3.2:3b), (b) disable thinking via Ollama options where supported, (c) raise OLLAMA_LLM_NUM_PREDICT / num_predict, (d) use LightRAG role-specific LLM config to assign models per role, (e) tune chunk size, max_async, and timeout per environment. Add a model-capability check at startup that warns when a reasoning model is selected for extraction.
