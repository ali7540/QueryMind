# Architecture

## 1. Component diagram
```mermaid
flowchart LR
  U[Browser] -->|HTTPS| FE[Next.js on Vercel]
  FE -->|rewrite /api/* | BE[FastAPI on Render]
  BE -->|app_rw| APPDB[(Postgres: schema app)]
  BE -->|analyst_ro, READ ONLY| DATA[(Postgres: schema olist + u_* uploads)]
  BE -->|embeddings + generation| GEM[Gemini API]
  BE -.->|local dev fallback| OLL[Ollama]
  BE --> SEN[Sentry]
  GH[GitHub Actions] -->|deploy| FE
  GH -->|deploy| BE
```
`APPDB` and `DATA` are the same Neon Postgres database, separated by schema and role.

## 2. Ask-a-question data flow
```mermaid
sequenceDiagram
  participant FE as Frontend
  participant API as /ask route
  participant P as AskPipeline
  participant R as SchemaRetriever
  participant L as LLMRouter
  participant V as SQLValidator
  participant X as SQLExecutor
  FE->>API: question, datasource_id (+ conversation history server-side)
  API->>P: run(question, ctx)
  P->>R: relevant tables for question (+ previous turn's tables)
  R-->>P: table/column docs, FK joins, sample values
  P->>L: generate_json(prompt v1) → {sql, explanation, chart, assumptions}
  P->>V: validate(sql, datasource)
  alt invalid
    P->>L: repair prompt with reason code (1 attempt)
    P->>V: validate again
  end
  P->>X: execute(safe_sql)
  alt execution error (not timeout)
    P->>L: repair prompt with DB error (only if no attempt used yet)
  end
  X-->>P: columns, rows (≤ MAX_ROWS)
  P->>P: build chart_spec (LLM hint checked against result shape)
  P-->>API: AnswerResponse (persisted to app.messages)
```
Total LLM calls per question: 1 normally, 2 with self-correction. Max one repair per question.

## 3. Backend modules
```
backend/app/
  main.py                 FastAPI app, middleware (request id, CORS, Sentry), routers
  core/config.py          Settings (pydantic-settings) — the only place env is read
  core/logging.py         structlog setup
  core/errors.py          AppError hierarchy → error envelope
  core/rate_limit.py      slowapi limiter
  db/engines.py           app_engine (app_rw) and analyst_engine (analyst_ro)
  db/models.py            SQLAlchemy models for schema app
  auth/                   passwords, jwt, refresh tokens, google verify, deps (current_user)
  llm/
    base.py               LLMProvider protocol: generate_json(), embed()
    gemini.py             GeminiProvider (google-genai SDK)
    ollama.py             OllamaProvider (HTTP to localhost:11434)
    mock.py               MockProvider (scripted responses for tests)
    router.py             LLMRouter: ordered fallback chain, retries, timeouts, metrics
  schema_catalog/
    builder.py            introspect schema → table/column docs, samples, embeddings
    retriever.py          hybrid (vector + full-text) table retrieval + FK expansion
    olist_descriptions.yaml  hand-written business descriptions for olist tables/columns
  sql/
    validator.py          sqlglot layers → ValidatedSQL | ValidationError(code)
    executor.py           analyst_ro read-only execution, timeout, row cap
    serialize.py          Decimal/date/UUID → JSON-safe
  pipeline/
    ask.py                AskPipeline orchestration (generate → validate → execute → repair)
    explain.py            explain arbitrary SQL in plain English
    chart.py              chart_spec selection + shape checks
    context.py            builds follow-up context from previous turns
    prompts/              sql_generation_v1.md, sql_repair_v1.md, explain_v1.md
  datasources/
    service.py            list/get/delete datasources
    csv_loader.py         validate, infer types, create u_<id> schema, COPY, grants
  eval/
    runner.py             runs questions.yaml + hostile_prompts.yaml through AskPipeline
    compare.py            result-set comparison
    checksum.py           DB checksum before/after hostile run
  api/                    routers: auth, datasources, conversations, query, saved, eval, health
backend/scripts/          load_olist.py, scale_up.py, create_roles.sql, build_catalog.py
backend/alembic/          migrations (schema app only)
```

## 4. Frontend structure
```
frontend/src/
  app/(auth)/login, register
  app/(app)/layout.tsx           auth guard + sidebar shell
  app/(app)/chat/page.tsx        new conversation
  app/(app)/chat/[id]/page.tsx   conversation thread
  app/(app)/saved, data, eval
  components/ AnswerCard, ResultTable, ResultChart, SqlPanel, DatasourcePicker,
              ConversationList, UploadDropzone, EvalSummary, EvalFailuresTable
  lib/ api.ts, auth.tsx, types.ts, errors.ts, env.ts
```

## 5. Deployment diagram
```mermaid
flowchart TB
  subgraph Vercel
    NX[Next.js]
  end
  subgraph Render
    DK[FastAPI container - multi-stage Dockerfile]
  end
  subgraph Neon
    PG[(Postgres 16 + pgvector)]
  end
  NX -- /api rewrite --> DK
  DK -- TLS --> PG
  DK --> GM[Gemini API]
  DK --> ST[Sentry]
  GA[GitHub Actions: lint, test, build, deploy] --> NX & DK
```
Free-tier notes: Render free instances sleep after inactivity (first request is slow —
mention in README); Neon free tier has storage limits — check Olist fits (~200–300 MB with
indexes); keep `scale_up` data local-only if it doesn't.

## 6. Key cross-cutting decisions
See `docs/adr/`. Summary:
- 0001 Monorepo, FastAPI + Next.js
- 0002 One Postgres, schemas + roles for separation
- 0003 Hybrid schema retrieval (pgvector + full-text) with FK expansion
- 0004 Layered SQL safety; read-only role is the last line of defence
- 0005 Backend-owned JWT auth, same-origin via Next.js rewrite
- 0006 LLM fallback chain: Gemini primary → Gemini lite (prod) / Ollama (local) → error
- 0007 CSV isolation: one schema per upload, allowlist per request
- 0008 Result-based eval comparison
