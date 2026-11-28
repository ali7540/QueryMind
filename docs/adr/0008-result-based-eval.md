# ADR-0008: Comparing results, not SQL text

**Status:** Accepted · 2026-11-28 · Answers PRD ADR question 6

## Context
Many different SQL queries answer the same question (different aliases, join order,
CTE vs subquery, extra columns). String or AST comparison would mark correct answers wrong.

## Decision
Execute gold and generated SQL; compare result sets (details in `docs/EVAL.md`):
row count, multiset of rows after matching gold columns to generated columns by contents,
numeric tolerance, timestamp precision, and row order only when the question implies ordering.
Extra columns in the generated result are allowed.

## Why
Matches what the user actually cares about: the answer. It's the standard "execution
accuracy" metric used in text-to-SQL benchmarks (e.g. Spider, BIRD).

## Consequences
- False positives are possible when wrong SQL happens to return the same rows (e.g. a
  missing filter that removes nothing in this dataset). Mitigation: gold questions chosen so
  filters matter; spot-check passing answers.
- Ambiguous questions ("top sellers" by revenue or by count?) are made unambiguous in the
  question text, or the gold SQL's interpretation is stated in an `assumption` field.
