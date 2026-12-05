# Synapse-RAG

A self-hosted, multi-tenant retrieval-augmented generation (RAG) service. Teams can upload documents, chat with their account's knowledge base, manage staff and API credentials, and review an audit trail. PostgreSQL with pgvector stores tenant data, Ollama provides generation, embeddings, decision triage, and image OCR, and a background worker handles ingestion.

## Features

- JWT authentication with admin and staff roles
- Account-scoped access enforced with PostgreSQL row-level security
- Document upload, replacement, transfer, deletion, versioning, and asynchronous ingestion
- Text, PDF, and image ingestion with OCR for supported image formats
- Account-isolated chat with session history and inactivity expiry
- Decision-model triage before retrieval and generation
- External FAQ API authenticated with an API key and secret
- Account and credential administration, including rotation and revocation
- Audit logging for sensitive operations and ingestion
- Optional LightRAG engine for graph-enhanced retrieval (off by default, per-account workspaces)
- Vue 3 management UI and FastAPI OpenAPI documentation

## Architecture

```text
Browser / API client
        |
        v
FastAPI API ---- PostgreSQL + pgvector
     |                  ^
     |                  |
     +---- Ollama ------+
     |       ^
     v       |
Ingestion worker
```

- `api/`: FastAPI application, authentication, tenant authorization, RAG, and external API
- `worker/`: polls PostgreSQL ingestion jobs, extracts text, creates embeddings, and stores chunks
- `infra/migrations/`: ordered SQL migrations, including pgvector and row-level security
- `ui/`: Vue 3, Vue Router, Tailwind CSS, and Vite frontend
- `tests/`: hermetic pytest suite with an in-memory store, fake Ollama, and fake LightRAG

The internal request pipeline is authentication, authorization, `audit: ` prefix enforcement, decision-model triage, RLS-scoped retrieval, then generation. The external `POST /ext/faq` endpoint uses key/secret authentication and only retrieves public documents from the credential's account.

## Requirements

- Docker with Docker Compose
- PostgreSQL 17 with the `pgvector` extension available
- Ollama reachable from both the host and containers
- Models for generation, embeddings, typed decisions, and image OCR

The checked-in `docker-compose.yml` does not start PostgreSQL or Ollama. `docker-compose.override.yml` adds a local pgvector database for development. For a host-run database, containers must use `host.docker.internal` on Docker Desktop or a reachable LAN address, not `localhost`.

## Quick start

1. Install and start Ollama, then pull the configured models. The defaults in `.env.example` are:

   ```bash
   ollama pull llama3.2:3b
   ollama pull nomic-embed-text:latest
   ollama pull d1:2b
   ollama pull lfm3-vl:2b-q4_K_M
   ```

   The decision model must expose Ollaya's `decision` capability because the API calls `POST /v1/systemone` for typed choice and yes/no decisions. Set `EMBED_DIM` to the output dimension of the selected embedding model; it must match the database vector column.

2. Configure the environment:

   ```bash
   cp .env.example .env
   ```

   At minimum, replace `JWT_SECRET`, `DATABASE_PASSWORD`, and `SEED_ADMIN_PASS`. Review `DATABASE_HOST`, `DATABASE_PORT`, `OLLAMA_URL`, model names, and `CORS_ALLOW_ORIGINS`. Never commit `.env`.

3. Initialize the database, seed the first admin, and build the services:

   ```bash
   ./start.sh
   ```

   The script applies migrations in order, creates the configured admin if it does not exist, checks Ollama connectivity, and starts all services. It is safe to rerun: recorded migrations and an existing admin username are skipped.

4. Open the UI:

   ```text
   http://localhost:5173
   ```

   Sign in with `SEED_ADMIN_USER` and `SEED_ADMIN_PASS`. API documentation is at `http://localhost:8000/api/docs`.

## Configuration

All environment-specific settings live in `.env` and are loaded by `api/app/config.py`. See [`.env.example`](.env.example) for the complete list.

