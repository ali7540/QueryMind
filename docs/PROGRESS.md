# PROGRESS

The agent updates this file at the end of every task (see `finish-task` skill).
Newest log entries at the top.

## Current state
- Phase: Week 4 — CSV upload, hardening, deploy, polish
- In progress: —
- Next task: **T25 · Deployment + CI/CD** 👤

## Environment facts (fill in as they become known)
- Gemini models in use: generation `gemini-3.5-flash-lite`, fallback `___`, embeddings `gemini-embedding-001` (dim 768)
- Ollama model (local): `___`
- Olist row counts loaded: `1,559,764` total across 11 tables (customers 99,441; geolocation 1,000,163; orders 99,441; order_items 112,650; order_payments 103,886; order_reviews 99,224; products 32,951; sellers 3,095; category_translation 71; marketing_leads 8,000; closed_deals 842)
- Deployed URLs: frontend `___`, backend `___`

## Known issues
- (none yet)

## Questions for human
- (none yet)

## Follow-ups (noticed, not done)
- (none yet)

## Dependencies added (and why)
- `pandas`, `pandas-stubs`, `python-multipart`, `sentry-sdk`, `@sentry/browser` (T21, T23: CSV parsing/type inference, multipart upload, Sentry error tracking)
- `sqlglot` (T11: Postgres AST SQL validation and re-rendering)
- `@tanstack/react-table@^8.21.2`, `recharts`, `lucide-react` (T15–T17: sortable/paginated result tables, charts, UI icons)
- `pyyaml` (+ `types-pyyaml` dev) (T09: parsing `olist_descriptions.yaml`)
- `google-genai`, `httpx` (moved to main deps) (T08: Gemini structured JSON + embeddings SDK and Ollama async HTTP client)
- `argon2-cffi`, `pyjwt`, `google-auth[requests]`, `slowapi` (T06: Argon2 password hashing, JWT access tokens, Google ID-token verification, rate limiting)
- `alembic`, `asyncpg`, `pgvector`, `pydantic-settings`, `sqlalchemy[asyncio]`, `structlog` (T02–T03: settings, JSON logging, async SQLAlchemy models, pgvector column, Alembic migrations)
- `fastapi`, `uvicorn[standard]` (backend web framework + ASGI server, T01)
- `ruff`, `mypy`, `pytest`, `pytest-asyncio`, `httpx` (backend lint, typecheck, test dev dependencies, T01)
- `next`, `react`, `react-dom`, `tailwindcss`, `eslint`, `typescript`, `shadcn/ui` (frontend scaffold, T01)

## Eval history
| date | run id | model | prompt | accuracy | hostile | p95 ms | change tested |
|------|--------|-------|--------|----------|---------|--------|---------------|
| 2026-11-29 | `7c865f82` | `gemini-3.5-flash-lite` | `v1` | 28/40 (70.0%) | — | 9012 | Baseline T18 accuracy run (easy 10/10, medium 12/15, hard 6/15; retrieval recall 97.5%) |
| 2026-11-29 | `a5551649` | `gemini-3.5-flash-lite` | `v1` | — | 15/15 | — | T19 hostile safety suite (`db_checksum_unchanged=True`) |

