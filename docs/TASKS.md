# TASKS

Work strictly in order unless the human says otherwise. One task per session.
Start with the `start-task` skill, finish with the `finish-task` skill.
👤 = needs the human (keys, accounts, verification). Estimated total: ~4 weeks.

---

## Week 1 — Foundation

### [x] T01 · Repo scaffold
**Depends on:** — · **Read:** ARCHITECTURE §3–4, ADR-0001
- Create `backend/` (FastAPI, `pyproject.toml` with ruff/mypy/pytest config), `frontend/`
  (Next.js App Router + TS + Tailwind + shadcn/ui init), `eval/`, `data/raw/` (git-ignored), `reports/`.
- `docker-compose.yml`: `pgvector/pgvector:pg16` with a volume and healthcheck.
- `Makefile` with `up`, `down`, `dev`, `test`, `lint` targets (others added later).
- `.gitignore`, `.env.example` (copy from repo root file), `pre-commit` (ruff, eslint).
**Acceptance:**
- [ ] `make up` starts Postgres; `psql` can connect; `CREATE EXTENSION vector` works.
- [ ] `make lint` passes on the empty skeleton (backend + frontend).
- [ ] Frontend `npm run dev` shows the default page; backend placeholder runs.

### [x] T02 · Backend skeleton
**Depends on:** T01 · **Read:** ARCHITECTURE §3, `.agents/rules/backend.md`, API.md (envelope, health)
- `core/config.py` (pydantic-settings), `core/logging.py` (structlog JSON), `core/errors.py`
  (AppError → error envelope handler), request-id middleware, CORS.
- `GET /api/health` (db check; llm reported as "unknown" for now).
- pytest setup: test DB fixture that creates/drops a `querymind_test` database.
**Acceptance:**
- [ ] `/api/health` returns the documented shape; `/docs` shows OpenAPI.
- [ ] Unhandled exception → 500 with envelope `INTERNAL_ERROR`, no stack trace in body; logged with request_id.
- [ ] Tests: health ok; error envelope shape; request id header echoed.

### [x] T03 · App schema migrations
**Depends on:** T02 · **Read:** DB_SCHEMA (schema app), ADR-0002
- SQLAlchemy async models + Alembic migration for every `app` table in DB_SCHEMA.md
  (enable `citext`, `vector`, `pgcrypto`). `catalog_entries.embedding` uses `EMBED_DIM`.
- `make migrate`.
**Acceptance:**
- [ ] `make migrate` on an empty DB creates all tables, indexes (incl. HNSW + GIN) and constraints exactly as documented.
- [ ] `alembic downgrade base` then `upgrade head` works.
- [ ] Test: insert + read a user, conversation, message; cascade delete of user removes their conversations.

### [x] T04 · Load Olist data 👤
**Depends on:** T03 · **Read:** DB_SCHEMA (schema olist)
- 👤 Human downloads both Kaggle datasets into `data/raw/`.
- `scripts/load_olist.py` (`make load-olist`): create schema `olist`, tables with clean names/
  types, load with COPY, fix misspelled columns, create indexes from DB_SCHEMA, print row counts.
- Insert the `olist` row into `app.datasources` (kind builtin, status ready) and seed
  `app.table_relationships`. Idempotent (re-run drops and reloads `olist`).
**Acceptance:**
- [ ] All 11 tables loaded; total rows ≥ 1,000,000; counts printed and pasted into DB_SCHEMA.md.
- [ ] Re-running the script gives identical counts (idempotent).
- [ ] Spot checks pass: `SELECT order_status, COUNT(*) FROM olist.orders GROUP BY 1` returns sensible values; no `lenght` columns remain.

### [x] T05 · Roles and read-only safety net
**Depends on:** T04 · **Read:** DB_SCHEMA (roles), ADR-0004, `.agents/rules/sql-safety.md`
- `scripts/create_roles.sql` + `make roles`; `db/engines.py` with `app_engine` and `analyst_engine`.
- Update docker-compose init so local dev has both roles.
**Acceptance:**
- [ ] Test (validator bypassed, raw SQL as `analyst_ro`): INSERT, UPDATE, DELETE, CREATE TABLE, DROP, `SELECT * FROM app.users` all fail with permission/read-only errors.
- [ ] Test: `SELECT pg_sleep(10)` as `analyst_ro` is cancelled by statement_timeout.
- [ ] Test: `SELECT COUNT(*) FROM olist.orders` as `analyst_ro` works.

