# ADR-0001: Monorepo with FastAPI backend and Next.js frontend

**Status:** Accepted · 2026-11-28

## Context
We need a full-stack app with heavy Python-side AI and SQL work (LLM SDKs, sqlglot,
pandas for CSVs) and a polished interactive UI (charts, tables, chat).

## Options
1. Next.js only (API routes in TypeScript)
2. Node/Express backend + Next.js
3. FastAPI backend + Next.js frontend

## Decision
Option 3, in one repository (`backend/`, `frontend/`, shared `docs/`, `eval/`).

## Why
- Python has the best SQL-parsing (sqlglot), data (pandas) and LLM tooling.
- FastAPI gives typed request/response models and free OpenAPI docs.
- Next.js gives a modern React UI and free Vercel hosting.
- One repo keeps API docs, types and tasks in sync for the coding agent.

## Consequences
- Two languages; types must be mirrored by hand (`docs/API.md` → `frontend/src/lib/types.ts`).
  Optional later: generate TS types from OpenAPI.
- Two deploy targets (Vercel + Render).
