# AGENTS.md — QueryMind: Text-to-SQL Analytics Assistant

You are the implementing engineer. The design is already decided and lives in `docs/`.
Your job is to build it task by task, exactly as specified, and keep the docs truthful.

## Project in one paragraph
Users sign in, pick a data source (the built-in Olist e-commerce database or a CSV they
uploaded), and ask questions in plain English. The backend picks the relevant tables,
asks Gemini for one SELECT statement, validates it through several safety layers, runs it
read-only, and returns a table, a chart, the SQL and a plain-English explanation. Users can
edit and re-run the SQL, ask follow-ups, and save queries. An evaluation suite measures
accuracy (40 questions) and safety (15 hostile prompts), shown on a dashboard.

## Read before every task (in this order)
1. `docs/PROGRESS.md` — where we are, what broke last time
2. `docs/TASKS.md` — find the task you were given; read its acceptance criteria
3. Only the design docs the task touches:
   - `docs/PRD.md` (requirements) · `docs/ARCHITECTURE.md` (components, folders)
   - `docs/API.md` (endpoints, shapes) · `docs/DB_SCHEMA.md` (tables, roles)
   - `docs/LLM_PIPELINE.md` (prompting, validation, fallback) · `docs/EVAL.md`
   - `docs/adr/` (decisions — do not reverse them)

## Tech stack (fixed — do not swap without an ADR approved by the human)
- Frontend: Next.js (App Router) + TypeScript, Tailwind CSS, shadcn/ui, Recharts, TanStack Table
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + asyncpg, Alembic
- SQL safety: `sqlglot` (postgres dialect)
- LLM: Gemini via the `google-genai` SDK (primary) → Ollama (local fallback) → Mock (tests)
- DB: PostgreSQL 16 + pgvector (local via Docker Compose; Neon in production)
- Auth: FastAPI-issued JWT access token + httpOnly refresh cookie; Google ID-token login
- Tests: pytest + pytest-asyncio + httpx; Playwright for one end-to-end flow
- Deploy: Vercel (frontend), Render (backend Docker), Neon (DB), GitHub Actions, Sentry

## Commands
```
make up            # start postgres (docker compose)
make roles         # create app_rw / analyst_ro roles + grants
make migrate       # alembic upgrade head
make load-olist    # load Olist CSVs from data/raw into schema olist
make catalog       # build schema catalog + embeddings
make dev           # backend :8000 and frontend :3000
make test          # backend pytest + frontend lint/typecheck
make eval          # run 40-question accuracy eval + 15 hostile prompts
make lint          # ruff + mypy (backend), eslint + tsc (frontend)
make llm-smoke     # one real call per configured LLM provider
make sql-check SQL="SELECT ..."   # run SQL through validator + executor
```
If a command does not exist yet and your task needs it, add it to the Makefile.

## Non-negotiable rules
1. **One task at a time.** Do only the task you were given. If you notice other work, add it
   to `docs/PROGRESS.md` under "Follow-ups" — do not do it.
2. **Every acceptance criterion must be met** before you call a task done. If one can't be
   met, stop and explain why in PROGRESS.md; do not quietly skip it.
3. **Never execute LLM- or user-written SQL except through `app/sql/validator.py` +
   `app/sql/executor.py`.** No other code path may run analytics SQL. See `.agents/rules/sql-safety.md`.
4. **Never commit secrets.** Config comes from environment variables; update `.env.example`
   whenever you add one.
5. **Follow the API and schema docs exactly.** If you must change an endpoint, table or
   response shape, update `docs/API.md` / `docs/DB_SCHEMA.md` in the same change and note it
   in PROGRESS.md.
6. **Tests come with code.** Every new module gets unit tests; every endpoint gets at least
   one happy-path and one failure-path test. Tests must not call real Gemini — use `MockProvider`.
7. **Schema changes only via Alembic migrations.** Never edit the DB by hand.
8. **Don't add dependencies casually.** If you add one, say why in PROGRESS.md.
9. **Ask, don't guess,** when a requirement is ambiguous — write the question in PROGRESS.md
   under "Questions for human" and stop if it blocks you.

## Definition of done (every task)
- [ ] All acceptance criteria in `docs/TASKS.md` met
- [ ] `make lint` and `make test` pass
- [ ] Docs updated if behaviour/API/schema changed
- [ ] `docs/PROGRESS.md` updated (what was done, how verified, follow-ups)
- [ ] Any bug fixed along the way logged in `ERRORS.md`
- [ ] Task ticked `[x]` in `docs/TASKS.md`
- [ ] Changes committed: `T<NN>: <short summary>`

## Repository layout (target)
```
backend/app/{api,core,db,auth,llm,schema_catalog,sql,pipeline,datasources,eval}/
backend/tests/   backend/alembic/   backend/scripts/
frontend/src/{app,components,lib}/
eval/questions.yaml   eval/hostile_prompts.yaml
data/raw/  (git-ignored Olist CSVs)
docs/  .agents/
```
Details: `docs/ARCHITECTURE.md`.
