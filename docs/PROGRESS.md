# PROGRESS

The agent updates this file at the end of every task (see `finish-task` skill).
Newest log entries at the top.

## Current state
- Phase: Week 1 — Foundation
- In progress: —
- Next task: **T02 · Backend skeleton**

## Environment facts (fill in as they become known)
- Gemini models in use: generation `___`, fallback `___`, embeddings `___` (dim 768)
- Ollama model (local): `___`
- Olist row counts loaded: `___`
- Deployed URLs: frontend `___`, backend `___`

## Known issues
- (none yet)

## Questions for human
- (none yet)

## Follow-ups (noticed, not done)
- (none yet)

## Dependencies added (and why)
- `fastapi`, `uvicorn[standard]` (backend web framework + ASGI server, T01)
- `ruff`, `mypy`, `pytest`, `pytest-asyncio`, `httpx` (backend lint, typecheck, test dev dependencies, T01)
- `next`, `react`, `react-dom`, `tailwindcss`, `eslint`, `typescript`, `shadcn/ui` (frontend scaffold, T01)

## Eval history
| date | run id | model | prompt | accuracy | hostile | p95 ms | change tested |
|------|--------|-------|--------|----------|---------|--------|---------------|

## Log
### 2026-11-28 — T01 · Repo scaffold
- Moved project files to repo root (`/Users/faizali1/Documents/QueryMind`).
- Created `backend/` (`pyproject.toml`, `app/main.py` placeholder, `tests/test_placeholder.py`, `.venv`), `frontend/` (Next.js App Router + TS + Tailwind + `shadcn/ui`), `docker-compose.yml` (`pgvector/pgvector:pg16`), `Makefile` (`up`, `down`, `dev`, `test`, `lint`), `.gitignore`, `.pre-commit-config.yaml`, `data/raw/`, and `reports/`.
- Verified: `make up` + `CREATE EXTENSION IF NOT EXISTS vector;` (`vector 0.8.7`), `make lint` (`ruff`, `mypy`, `eslint`, `tsc --noEmit`), `make test` (`1 passed`), and dev servers (`:8000` JSON ok, `:3000` HTTP 200).
### 2026-11-28 — Design
- PRD, architecture, API, DB schema, LLM pipeline, eval spec, 8 ADRs, task plan written.
- Decisions: FastAPI + Next.js, Gemini (free tier) with Gemini-lite/Ollama fallback,
  Olist data, backend-owned JWT auth, CSV upload (no external DB connections), 3–4 weeks,
  Vercel + Render + Neon.
