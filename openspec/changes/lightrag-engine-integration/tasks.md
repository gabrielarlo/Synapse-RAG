# Tasks

## 1. Spike / validation

- [x] 1.1 Install lightrag-hku in .venv and verify import + version
- [ ] 1.2 Write spike script: instantiate LightRAG with Ollama binding + PG storage, insert one doc, query; verify output (partial: PG storage + tables verified; extraction/query failed on reasoning model; see group 6)
- [x] 1.3 Confirm PG extension (pgvector) available and LightRAG creates its tables

## 2. Dependencies and config

- [x] 2.1 Add lightrag-hku to api/requirements.txt and worker/requirements.txt (pinned) and verify docker build
- [x] 2.2 Add env vars LIGHTRAG_QUERY_MODE (default naive for v1), LIGHTRAG_ENABLED (default true), LIGHTRAG_GRAPH_EXTRACTION (default false) to .env.example and config loader; map DATABASE_* -> POSTGRES_* at startup; never set POSTGRES_WORKSPACE; verify docker compose config
- [x] 2.3 Run docker compose config to validate

## 3. LightRAG manager

- [x] 3.1 Create api/app/lightrag_manager.py with LRU pool (cap from env), workspace = account_id / __internal__; call finalize_storages() on eviction; verify pool eviction test
- [x] 3.2 Inject into app.state.ctx and expose getter for API and worker; verify create_app smoke test
- [ ] 3.3 Add unit test for pool eviction and workspace mapping

## 4. Storage and read-only view

- [ ] 4.1 Keep populating store.chunks after ainsert (job-gated) so read-only view and existing tests survive; defer extracted_text migration (cheaper alternative); verify document_content tests
- [ ] 4.2 Keep cosine store as fallback read source behind LIGHTRAG_ENABLED for rollback; verify tests pass

## 5. Ingestion wiring

- [x] 5.1 Update worker/worker.py (async via asyncio.run) to claim job, get LightRAG instance for job account, call ainsert; populate store.chunks job-gated; finish_job; verify job status transitions
- [ ] 5.2 Preserve document category tagging via decision model after insert; map via ids/file_paths; verify category tests
- [ ] 5.3 Image extraction: keep Ollama vision fallback (RAG-Anything optional); verify image upload test
- [x] 5.4 Handle transfer: delete from source workspace + ainsert into target; verify transfer test
- [ ] 5.5 Update tests for ingestion path with FakeLightRAG

## 6. Optimization and model capability

- [x] 6.1 Select non-thinking models for extract/keyword/query roles; document recommended models in .env.example
- [x] 6.2 Disable thinking mode / raise num_predict in Ollama llm_model_kwargs; verify extraction succeeds on sample doc
- [ ] 6.3 Use LightRAG role-specific LLM config to assign models per role (extract/query/keyword/vlm)
- [ ] 6.4 Tune chunk_token_size, max_async, timeout; benchmark insert + query latency
- [ ] 6.5 Add startup model-capability check that warns on reasoning models for extraction
- [x] 6.6 Keep graph extraction disabled by default (LIGHTRAG_GRAPH_EXTRACTION=false); naive/vector mode only in v1

## 7. Retrieval wiring

- [x] 7.1 Replace cosine search with LightRAG.aquery (naive mode default) for account scope; keep scope enforcement by workspace
- [x] 7.2 Internal scope uses internal workspace instance
- [x] 7.3 External FAQ uses account instance; excludes internal docs by workspace
- [x] 7.4 Map retrieved chunks back to documents.category for answer category
- [x] 7.5 Keep session context and triage flow unchanged
- [x] 7.6 Update search tests with FakeLightRAG

## 8. Tests and verification

- [x] 8.1 Define FakeLightRAG interface (ainsert, aquery returning list of dicts with document_id+category+content, adelete_by_doc_id) and inject into create_app/app.state.ctx
- [x] 8.2 Enumerate and update affected tests (test_rag_isolation, test_document_manage, conftest, test_chat, test_external_faq)
- [x] 8.3 Verify scope isolation, category, read-only view, transfer, replacement race tests pass

## 9. Cleanup and rollback

- [x] 9.1 Keep old cosine path behind LIGHTRAG_ENABLED for rollback
- [x] 9.2 Run full pytest suite green
- [x] 9.3 Rebuild api + worker containers and verify Up
- [x] 9.4 Browser smoke test (upload + chat) at 390x844 and 1200x900
