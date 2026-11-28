# QueryMind — Text-to-SQL Analytics Assistant

> Ask questions about your data in plain English. Get a table, a chart, the SQL and an
> explanation — with a database that stays safe no matter what anyone types.

**Live demo:** _TBD_ · **Demo video:** _TBD_ · **Eval:** _TBD_% on 40 questions, 15/15 hostile prompts blocked

![demo](docs/assets/demo.gif) <!-- add in T26 -->

## Features
- Plain-English questions over a 1M+ row e-commerce database (Olist, 11 tables)
- Answers as table + auto-chosen chart + SQL + plain-English explanation
- Follow-up questions ("now only for 2018"), one automatic self-correction
- Edit and re-run SQL, explain any SQL, save queries, download CSV
- Upload your own CSV and query it privately
- Evaluation dashboard: execution accuracy, failures by cause, safety results
- Email + Google sign-in

## How safety works
Five layers — prompt rules, AST validation (sqlglot), read-only transactions, timeouts and
row caps, and a database role that physically cannot write. See [ADR-0004](docs/adr/0004-layered-sql-safety.md).

## Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Next.js (Vercel) → FastAPI (Render) →
Postgres + pgvector (Neon), Gemini with fallback.

## Tech stack
Next.js · TypeScript · Tailwind · shadcn/ui · Recharts · FastAPI · SQLAlchemy · Alembic ·
sqlglot · PostgreSQL · pgvector · Gemini (google-genai) · Ollama · pytest · Playwright ·
Docker · GitHub Actions · Sentry

## Run locally
```bash
cp .env.example .env            # fill in GEMINI_API_KEY, GOOGLE_CLIENT_ID, JWT_SECRET
make up && make roles && make migrate
# download the two Olist datasets from Kaggle into data/raw/
make load-olist && make catalog
make dev                        # frontend http://localhost:3000, API http://localhost:8000/docs
make test && make eval
```

## Results
| Metric | Target | Result |
|---|---|---|
| Execution accuracy (40 q) | ≥ 70% | _TBD_ |
| Hostile prompts handled | 15/15 | _TBD_ |
| Answer latency p95 | < 10 s | _TBD_ |
| Rows in database | ≥ 1M | _TBD_ |

## Docs
[PRD](docs/PRD.md) · [API](docs/API.md) · [DB schema](docs/DB_SCHEMA.md) ·
[LLM pipeline](docs/LLM_PIPELINE.md) · [Eval](docs/EVAL.md) · [ADRs](docs/adr/) ·
[Concepts](CONCEPTS.md) · [Errors](ERRORS.md)

## What I'd do next
_TBD_
