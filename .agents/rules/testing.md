---
trigger: always_on
description: Testing requirements for every task.
---

# Testing rules

- Backend tests live in `backend/tests/`, mirroring `app/` structure.
- Use the real Postgres from Docker Compose for integration tests (a separate `test` database,
  created by fixtures). Do not mock the database for SQL safety or executor tests.
- **Never call the real Gemini API in tests.** Inject `MockProvider` (returns scripted JSON).
  The only code allowed to call Gemini for real is `make eval` and manual runs.
- Each endpoint: at least one success test and one failure test (401, 422, or domain error).
- Each bug fix: add a regression test that fails before the fix.
- Frontend: `eslint` + `tsc --noEmit` must pass. One Playwright test covers
  login → ask question → see table + chart → edit SQL → re-run (added in T26).
- A task is not done if any test is skipped, xfail-ed or deleted to make the suite pass.
  If a test is genuinely wrong, explain why in PROGRESS.md before changing it.
