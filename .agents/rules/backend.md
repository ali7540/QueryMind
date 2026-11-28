---
trigger: glob
description: Backend conventions for the FastAPI service.
globs: "backend/**/*.py"
---

# Backend rules

- Two database engines, never mixed:
  - `app_engine` (role `app_rw`) — app schema only (users, conversations, …).
  - `analyst_engine` (role `analyst_ro`) — used **only** by `app/sql/executor.py`.
- Routes are thin: validate input (Pydantic), call a service, return a response model.
- Error responses always use the envelope in `docs/API.md`:
  `{"error": {"code": "...", "message": "...", "details": {...}}}`.
- LLM access only through `app/llm/router.py` (`LLMRouter`), never a provider directly.
- Prompts live as versioned files in `app/pipeline/prompts/` (e.g. `sql_generation_v1.md`).
  Changing a prompt = new version file + bump `PROMPT_VERSION`; eval runs record it.
- Every `ask` and `run` writes a row to `app.messages` / `app.query_audit` with latency,
  provider, attempts, validation outcome.
- Background-ish work (CSV catalog building) runs with FastAPI `BackgroundTasks`; the
  datasource `status` field (`processing` → `ready` | `failed`) reflects progress.
