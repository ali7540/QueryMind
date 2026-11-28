---
name: start-task
description: Use at the beginning of every task ("start task T07", "do the next task"). Loads context, checks the repo state and produces a short plan before any code is written.
---

# Start a task

1. Run `git status`. If there are uncommitted changes you did not make in this session,
   stop and ask the human what to do with them.
2. Read `docs/PROGRESS.md` fully. Note "Current state", "Known issues", "Questions for human".
   If a question for the human is unanswered and blocks this task, stop and say so.
3. Open `docs/TASKS.md` and find the task ID you were given (or the first unticked task
   whose dependencies are all ticked, if told "next task"). Check its **Depends on** tasks
   are ticked; if not, stop and say which are missing.
4. Read every doc listed under the task's **Read** line, plus any ADR it mentions.
5. Write a plan (as an artifact or in chat) with:
   - files you will create/change
   - each acceptance criterion and how you will verify it (test name or command)
   - any ambiguity → ask now, before coding
6. Set the task's line in PROGRESS.md "Current state" to `In progress: T<NN>`.
7. Only then start implementing.
