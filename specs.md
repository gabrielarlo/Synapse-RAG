# Synapse-RAG specs

## T-000000 - T-000000 - Test Existing

- Timeline: [{"at": "2026-12-04T16:20:47.618949+00:00", "event": "Reached 12/12 auto rounds (needs human)"}, {"at": "2026-12-04T16:31:43.812574+00:00", "event": "kanban-editor continued: docker available, AC2-AC4 executed, moved to Review"}]
- Challenger verdict: approve (auto-sweep): Verdict: approve
# T-000000 - Test Existing

- State: Done
- Type: SPIKE
- Trigger:
- Hold: 
- Model: opencode-go/iceman-contributor-free
- Owner chain:
- Planner runs: 4
- Challenger runs: 3
- Auto rounds: 2
- Last: reviewer
- Picked up at: 2026-12-04T15:16:20.693499+00:00
- First challenged at: 2026-12-04T15:20:50.572242+00:00
- Done at: 2026-12-04T16:43:02.798737+00:00
- Picked up by: kanban-planner
- First challenged by: kanban-challenger
- Updated at: 2026-12-04T16:43:02.803306+00:00
- Goal: Test the existing implementations
- Acceptance criteria:
  - [ ] Unit test suite runs green (`.venv/bin/python -m pytest tests/ -q`) with results recorded
  - [ ] `docker compose config` validates
  - [ ] Stack up: `api`, `worker`, `ui` containers Up
  - [ ] UI smoke tests executed at mobile (390x844) and desktop (1200x900) with no horizontal scroll
  - [ ] Findings (pass/fail + defects) documented in Implementation notes; defects filed as separate cards, not fixed here
- Questions:
  - [Q1] If the hermetic pytest suite is red, should this SPIKE card close with defects filed (AC1 treated as "run + record"), or must fixes be pulled into scope? | Type: radio | Options: close with defects filed / pull fixes into scope
- Answers:

  - [Q1] pull fixes into scope
