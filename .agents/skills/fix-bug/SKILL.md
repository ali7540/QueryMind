---
name: fix-bug
description: Use when a test fails, an error is reported, or behaviour does not match the docs. Enforces root-cause debugging and an ERRORS.md entry.
---

# Fix a bug

1. Reproduce it. Record the exact error message and the command/steps that trigger it.
2. Search `ERRORS.md` — has this happened before? If yes, apply the known lesson.
3. State a hypothesis before changing code. Test it with the smallest experiment
   (log line, failing test, REPL). If wrong, write the next hypothesis — don't shotgun edits.
4. Write a regression test that fails now.
5. Fix the **root cause**, not the symptom. Never fix a bug by loosening a safety check,
   disabling a test, or widening a timeout without saying so explicitly.
6. Confirm the regression test passes and the full suite is green.
7. Add an `ERRORS.md` entry: symptom, exact error, initial hypothesis, root cause, fix, lesson.
