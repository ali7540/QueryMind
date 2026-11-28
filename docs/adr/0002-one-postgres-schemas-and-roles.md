# ADR-0002: One Postgres database, separated by schemas and roles

**Status:** Accepted · 2026-11-28

## Context
We store app data (users, conversations) and analytics data (Olist, CSV uploads), and the
analytics side runs model-written SQL. Free tiers give us one database.

## Options
1. Two databases (app DB + analytics DB)
2. One database, separate schemas (`app`, `olist`, `u_*`) and separate login roles
3. One database, one schema, one role

## Decision
Option 2. `app_rw` owns `app`; `analyst_ro` can only SELECT from `olist` and `u_*` and is
read-only by default at the role level.

## Why
- Fits the free tier (Neon gives one project/database comfortably).
- Role separation gives the same security property that matters: the role that runs
  model-written SQL cannot see or touch `app`.
- pgvector catalog and analytics live together, so no cross-DB plumbing.

## Consequences
- Heavy analytics queries share CPU with the app; mitigated by statement_timeout and a
  connection limit on `analyst_ro`.
- If we ever need stronger isolation, `analyst_engine` can point at a read replica or a
  separate database with no code changes beyond the URL.