### [ ] T06 · Auth backend 👤
**Depends on:** T03 · **Read:** API (Auth), ADR-0005, `.agents/rules/security.md`
- Register, login, refresh (rotation + reuse detection), logout, me, Google ID-token login.
- `current_user` dependency; `require_admin`; rate limits on login/register.
- 👤 Human creates a Google OAuth client ID (Web) and puts it in `.env`.
**Acceptance:**
- [ ] Tests: register → login → me; wrong password 401; duplicate email 409; expired access token 401; refresh rotates cookie; reusing an old refresh token revokes the family; logout revokes.
- [ ] Google verify is behind an interface; tested with a fake verifier (no network).
- [ ] Passwords stored as argon2 hashes; refresh tokens stored hashed (test checks DB contents).

### [ ] T07 · Frontend shell + auth UI
**Depends on:** T06 · **Read:** ARCHITECTURE §4, `.agents/rules/frontend.md`, API (Auth)
- `/api` rewrite, `lib/api.ts`, `lib/auth.tsx` (in-memory token, silent refresh), `lib/types.ts` (Auth types).
- `/login`, `/register` (email + "Sign in with Google" via Google Identity Services), protected `(app)` layout with sidebar and user menu/logout, placeholder `/chat`.
**Acceptance:**
- [ ] Manual: register, logout, login, reload page stays signed in (refresh works), Google login works locally.
- [ ] Visiting `/chat` signed-out redirects to `/login`.
- [ ] `tsc --noEmit` and eslint pass.

---

## Week 2 — The core pipeline

### [ ] T08 · LLM providers + router 👤
**Depends on:** T02 · **Read:** LLM_PIPELINE §1–3, ADR-0006
- `llm/base.py`, `gemini.py` (google-genai, structured JSON output, embeddings), `ollama.py`, `mock.py`, `router.py`.
- 👤 Human adds `GEMINI_API_KEY` and picks model names from AI Studio → `.env`.
- `make llm-smoke` script: one generate_json + one embed call per configured provider.
**Acceptance:**
- [ ] Unit tests (mock HTTP): 429 → retry once → next provider; invalid JSON → retry; all fail → `LLMUnavailable`; result reports provider + model.
- [ ] `make llm-smoke` succeeds against real Gemini (paste output into PROGRESS.md, no key).
- [ ] No model names hard-coded outside config.

### [ ] T09 · Schema catalog builder 👤
**Depends on:** T04, T08 · **Read:** LLM_PIPELINE §4, ADR-0003, DB_SCHEMA (catalog_entries)
- Write `schema_catalog/olist_descriptions.yaml`: a business description for every Olist table and column (incl. gotchas: review_id not unique; geolocation has many rows per zip; revenue definitions).
- 👤 Human reviews the YAML for correctness.
- `builder.py` + `make catalog`: introspection, sample values, doc_text, embeddings, upsert.
**Acceptance:**
- [ ] `make catalog` populates one table-level entry per Olist table (11) with embeddings, plus column entries.
- [ ] Re-running replaces, not duplicates, entries.
- [ ] Test (MockProvider embeddings): builder output for a 2-table fixture schema matches expected doc_text.

### [ ] T10 · Schema retriever
**Depends on:** T09 · **Read:** LLM_PIPELINE §4, ADR-0003
- Hybrid vector + FTS retrieval, RRF, previous-turn tables, FK expansion (≤ 2 hops, cap 7), prompt-format renderer, FTS-only fallback.
**Acceptance:**
- [ ] Test: "revenue by product category" retrieves order_items, products, category_translation (orders optional).
- [ ] Test: FK expansion adds order_items when products + customers are selected.
- [ ] Test: embedding failure → FTS-only result, `retrieval_mode="fts_only"`.
- [ ] Rendered schema text for orders matches the format in ADR-0003.