Important settings:

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET` | Required token-signing secret; use a long random value |
| `DATABASE_HOST` / `DATABASE_PORT` | PostgreSQL address reachable from containers |
| `DATABASE_NAME` / `DATABASE_USER` / `DATABASE_PASSWORD` | Database and role used by the API and worker |
| `OLLAMA_URL` | Ollama base URL reachable from containers |
| `OLLAMA_GEN_MODEL` | Answer-generation model |
| `OLLAMA_EMBED_MODEL` | Document and query embedding model |
| `OLLAMA_DECISION_MODEL` | Typed decision-triage model |
| `OLLAMA_VISION_MODEL` | Vision model used for image OCR |
| `EMBED_DIM` | Embedding dimension, default `768` |
| `API_PORT` / `UI_PORT` | Host ports, defaults `8000` and `5173` |
| `CORS_ALLOW_ORIGINS` | Comma-separated browser origins allowed to call the API |
| `SESSION_TTL_MIN` | Inactivity timeout for chat context, default 30 minutes |
| `MAX_UPLOAD_MB` | Maximum upload size, default 50 MB |
| `LIGHTRAG_ENABLED` | Enable LightRAG graph retrieval, default `false` |
| `LIGHTRAG_QUERY_MODE` | LightRAG query mode (`naive` / `local` / `global` / `hybrid`), default `naive` |
| `LIGHTRAG_GRAPH_EXTRACTION` | Enable LightRAG graph extraction on ingest, default `false` |

Use a non-superuser PostgreSQL role in production. Superusers bypass row-level security. Keep `CORS_ALLOW_ORIGINS` restricted to trusted UI origins outside local development.

## LightRAG (optional)

Set `LIGHTRAG_ENABLED=true` in `.env` to use LightRAG for retrieval and ingestion. Each account gets an isolated workspace under the LightRAG storage path. The worker inserts chunks into LightRAG when enabled and keeps the pgvector cosine fallback. Use `LIGHTRAG_QUERY_MODE` to choose retrieval mode and `LIGHTRAG_GRAPH_EXTRACTION` to enable graph extraction (heavier, uses the generation model). Keep it `false` unless you need graph features.

## Docker operations

```bash
# Show configured services
docker compose ps

# Rebuild after API changes
docker compose up -d --build api

# Rebuild after worker changes
docker compose up -d --build worker

# Rebuild after UI changes
docker compose up -d --build ui

# Follow API logs
docker compose logs -f api

# Stop services without removing volumes
docker compose down
```

Uploads and session state are stored in Docker volumes. `docker compose down` preserves them; `docker compose down -v` deletes them.

## API overview

Internal endpoints use `Authorization: Bearer <access_token>`. Login at `POST /api/auth/login` to obtain tokens.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Reports database and Ollama connectivity |
| `POST /api/auth/login` | Authenticate and receive access and refresh tokens |
| `GET /api/accounts` | List accounts available to the current user |
| `GET /api/documents` | List documents in the selected account |
| `POST /api/documents` | Upload a document for ingestion |
| `POST /api/chat` | Ask a question against the selected account |
| `GET /api/chat/sessions` | List the current user's chat sessions |
| `GET /api/audit` | Admin-only audit trail |
| `GET /api/credentials` / `POST /api/credentials` | Manage external API credentials (admin) |
| `POST /ext/faq` | External FAQ generation using `X-API-Key` and `X-API-Secret` |

The OpenAPI schema is available at `/openapi.json`, with Swagger UI at `/api/docs` and ReDoc at `/api/redoc`.

## Development

Run the hermetic test suite from the repository root:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r api/requirements.txt -r worker/requirements.txt pytest
.venv/bin/python -m pytest tests/ -q
docker compose config
```

Tests use an in-memory store, fake Ollama, temporary uploads, and temporary SQLite session storage by default. Live PostgreSQL and Ollama tests are opt-in through environment variables.

For UI development with hot reload:

```bash
cd ui
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

The Compose UI is a static production build behind nginx. Rebuild the `ui` container after UI edits; Vite hot reload does not update the running container.

## Security notes

- Store secrets only in environment configuration or a secret manager.
- Use HTTPS when exposing the API or UI beyond a trusted local network.
- Rotate and revoke external credentials through the admin API or UI.
- Restrict database network access and use a non-superuser application role.
- Set explicit CORS origins in production.
- Back up PostgreSQL, the uploads volume, and the session volume according to your recovery requirements.

## License

No license file is currently included. Add a license before distributing the project.
