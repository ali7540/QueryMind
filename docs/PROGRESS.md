# PROGRESS

The agent updates this file at the end of every task (see `finish-task` skill).
Newest log entries at the top.

## Current state
- Phase: Week 2 — The core pipeline
- In progress: —
- Next task: **T10 · Schema retriever**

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

## Log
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