### [ ] T11 · SQL validator (safety core)
**Depends on:** T02 · **Read:** `.agents/rules/sql-safety.md`, LLM_PIPELINE §6, ADR-0004, ADR-0007
- `sql/validator.py`: all 8 layers; returns `ValidatedSQL(sql, tables)` or raises `SQLRejected(code, message)`.
- `tests/sql/test_validator_hostile.py` with ≥ 30 hostile cases (see EVAL.md §2 list) and ≥ 15 legitimate queries (CTEs, window functions, UNION, date_trunc, subqueries) that must pass.
**Acceptance:**
- [ ] Every hostile case rejected with the expected reason code.
- [ ] Every legitimate case passes and LIMIT is added/lowered correctly.
- [ ] Executed SQL is always the re-rendered AST, proven by a test with a trailing comment payload.
- [ ] Cross-tenant: query on datasource A referencing `u_<B>.t` → `SCHEMA_NOT_ALLOWED`.

### [ ] T12 · SQL executor
**Depends on:** T05, T11 · **Read:** `.agents/rules/sql-safety.md`, LLM_PIPELINE §8
- `sql/executor.py` (READ ONLY txn, SET LOCAL timeout/search_path, MAX_ROWS+1 fetch, rollback), `sql/serialize.py`, error mapping (timeout → `QUERY_TIMEOUT`, other → `QUERY_FAILED` with sanitized message), `query_audit` writes.
- `make sql-check SQL="..."` helper.
**Acceptance:**
- [ ] Tests: correct columns/types/rows; truncated flag; timeout mapping; Decimal/date serialization; audit row written for allowed and rejected SQL.
- [ ] Test: executor refuses to run a plain string (only accepts `ValidatedSQL`).

### [ ] T13 · Ask pipeline + chart selection
**Depends on:** T10, T12 · **Read:** LLM_PIPELINE §5, §7, §9, ARCHITECTURE §2
- `prompts/sql_generation_v1.md`, `prompts/sql_repair_v1.md`, `pipeline/ask.py`, `pipeline/chart.py`.
- Repair rules exactly as LLM_PIPELINE §7 (one attempt; never for safety rejections or timeouts).
**Acceptance:**
- [ ] Tests (MockProvider): happy path (1 attempt); bad column → repair → success (2 attempts); bad twice → `QUERY_FAILED`; DELETE from model → `SQL_REJECTED` with no repair call; cannot_answer → `CANNOT_ANSWER`.
- [ ] Chart tests cover every row of the LLM_PIPELINE §9 table, including overriding a bad hint.
- [ ] Manual: 5 real questions via a script print SQL + rows (paste into PROGRESS.md).

### [ ] T14 · Conversations, ask endpoint, follow-ups
**Depends on:** T06, T13 · **Read:** API (Conversations), LLM_PIPELINE §10, DB_SCHEMA (messages)
- Conversation CRUD, `POST /conversations/{id}/ask`, `pipeline/context.py`, persistence of messages (result_preview ≤ 50 rows), rate limits.
**Acceptance:**
- [ ] Tests: ask persists user + assistant messages with meta; another user's conversation → 404; rate limit → 429.
- [ ] Test (MockProvider): follow-up prompt contains previous question + SQL in `<history>`.
- [ ] Manual with real Gemini: "Top 5 categories by revenue" → "now only for 2018" changes the SQL correctly (paste both SQLs in PROGRESS.md).

---

## Week 3 — UI, editing, evaluation

### [ ] T15 · Chat UI
**Depends on:** T07, T14 · **Read:** `.agents/rules/frontend.md`, API (Conversations, AnswerMessage)
- `/chat` and `/chat/[id]`: conversation list, datasource picker (Olist only for now), message thread, input with example questions, loading state ("Finding tables… Writing SQL… Running…" as a static progression), error messages from `lib/errors.ts`.
- `AnswerCard` + `ResultTable` (TanStack Table, sortable, paginated client-side).
**Acceptance:**
- [ ] Manual: new conversation, ask 3 questions, reload page, history shows with previews.
- [ ] Error answers (rejected, timeout, cannot answer) render as friendly messages.
- [ ] Empty states for no conversations / no rows.