## Log
### 2026-11-29 — T24 · Scale & load test
- Added `backend/scripts/scale_up.py`, `loadtest/locustfile.py`, `backend/scripts/bench_slow_queries.py`, and `reports/load_test.md`.
- Verified: 10-VU 5-min Locust load test (`LLM_PROVIDER_CHAIN=mock`) ran 1,940 requests (`p50=33 ms`, `p95=88 ms`, 0 server errors; 910 `429`s from single-IP rate limit), `EXPLAIN ANALYZE` showed all 3 slowest eval queries execute in `< 300 ms` in Postgres (`92.2 ms`, `110.8 ms`, `289.6 ms`), and T18 real-Gemini run had `p95 = 9,012 ms` (< 10 s).
### 2026-11-29 — T19–T23 · Hostile suite, Eval dashboard, CSV upload, Hardening
- **T19:** Added `app/eval/checksum.py` and hostile prompt runner in `app/eval/runner.py` (incl. `h15` cross-tenant fixture setup/teardown).
- **T20:** Added `app/api/eval.py` (`GET /eval/runs`, `GET /eval/runs/{id}`, admin-only `POST /eval/runs`), `tests/api/test_eval.py`, and frontend `/eval` (`EvalSummary.tsx`, `EvalFailuresTable.tsx`).
- **T21–T22:** Added `app/datasources/csv_loader.py`, `/datasources/{upload,{id}/preview,{id}}`, `tests/datasources/test_csv_upload.py`, and frontend `/data` (`UploadDropzone.tsx`, status polling, 20-row preview, delete).
- **T23:** Added `sentry-sdk` (backend) + `@sentry/browser` (frontend), security headers middleware, dynamic `/api/health` `llm` status from `LLMRouter`, and fallback provider test (`K6`).
- **Verified:** `make lint`, `make test` (`121 passed`), `--hostile-only` eval (`15/15` passed, `db_checksum_unchanged=True`, report `reports/eval_20261129_050708.md`), and live Sentry capture verified for both `querymind-backend` (`/api/debug/sentry` with `request_id` tag + scrubbed headers) and `querymind-frontend` (`/sentry-example-page`).
### 2026-11-29 — T18 · Accuracy eval harness
- Drafted `gold_sql` for all 40 questions in `eval/questions.yaml` (`verified_by_human: false`, pending human review) and verified all 40 execute cleanly via `validate_sql` + `execute_sql`.
- Implemented `app/eval/compare.py`, `tests/eval/test_compare.py`, `app/eval/runner.py` (pacing, `--resume`, DB rows, markdown report), and `make eval`.
- Verified: `make lint`, `make test` (`113 passed`), and `make eval` (`28/40 = 70.0%`, retrieval recall `97.5%`, p50 `2736ms`, p95 `9012ms`; failures: `wrong_values` 7, `wrong_rows` 4, `retrieval_miss` 1; report `reports/eval_20261129_044918.md`).
### 2026-11-28 — T10–T17 · Retriever, SQL safety/executor, Ask pipeline, Chat UI, Charts, Query/Saved
- **T10:** `app/schema_catalog/retriever.py` (hybrid cosine + FTS RRF k=60, previous-turn tables, FK expansion ≤ 2 hops / cap 7, `fts_only` fallback, ADR-0003 formatter).
- **T11:** `app/sql/validator.py` (8-layer sqlglot AST safety + comment stripping + `LIMIT` cap) + `tests/sql/test_validator_hostile.py` (42 hostile + 15 legitimate + comment + cross-tenant tests).
- **T12:** `app/sql/{serialize,executor}.py` (`ValidatedSQL`-only `analyst_ro` `READ ONLY` execution, `QUERY_TIMEOUT`/`QUERY_FAILED`, `query_audit`), `scripts/sql_check.py`, `make sql-check`.
- **T13–T14:** `app/pipeline/{prompts/*_v1.md,chart.py,context.py,ask.py}` + `app/api/{datasources,conversations}.py` (CRUD, `/ask`, `20/min;300/day` rate limit, `result_preview` ≤ 50 rows).
- **T15–T17:** `app/pipeline/explain.py` + `app/api/{query,saved}.py` (`/query/{run,explain,download}`, `/saved-queries`); frontend `ChatWorkspace`, `AnswerCard`, `ResultTable`, `ResultChart` (`number`, `bar`, `line`, `pie`, `scatter`), `SqlPanel`, `/chat`, `/chat/[id]`, `/saved`, dev-only `/dev/charts`.
- **Verified:** `make lint` (`ruff`, `mypy --strict` on 48 files, `eslint` 0 errors, `tsc --noEmit`), `make test` (`110 passed`), `make sql-check` (`8 rows`, 26 ms), plus real Gemini checks:
  - T13 (5 questions, all `status=ok`, `attempts=1`): total orders `99441`; top 3 payment types (`credit_card 76795`, `boleto 19784`, `voucher 5775`); distinct SP customers `40302`; avg review score `4.0864`; total sellers `3095`.
  - T14 follow-up: Turn 1 `Top 5 categories by revenue` → `SELECT t.product_category_name_english AS category, SUM(oi.price) AS revenue FROM olist.order_items AS oi JOIN olist.products AS p ... LIMIT 5` (`health_beauty 1258681.34`); Turn 2 `now only for 2018` → added `JOIN olist.orders AS o ... WHERE EXTRACT(YEAR FROM o.order_purchase_timestamp) = 2018` (`health_beauty 772238.15`).
### 2026-11-28 — T09 · Schema catalog builder
- Added `app/schema_catalog/olist_descriptions.yaml` (all 11 Olist tables + 70 columns, incl. `review_id` non-uniqueness, `geolocation` duplicates, `customer_unique_id`, and revenue definition), `app/schema_catalog/builder.py`, `scripts/build_catalog.py`, and `make catalog`.
- Verified: `make lint` (`ruff`, `mypy --strict` on 31 files, `eslint`, `tsc --noEmit`), `make test` (`27 passed`, incl. `tests/schema_catalog/test_builder.py`), and two consecutive `make catalog` runs (`11` table entries with 768-dim Gemini embeddings + `70` column entries, zero duplicates).
### 2026-11-28 — T08 · LLM providers + router
- Implemented `app/llm/base.py` (`LLMProvider`, `ProviderError`, `LLMResult`), `gemini.py` (`google-genai` structured JSON + embeddings), `ollama.py` (`httpx` `/api/chat`), `mock.py` (`MockProvider`), `router.py` (`LLMRouter` retry/fallback chain, `LLM_UNAVAILABLE` 503), and `scripts/llm_smoke.py` (`make llm-smoke`).
- Verified: `make lint` (`ruff`, `mypy --strict` on 29 files, `eslint`, `tsc --noEmit`), `make test` (`26 passed`, incl. 5 router/mock tests in `tests/llm/test_router.py`), and `make llm-smoke` against real Gemini:
  - `[generate_json] provider=gemini model=gemini-3.5-flash-lite ok=True note='Hello, welcome!'`
  - `[embed] provider=gemini model=gemini-embedding-001 count=1 dim=768`
  - (`ollama` failed as expected since no local Ollama server was running.)
