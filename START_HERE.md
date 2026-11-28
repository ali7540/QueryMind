# START HERE (for you, the human)

## 1. Set up
1. Create a new GitHub repo and copy everything from this folder into it. Commit:
   `T00: project design docs`.
2. Open the folder in Antigravity. It loads `AGENTS.md` and `.agents/rules/` automatically,
   and finds the skills in `.agents/skills/` (start-task, finish-task, fix-bug, add-eval-question).
3. Read `docs/PRD.md` and `docs/TASKS.md` once so you know the plan.

## 2. Daily loop with Antigravity
Start each session with a prompt like:
> Use the start-task skill for T01. Show me your plan before writing code.

After it finishes:
> Use the finish-task skill.

Then **review the diff yourself** before accepting. One task per session/conversation.

## 3. Tasks that need you (👤 in TASKS.md)
| Task | What you do |
|---|---|
| T04 | Download the Olist datasets from Kaggle into `data/raw/` ("Brazilian E-Commerce Public Dataset by Olist" and "Marketing Funnel by Olist") |
| T06 | Create a Google OAuth Client ID (Web) in Google Cloud Console |
| T08 | Get a Gemini API key from Google AI Studio and pick current model names |
| T09 | Review `olist_descriptions.yaml` for correctness |
| T18 | Verify all 40 gold SQL answers (most important human job in the project) |
| T23 | Create a Sentry project |
| T25 | Create Neon, Render and Vercel projects; set env vars |
| T26 | Write CONCEPTS.md in your own words; record the demo video |

## 4. When you're stuck
Bring the error, the task ID and the relevant part of `docs/PROGRESS.md` back to the
design chat. Design changes get made in the docs first, then the agent implements them.