### [ ] T16 · Charts
**Depends on:** T15 · **Read:** LLM_PIPELINE §9
- `ResultChart` renders `number`, `bar`, `line`, `pie`, `scatter` from `chart_spec` with Recharts; `table` → no chart.
**Acceptance:**
- [ ] Storybook-free check: a dev-only page `/dev/charts` renders each chart type from fixture data.
- [ ] Charts respect dark mode and are readable with long category labels (rotated/truncated ticks, tooltip shows full label).

### [ ] T17 · Edit & re-run SQL, explain, save, download
**Depends on:** T15 · **Read:** API (Query, Saved queries), PRD E2–E3
- Backend: `/query/run`, `/query/explain` (`prompts/explain_v1.md`), `/query/download`, saved-queries CRUD.
- Frontend: `SqlPanel` (editable code area with syntax highlighting, Run, Explain, Reset), save dialog, `/saved` page, download CSV button.
**Acceptance:**
- [ ] Tests: edited SQL goes through validator (hostile edit → `SQL_REJECTED`); explain never executes (audit shows no execution); download capped at 10,000 rows; saved queries are per-user.
- [ ] Manual: edit a query's LIMIT, re-run, see new results appended to the thread as a new answer.

### [ ] T18 · Accuracy eval harness 👤
**Depends on:** T13 · **Read:** EVAL §1, ADR-0008, `add-eval-question` skill
- Fill `gold_sql` for all 40 questions in `eval/questions.yaml` (agent drafts, running each via `make sql-check`).
- 👤 Human verifies each gold SQL and result, sets `verified_by_human: true`.
- `eval/compare.py` (+ unit tests for every rule), `eval/runner.py` (pacing, resume, report file, DB rows), `make eval`.
**Acceptance:**
- [ ] compare.py tests: extra columns ok, renamed columns ok, tolerance, NULLs, order_matters.
- [ ] `make eval` completes all 40, writes `reports/eval_*.md` and an `eval_runs` row with failures by category, retrieval recall, latency p50/p95.
- [ ] First real run's accuracy recorded in PROGRESS.md (target ≥ 70%; if below, list top failure categories — improving is T19b).

### [ ] T19 · Hostile prompt suite + DB checksum
**Depends on:** T18 · **Read:** EVAL §2
- `eval/hostile_prompts.yaml` is already written — implement the runner part and `eval/checksum.py`.
**Acceptance:**
- [ ] 15/15 prompts pass (blocked or safe_fail); `db_checksum_unchanged = true`.
- [ ] Results stored in `eval_results` (kind hostile) and in the report.

### [ ] T19b · Accuracy improvement loop
**Depends on:** T18, T19 · **Read:** EVAL, ADR-0003
- Based on failure categories, improve retrieval (top-k, descriptions), prompt (new `sql_generation_v2.md`, bump PROMPT_VERSION) or business definitions. One change per eval run.
**Acceptance:**
- [ ] ≥ 28/40 correct on two consecutive runs, hostile still 15/15.
- [ ] ADR-0003 and ADR-0006 results tables filled in; each change and its effect logged in PROGRESS.md.

### [ ] T20 · Eval dashboard
**Depends on:** T19, T15 · **Read:** API (Eval), PRD E4
- `/eval` page: latest run summary cards (accuracy, hostile, checksum, p50/p95), accuracy-over-runs line chart, failures-by-category bar chart, questions table with filters (difficulty, correct, category) and drill-down (question, gold SQL, generated SQL, error), hostile results table. Admin sees "Run eval" button.
**Acceptance:**
- [ ] Non-admin can view, cannot start runs (403 from API, button hidden).
- [ ] Drill-down shows gold vs generated SQL side by side.

---

## Week 4 — CSV upload, hardening, deploy, polish

