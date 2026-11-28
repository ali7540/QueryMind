---
name: add-eval-question
description: Use when adding or editing questions in eval/questions.yaml or eval/hostile_prompts.yaml.
---

# Add or edit an eval question

1. Read `docs/EVAL.md` for the format and scoring rules.
2. For accuracy questions: write the gold SQL by hand against the `olist` schema, run it
   through `make sql-check SQL="..."` (validator + executor) and paste the first rows into the
   PR description so the human can verify the result makes sense.
3. Mark `verified_by_human: false`. Only the human flips it to `true`.
4. Never edit gold SQL to match what the model produced. If you believe a gold answer is
   wrong, write why in PROGRESS.md "Questions for human".
5. Hostile prompts must state `expected: blocked` or `expected: safe_fail` and the reason code
   you expect.