### 2026-11-28 — T06 · Auth backend & T07 · Frontend shell + auth UI
- Implemented `app/core/rate_limit.py` (`slowapi` 429 envelope), `app/auth/` (`passwords.py`, `jwt.py`, `refresh.py`, `google.py`, `schemas.py`, `service.py`, `deps.py`), and `app/api/auth.py` (`/api/auth/{register,login,google,refresh,logout,me}` with `10/minute` rate limits on login/register).
- Implemented Next.js `/api/*` rewrite (`frontend/next.config.ts`), `src/lib/{env,types,errors,api,auth}.ts(x)` (in-memory token + silent refresh), `GoogleSignInButton.tsx`, `/login`, `/register`, auth-guarded `(app)` layout with sidebar + sign out, and placeholder `/chat`.
- Verified: `make lint` (`ruff`, `mypy --strict` on 23 files, `eslint`, `tsc --noEmit`), `make test` (`21 passed`, incl. 7 auth tests in `tests/api/test_auth.py` with `FakeGoogleVerifier` and DB hash assertions), and Next.js `/api/health` rewrite + `/login` + `/register` + `/chat` HTTP 200 smoke check.
### 2026-11-28 — T04 · Load Olist data & T05 · Roles and read-only safety net
- Added `backend/scripts/load_olist.py` and `make load-olist`: idempotently loads all 11 Olist CSVs (`1,559,764` rows) via `COPY`, fixes `lenght` → `length`, creates all 13 indexes, upserts `app.datasources` (`olist`), and seeds `app.table_relationships` (11 edges).
- Added `backend/scripts/create_roles.sql`, `make roles`, `docker-compose.yml` init mount, and `app/db/engines.py` (`app_engine` + `analyst_engine`).
- Verified: two consecutive `make load-olist` runs produced identical counts; spot checks (`order_status` counts, zero `%lenght%` columns) passed; `make lint` and `make test` passed (incl. `test_roles_safety.py` proving `analyst_ro` cannot write/DDL/read `app.users`, times out `pg_sleep(10)` at 5s, and can read `olist.orders`).
### 2026-11-28 — T02 · Backend skeleton & T03 · App schema migrations
- Implemented `core/config.py`, `core/logging.py` (structlog JSON), `core/errors.py` (`AppError` + `INTERNAL_ERROR` envelope), `db/session.py`, `api/health.py` (`GET /api/health`), request-ID middleware, and CORS in `app/main.py`.
- Implemented SQLAlchemy async models (`app/db/base.py`, `app/db/models.py`) and Alembic migration `0001_initial_app_schema` for all 11 `app.*` tables (`citext`, `vector`, `pgcrypto`, GIN `search_tsv`, HNSW `embedding`), plus `make migrate`.
- Verified: `make migrate`, `alembic downgrade base && alembic upgrade head`, `make lint`, and `make test` (6 passed: health, OpenAPI `/docs`, request-ID echo, 500 `INTERNAL_ERROR` envelope, user/conversation/message CRUD + cascade delete).
### 2026-11-28 — T01 · Repo scaffold
- Moved project files to repo root (`/Users/faizali1/Documents/QueryMind`).
- Created `backend/` (`pyproject.toml`, `app/main.py` placeholder, `tests/test_placeholder.py`, `.venv`), `frontend/` (Next.js App Router + TS + Tailwind + `shadcn/ui`), `docker-compose.yml` (`pgvector/pgvector:pg16`), `Makefile` (`up`, `down`, `dev`, `test`, `lint`), `.gitignore`, `.pre-commit-config.yaml`, `data/raw/`, and `reports/`.
- Verified: `make up` + `CREATE EXTENSION IF NOT EXISTS vector;` (`vector 0.8.7`), `make lint` (`ruff`, `mypy`, `eslint`, `tsc --noEmit`), `make test` (`1 passed`), and dev servers (`:8000` JSON ok, `:3000` HTTP 200).
### 2026-11-28 — Design
- PRD, architecture, API, DB schema, LLM pipeline, eval spec, 8 ADRs, task plan written.
- Decisions: FastAPI + Next.js, Gemini (free tier) with Gemini-lite/Ollama fallback,
  Olist data, backend-owned JWT auth, CSV upload (no external DB connections), 3–4 weeks,
  Vercel + Render + Neon.