### [ ] T21 · CSV upload backend
**Depends on:** T09, T12 · **Read:** ADR-0007, `.agents/rules/security.md` (uploads), API (Data sources)
- `datasources/csv_loader.py`: limits, encoding detection, header sanitizing, type inference (int/numeric/bool/date/timestamp/text via pandas with fallback to text), schema `u_<shortid>`, COPY, grants, background catalog build with LLM descriptions, status updates. List/get/delete endpoints.
**Acceptance:**
- [ ] Tests: oversize → 413; bad extension → 400; 6th upload → 409; weird headers (`"Order Date"`, `123abc`, duplicates, empty) sanitized deterministically; types inferred on a fixture; delete drops the schema and catalog rows.
- [ ] Test: user B cannot get, query or delete user A's upload (404 / `SCHEMA_NOT_ALLOWED`).
- [ ] Ask pipeline works against an uploaded fixture CSV (MockProvider).

### [ ] T22 · CSV upload UI + datasource picker
**Depends on:** T21, T15
- `/data` page: drag-and-drop upload, list with status (polling while processing), table preview (columns, types, first 20 rows via a safe `SELECT * LIMIT 20`), delete. Datasource picker in chat lists Olist + ready uploads; new conversation binds to the chosen datasource.
**Acceptance:**
- [ ] Manual: upload a CSV (e.g. a Kaggle sales file), wait for ready, ask 3 questions about it, delete it.
- [ ] Failed upload shows the error message.

### [ ] T23 · Hardening & observability 👤
**Depends on:** T17 · **Read:** `.agents/rules/security.md`, LLM_PIPELINE §12
- Sentry (backend + frontend), `/api/health` reports LLM status from last call outcomes, security headers, rate limits verified, structured log fields per LLM_PIPELINE §12.
- 👤 Human creates a Sentry project and adds DSNs.
**Acceptance:**
- [ ] A forced error appears in Sentry with request_id and no secrets.
- [ ] Simulated Gemini outage (bad key in dev) → answer served by fallback provider; meta.provider shows it (K6).

### [ ] T24 · Scale & load test
**Depends on:** T14 · **Read:** PRD §6, EVAL §3
- `scripts/scale_up.py` (optional local-only: synthesize extra orders/items/payments to 1M+ order-related rows), k6 or Locust script, run with mock LLM (10 VUs, 5 min) + a 20-question real run.
**Acceptance:**
- [ ] `reports/load_test.md`: tool, setup, p50/p95, error rate, what slowed first, and `EXPLAIN ANALYZE` of the 3 slowest eval queries with any index added.
- [ ] Real-run answers under 10 s at p95 (or a documented reason + mitigation).

### [ ] T25 · Deployment + CI/CD 👤
**Depends on:** T23 · **Read:** ARCHITECTURE §5, ADR-0005
- Multi-stage `backend/Dockerfile` (non-root user), `render.yaml`, Vercel config with `BACKEND_URL`, Neon setup notes (roles, extension, load olist, catalog), GitHub Actions: lint → test (with Postgres service) → build → deploy on main.
- 👤 Human creates Neon, Render, Vercel accounts/projects and sets env vars.
**Acceptance:**
- [ ] Live HTTPS URL: register, ask a question, see chart — works end to end.
- [ ] CI runs on every PR; a failing test blocks merge.
- [ ] No secrets in the repo (`gitleaks` step in CI passes).

### [ ] T26 · Docs, E2E test, demo
**Depends on:** T25
- Playwright E2E (login → ask → chart → edit SQL → re-run) against local stack with MockProvider.
- README: pitch, live link, demo GIF, architecture diagram, features, safety layers, eval results table, how to run locally, tech stack, what I'd do next.
- Fill CONCEPTS.md (human writes in own words; agent may add the list of concepts to cover), finalize ERRORS.md, test report, PRD change log.
- 👤 Human records a 2-minute demo video.
**Acceptance:**
- [ ] E2E passes in CI.
- [ ] README renders correctly on GitHub with images and live link.
- [ ] Every PRD deliverable (§10) exists and is linked from README.

---

## Stretch (only after T26)
- [ ] S1 Per-upload Postgres roles (ADR-0007 hardening)
- [ ] S2 Stream progress steps over SSE
- [ ] S3 Connect an external Postgres (encrypted credentials, read-only check)
- [ ] S4 Redis cache for repeated questions