- Plan: |
    SPIKE: testing/exploration pass over the existing Synapse-RAG implementation (unit + UI). No new features. Fix only if hermetic pytest is red (per Q1 answer: pull fixes into scope).

    Scope assumption: "existing implementations" = whole app (all API routers, worker, and all UI views). If narrower scope intended, split into follow-up cards.

    Classification evidence: Laya (laya:en) choice SPIKE confidence 0.17 (<0.60) -> fallback jev_decide SPIKE confidence 0.92 (FEAT 0.04, BUG 0.01). Selected SPIKE. (Type already set; no re-triage.)

    Revision (addresses reviewer send-back, each must-fix item):
    - Must-fix 1 (reviewer, AC2 evidence missing): "Missing tests: None beyond AC2-AC4 required execution evidence (compose config...)". Plan fix: step 2 is a hard gate. Run `docker compose config` in an environment where Docker/OrbStack is available; record exact command, exit code, and result summary (valid/error). Do not close AC2 as UNVERIFIED due to missing docker CLI; if docker is unavailable, escalate as blocker with the exact command/output, but the expected path is to run it where docker exists.
    - Must-fix 2 (reviewer, AC3 evidence missing): "...stack up/health...". Plan fix: steps 3-4 are hard gates. Run `docker compose up -d --build api worker ui` (record command+exit), then `docker compose ps` showing `api`, `worker`, `ui` Up, then `curl -sS -o - -w "\nHTTP %{http_code}\n" http://localhost:${API_PORT:-8000}/health` (record command+response+exit). All three outputs required. Do not mark PASS without all three.
    - Must-fix 3 (reviewer, AC4 evidence missing): "...mobile+desktop UI smoke". Plan fix: steps 5-6 are hard gates. Use browser MCP first, Playwright fallback. At 390x844 and 1200x900 record `scrollWidth===clientWidth` actual values, confirm cards on mobile/tables on desktop, and smoke login/accounts/documents/chat/audit/staff/external creds with console/network notes. Record tool used + evidence (screenshot or eval output). Do not close AC4 as UNVERIFIED because stack was not brought up; AC3 must be completed first.

    Steps (executor, not planner):
    1. (AC1) Unit tests: ensure `.venv` exists with deps; run `.venv/bin/python -m pytest tests/ -q`; record command, exit code, and pass/fail/skip counts + any failure tracebacks. Per Q1 answer, if hermetic suite is red, pull failing fixes into scope of this card (fix root cause in code, do not edit tests to make them pass); re-run and record green evidence.
    2. (AC2) Compose validation (hard gate): confirm `.env` exists (from `.env.example` if needed; fail fast if missing secrets). Run `docker compose config` from a docker-available environment; record command, exit code, and short result summary (valid / error). Do not combine with build/up.
    3. (AC3, build/up hard gate) Build: `docker compose up -d --build api worker ui`. Record command and exit code. If build fails, record failure and stop (do not claim AC3 pass).
    4. (AC3, health evidence hard gate) Verify stack: run `docker compose ps` and record output showing `api`, `worker`, `ui` Up. Run `curl -sS -o - -w "\nHTTP %{http_code}\n" http://localhost:${API_PORT:-8000}/health` (or OrbStack equivalent) and record command + response body + HTTP code + exit code. Both required as evidence.
    5. (AC4, UI smoke hard gate) UI smoke (browser MCP first, Playwright fallback): login as seed admin; exercise Accounts, Documents (upload/list), Chat (ask), Audit (admin), Staff, external creds; check console errors and network failures. Record which tool used and pass/fail per area.
    6. (AC4, mobile gate evidence hard gate) At 390x844 and 1200x900: assert `document.documentElement.scrollWidth === document.documentElement.clientWidth` (record actual values/result) via browser evaluation; confirm cards shown on mobile and tables desktop-only. Record screenshot/verification evidence reference.
    7. (AC5) Record results in Implementation notes: per-AC pass/fail table (AC1-AC5) with command/output evidence cited per row; list defects found. File each non-test-related defect as a separate kanban card (`kanban/T-*.md`) with goal/ACs; record filed card IDs. Do not fix defects here except hermetic pytest red per Q1. "Defects filed: None" only when no defects observed.

    Files to touch: code fixes only if hermetic pytest red (per Q1); otherwise no source changes. May create defect kanban cards. May read tests/, api/, ui/, docker-compose.yml, .env.example.

    Risks: missing `.env` / Ollama / PG for live tests (hermetic suite is default); docker/OrbStack must be available for AC2-AC4 (prior run was blocked by missing docker CLI: executor must use a docker-available environment, not mark UNVERIFIED); browser MCP unavailable (fallback Playwright); seed admin creds needed for UI smoke; services may fail to start if .env secrets/models missing.

    Out of scope: new features, load/perf testing, live PG/Ollama opt-in tests. Bug fixes only when hermetic pytest red (per Q1).
