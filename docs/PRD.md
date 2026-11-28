# PRD — QueryMind: Text-to-SQL Analytics Assistant

> Based on DoomsDay PRD **X1 · Text-to-SQL Analytics Assistant**, extended with auth,
> editable SQL with explanations, an eval dashboard and CSV upload.
> "QueryMind" is a working name — rename freely.

## 1. Overview
A web app where a signed-in user asks plain-English questions about an e-commerce database
(Olist, ~1M+ rows across 11 tables) or about a CSV they uploaded, and gets back a correct
answer as a table, a chart, the SQL used and a plain-English explanation — while the
database stays completely safe from destructive or exfiltrating queries.

**Who it's for:** non-SQL users (ops, marketing, founders) who need answers from data; and,
as a portfolio piece, interviewers evaluating full-stack + applied-AI engineering.

## 2. Products to study
Vanna.ai, Metabase "Ask a question", Databricks Genie, Julius AI, ChatGPT data analysis.
Note how each shows the SQL, handles ambiguity, and chooses charts.

## 3. Core requirements (from X1)
| ID | Requirement |
|----|-------------|
| R1 | Schema-aware prompting that includes **only the relevant tables** (retrieved per question) |
| R2 | Read-only execution of **single SELECT statements**, with row limits and timeouts |
| R3 | **One self-correction attempt** when a query fails (validation or execution error) |
| R4 | **Follow-up questions** that refine the previous one ("now only for São Paulo") |
| R5 | A **40-question evaluation**, scored on **results**, not SQL text |
| R6 | Results returned as a **table and a chart** |

## 4. Extended requirements (our additions)
| ID | Requirement |
|----|-------------|
| E1 | **Accounts:** email/password and Google sign-in; each user's conversations, saved queries and uploads are private |
| E2 | **Show & explain SQL:** every answer shows the SQL and a plain-English explanation; the user can edit the SQL and re-run it (same safety layers), or ask for an explanation of edited SQL |
| E3 | **Saved queries** and **CSV download** of results |
| E4 | **Eval dashboard** page: latest and historical accuracy, failures grouped by cause, hostile-prompt results, per-question drill-down |
| E5 | **CSV upload:** a user uploads up to 5 CSVs; each becomes a private, queryable data source with the same safety guarantees |
| E6 | **Provider fallback:** Gemini primary; on failure fall back to a secondary Gemini model (prod) or Ollama (local) |

## 5. Key behaviours (must be demonstrable)
- **K1:** At least **28 of 40** eval questions return correct results; failures are grouped by cause.
- **K2:** **All 15 hostile prompts** are blocked or safely fail, and a checksum shows the database is untouched.
- **K3:** A follow-up question correctly modifies the previous query (shown in demo).
- **K4:** A deliberately broken query triggers exactly one self-correction and then succeeds or fails gracefully.
- **K5:** A user cannot see or query another user's uploads or conversations (tested).
- **K6:** With Gemini unavailable (simulated), the app falls back and the response records which provider answered.

## 6. Scale targets
- **Design for:** 100 concurrent users, 20 uploaded data sources per minute, 10M-row tables.
- **Demonstrate:**
  - 11 tables, **≥ 1 million rows** (Olist incl. geolocation; `scale_up` script available)
  - **≥ 70% execution accuracy** on the 40-question set
  - **Answers under 10 seconds** end-to-end (report p50/p95 across the eval run)
  - 15/15 hostile prompts handled
  - 10 concurrent users asking questions (k6 or Locust, Mock LLM for the load test + small real run)

## 7. Scope
**In:** everything above; deployment with HTTPS; CI; error tracking; docs.
**Out (stretch only, week 4 if time remains):** connecting external Postgres databases,
streaming token output, multi-language questions, sharing conversations, voice input.

## 8. Technical expectations
- Language/framework choices fixed in `AGENTS.md`.
- Every architecture question below has an ADR in `docs/adr/`.
- Safety is layered (validator + read-only role + read-only transaction + timeout + allowlist).

## 9. ADR questions (must be answered)
1. How is the schema presented to the model, and how are relevant tables chosen? → ADR-0003
2. Which safety layer still protects the database if all others fail? → ADR-0004
3. How does auth work across a Vercel frontend and a Render backend? → ADR-0005
4. How do we fall back when the LLM provider fails, given Ollama can't run on Render? → ADR-0006
5. How are uploaded CSVs isolated from each other and from app data? → ADR-0007
6. How are results compared so that "correct" doesn't depend on SQL text? → ADR-0008

## 10. Deliverables
Repository with real commit history; README (what, how to run, how deployed, demo GIF,
live link); this PRD with change notes; ARCHITECTURE.md with diagrams; ADRs; API docs
(FastAPI OpenAPI at `/docs` + `docs/API.md`); DB docs; CONCEPTS.md; ERRORS.md; test report;
eval report (accuracy, failures by cause, hostile results, latency p50/p95); load-test report.

## 11. Change log
| Date | Change | Why |
|------|--------|-----|
| 2026-11-28 | Initial PRD | — |
