---
name: finish-task
description: Use when you believe a task is complete. Verifies every acceptance criterion, runs checks, updates docs and commits.
---

# Finish a task

1. Re-open the task in `docs/TASKS.md`. For **each** acceptance criterion, show the evidence:
   test name + passing output, command output, or screenshot. Any criterion without evidence
   means the task is not done — go back and finish it.
2. Run `make lint` and `make test`. Both must pass with no skipped or deleted tests.
3. If behaviour, endpoints, tables or env vars changed, confirm `docs/API.md`,
   `docs/DB_SCHEMA.md`, `.env.example` match the code.
4. Update `docs/PROGRESS.md`:
   - add a dated entry under "Log": task ID, what was built, how it was verified
   - update "Current state" and "Next task"
   - add anything noticed but not done to "Follow-ups"
   - add any new dependency and the reason
5. If you fixed any bug during the task, add an entry to `ERRORS.md` (template at top of file).
6. Tick the task `[x]` in `docs/TASKS.md`.
7. Commit: `T<NN>: <short summary>`. Do not push unless asked.
8. Give the human a 3–5 line summary: done, how verified, anything they must do
   (e.g. add an API key, review gold SQL).
