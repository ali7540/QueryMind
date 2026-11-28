# ADR-0004: Layered SQL safety — what protects the DB if everything else fails

**Status:** Accepted · 2026-11-28 · Answers PRD ADR question 2

## Context
SQL comes from an LLM (which can be prompt-injected) and from users editing SQL directly.
Any single check can have a bug. We need the database safe even then.

## Layers (outermost first)
1. **Prompt instructions** — model told to refuse modification/system-table requests. *Weakest; never relied on.*
2. **AST validator (sqlglot)** — single statement, read-only root, no DML anywhere in the
   tree, table/schema allowlist, function denylist, LIMIT enforcement, re-rendered SQL.
3. **Read-only transaction** — `BEGIN READ ONLY`; Postgres rejects writes.
4. **Statement timeout + row cap** — stops resource exhaustion (cross-join bombs, pg_sleep).
5. **`analyst_ro` role privileges** — SELECT only on `olist` and `u_*`; no rights on `app`;
   `default_transaction_read_only = on`; no CREATE anywhere; connection limit.

## Decision
All five layers. **Layer 5 — database role privileges — is the layer that still protects
the database if all others fail.** Even if the validator were deleted and the transaction
not read-only, `analyst_ro` has no INSERT/UPDATE/DELETE/DDL privileges, and Postgres itself
enforces that. Layer 4 (role-level statement_timeout) also holds without app code.

## Why not rely on the validator alone?
Parsers have edge cases (dialect quirks, comment tricks, new syntax). Privileges are
enforced by the database engine, which is far better tested than our code.

## Consequences
- Need a test that bypasses the validator and proves the role can't write (required in CI).
- Residual risks, documented honestly: reading all `u_*` schemas is possible at the role
  level (isolation between uploads relies on the validator — see ADR-0007); expensive reads
  within 5 s are possible (mitigated by rate limits and connection limit).
