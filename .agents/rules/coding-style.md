---
trigger: always_on
description: General coding style for backend and frontend.
---

# Coding style

## General
- Small, single-purpose functions; descriptive names; no clever one-liners.
- No dead code, commented-out code, or TODOs without a matching entry in docs/PROGRESS.md.
- Errors: never swallow exceptions. Log with context, then raise a typed error or return a
  typed error response.
- Config only through `app/core/config.py` (pydantic-settings) on the backend and
  `src/lib/env.ts` on the frontend. Never read `os.environ` elsewhere.
- Prefer clarity over abstraction. Add an abstraction only when there are two real users of it.

## Python (backend)
- Python 3.12, full type hints, `mypy --strict` clean for `app/`.
- Formatting and linting: `ruff format` + `ruff check`.
- Async all the way for I/O (FastAPI routes, DB, HTTP to LLMs).
- Pydantic models for every request/response body — no raw dicts across the API boundary.
- Layering: `api/` (routes, thin) → `pipeline/`, `auth/`, `datasources/` (logic) → `db/`, `llm/`, `sql/` (infrastructure). Routes never touch SQLAlchemy sessions directly beyond dependency injection.
- Logging: `structlog` JSON logs; include `request_id`, `user_id`, `message_id` where known. Never log passwords, tokens, API keys, or full CSV contents.

## TypeScript (frontend)
- `strict: true`; no `any` (use `unknown` + narrowing).
- Server components by default; `"use client"` only where needed (chat, charts, forms).
- All API calls go through `src/lib/api.ts` (typed fetch wrapper). Types in `src/lib/types.ts`
  mirror `docs/API.md` exactly.
- Components: shadcn/ui primitives; one component per file; PascalCase file names in `components/`.
- Handle loading, empty and error states for every data view.
