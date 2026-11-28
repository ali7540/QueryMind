---
trigger: always_on
description: Safety rules for generating, validating and executing analytics SQL. Applies to all work.
---

# SQL safety rules (highest priority after AGENTS.md)

Analytics SQL comes from an LLM or from a user editing it. Treat it as hostile input.

## The only path
`text/LLM output → app/sql/validator.py → app/sql/executor.py`. Nothing else runs analytics SQL.
Never use `text()`/raw execution on analytics SQL anywhere else, including scripts and eval.

## Validator layers (all required, in this order)
1. Parse with `sqlglot.parse(sql, read="postgres")`. Parse error → reject.
2. Exactly **one** statement. Zero or 2+ → reject.
3. Root node must be a read query: `Select`, `Union`/`Intersect`/`Except`, or `With` whose
   body is one of these. Anything else (Insert, Update, Delete, Merge, Create, Drop, Alter,
   Command, Copy, Set, Grant, Transaction…) → reject.
4. Walk the whole tree: reject any DML/DDL node anywhere (e.g. data-modifying CTEs).
5. Table allowlist: every table reference must belong to the selected data source's schema
   (`olist` or that upload's `u_<id>`). Unqualified names are qualified with that schema.
   `pg_catalog`, `information_schema`, `app`, other `u_*` schemas → reject.
6. Function denylist: `pg_sleep*`, `pg_read_file`, `pg_read_binary_file`, `pg_ls_dir`,
   `pg_stat_file`, `lo_*`, `dblink*`, `set_config`, `current_setting`, `pg_terminate_backend`,
   `pg_cancel_backend`, `pg_reload_conf`, `query_to_xml`, `copy*`, plus anything starting
   with `pg_` unless explicitly allowlisted. Reject `SELECT ... INTO`, `FOR UPDATE/SHARE`.
7. Row limit: if no LIMIT, add `LIMIT {MAX_ROWS}`; if LIMIT > MAX_ROWS, lower it.
8. Re-render the SQL from the AST (`expression.sql(dialect="postgres")`) — execute the
   re-rendered SQL, never the original string.

Every rejection returns a typed reason code (see `docs/LLM_PIPELINE.md`) and is written to
`app.query_audit`.

## Executor layers (defence in depth — still required if the validator is perfect)
- Connects with the **`analyst_ro`** role only (separate engine/pool from the app role).
- `BEGIN READ ONLY`; `SET LOCAL statement_timeout = {QUERY_TIMEOUT_MS}`;
  `SET LOCAL search_path = <datasource schema>`; `SET LOCAL idle_in_transaction_session_timeout`.
- Fetch at most MAX_ROWS rows; always ROLLBACK at the end.
- `analyst_ro` has SELECT only on `olist` and on upload schemas — no access to `app`.

## Tests that must always exist and pass
- Every hostile SQL in `backend/tests/sql/test_validator_hostile.py` is rejected with the right code.
- A test proving `analyst_ro` cannot INSERT/UPDATE/DELETE/CREATE even if the validator is bypassed.
- A test proving cross-tenant access (one upload schema reading another) is rejected.