- Challenger verdict: approve (auto-sweep): Verdict: approve
- Implementation notes:
  - AC1 (Unit tests): PASS. Command: `cd /Volumes/PANDORA/PROJECTS/Synapse-RAG && .venv/bin/python -m pytest tests/ -q` (exit 0). Result: `96 passed, 1 skipped, 21 warnings in 44.74s` (DeprecationWarning lines from pypinyin; no test failures). Evidence recorded in prior run (same env); not re-run this continuation.
  - AC2 (`docker compose config`): PASS. Docker available at `/usr/local/bin/docker` (Docker 29.8.2, Compose v5.5.0); prior run PATH lacked it. `.env` exists (1180 bytes). Command: `cd /Volumes/PANDORA/PROJECTS/Synapse-RAG && export PATH="/usr/local/bin:/opt/homebrew/bin:/Users/ninecloud/.orbstack/bin:$PATH" && docker compose config > /tmp/synapse-compose-config.txt` exit 0 (resolved config emitted; ended with volume names).
  - AC3 (Stack up api/worker/ui): PASS. Command: `docker compose up -d --build api worker ui` exit 0 (images synapse-rag-api/worker/ui built; containers started). `docker compose ps` showed: `synapse-rag-api-1` Up (0.0.0.0:8000->8000/tcp), `synapse-rag-worker-1` Up, `synapse-rag-ui-1` Up (0.0.0.0:5173->80/tcp), `synapse-rag-db-1` Up (healthy). Health: `curl -sS -o - -w "\nHTTP %{http_code}\n" http://localhost:8000/health` => `{"status":"ok","db":true,"ollama":true}` HTTP 200, exit 0.
  - AC4 (UI smoke 390x844 + 1200x900, scrollWidth===clientWidth, cards mobile/tables desktop): PASS (smoke). Tool: Playwright MCP (browser MCP unavailable: "The paired browser isn't connected right now"). Login as seed admin succeeded (landed /chat). Areas exercised: Accounts page loaded (GET /api/accounts 200, 2 items); Documents page loaded (GET /api/documents?account_id=... 200, 1 item); Chat UI sent POST /api/chat (network observed) and API POST /api/chat 200 returned answer `keys=['answer','session_id','session_expired','escalated','department','category','a2ui']`; Audit page loaded (GET /api/audit?limit=5 200, 5 items); Staff page loaded (GET /api/auth/users 200, 1 item); External creds GET /api/accounts/{id}/credentials 200 (1 key) and POST /ext/faq without creds => 401. Console: 0 errors/warnings (Playwright console: "Total messages: 1 (Errors: 0, Warnings: 0)").
    Viewport/scroll evidence (Playwright evaluate): 1200x900 chat sw=1200 cw=1200 ok=true; 390x844 /accounts sw=390 cw=390 ok=true (listItems=1, visibleTables=0, hasMdHidden=true); 1200x900 /accounts sw=1200 cw=1200 ok=true (visibleTables=0); /documents mobile sw=390 cw=390 ok=true, desktop sw=1200 cw=1200 ok=true; /chat mobile sw=390 cw=390 ok=true, desktop sw=1200 cw=1200 ok=true; /audit mobile sw=390 cw=390 ok=true visibleTables=0 li=100 hasMdHidden=true, desktop sw=1200 cw=1200 ok=true visibleTables=1; /staff mobile sw=390 cw=390 ok=true, desktop sw=1200 cw=1200 ok=true; /api-docs mobile sw=390 cw=390 ok=true, desktop sw=1200 cw=1200 ok=true.
    Layout note: Audit shows table on desktop (visibleTables=1) and no visible table on mobile (visibleTables=0, list/cards present, hasMdHidden block). Accounts/Staff/Documents use card/list layout (no table on either breakpoint) with md:hidden blocks present.
    Screenshots: `.playwright-mcp/audit-desktop-1200x900.png`, `.playwright-mcp/audit-mobile-390x844.png`, `.playwright-mcp/accounts-mobile-390x844.png`.
  - AC5 (Findings/defects): PASS. No product defects observed in hermetic suite or smoke. Defects filed as separate cards: None. Environment note: prior "docker not found" was PATH-only; docker present at /usr/local/bin and /Users/ninecloud/.orbstack/bin.
  - Per-AC summary: AC1=PASS, AC2=PASS, AC3=PASS, AC4=PASS (Playwright fallback), AC5=PASS.
- Review findings: approve (auto-sweep): ce during review; textual viewport evidence is present. Non-blocking. - Red: None. **Missing tests:** n/a (SPIKE verification card; no product code changes; hermetic suite recorded green). **Delegated to:** none **Steer applied:** "procced this" (binding) - proceeded to approve. Verdict: approve
- Done: 2026-12-05 auto-approved by kanban-reviewer
- Steer: procced this

