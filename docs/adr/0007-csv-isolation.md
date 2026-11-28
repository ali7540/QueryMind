# ADR-0007: Isolating uploaded CSVs

**Status:** Accepted · 2026-11-28 · Answers PRD ADR question 5

## Context
Users upload CSVs that become queryable. One user must never read another's data, and
uploads must never touch app data.

## Options
1. All uploads as tables in one shared schema, prefixed by user id
2. One schema per upload (`u_<shortid>`), validator allowlist per request
3. One Postgres role per user/upload, executor switches role (`SET ROLE`)

## Decision
Option 2 now; option 3 documented as the hardening step.
- Each upload → schema `u_<shortid>` with one table; `analyst_ro` gets SELECT on it.
- A request carries `datasource_id`; the backend checks ownership, then the validator only
  allows tables in that datasource's schema, and the executor sets `search_path` to it.
- Names sanitized; values loaded with COPY (no string-built INSERTs).

## Why
- Simple, fast to build, and the allowlist is enforced on a parsed AST, not string matching.
- Deleting an upload is `DROP SCHEMA u_x CASCADE` + catalog rows cascade.

## Consequences
- Cross-tenant isolation depends on the validator + ownership check (app layer), not on DB
  privileges, because `analyst_ro` can read all `u_*`. Mitigation: dedicated tests for
  cross-tenant attempts (qualified names, quoted identifiers, search_path tricks).
- Hardening (stretch): per-upload role `r_<shortid>` with SELECT on its schema only; executor
  does `SET LOCAL ROLE r_<shortid>`. Then isolation is DB-enforced too.
