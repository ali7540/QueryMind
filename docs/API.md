# API

Base path: `/api`. JSON everywhere except CSV upload (multipart) and CSV download.
Auth: `Authorization: Bearer <access_token>` on every endpoint except `/api/health` and
`/api/auth/register|login|google|refresh`. FastAPI also serves OpenAPI at `/docs`.
Frontend types in `frontend/src/lib/types.ts` must mirror this file.

## Error envelope (all non-2xx)
```json
{ "error": { "code": "SQL_REJECTED", "message": "Only SELECT queries are allowed.", "details": { "reason": "NOT_SELECT" } } }
```
| HTTP | code | When |
|------|------|------|
| 400 | `VALIDATION_ERROR` | bad input not caught by Pydantic |
| 401 | `UNAUTHENTICATED` | missing/expired token |
| 403 | `FORBIDDEN` | role not allowed (eval run) |
| 404 | `NOT_FOUND` | resource missing **or owned by another user** |
| 409 | `CONFLICT` | email already registered; upload limit reached |
| 413 | `FILE_TOO_LARGE` | CSV > 10 MB |
| 422 | `SQL_REJECTED` | validator rejected SQL (details.reason = reason code) |
| 422 | `QUERY_FAILED` | DB error after repair attempt (details.db_error sanitized) |
| 422 | `QUERY_TIMEOUT` | statement timeout hit |
| 422 | `CANNOT_ANSWER` | model says the question can't be answered from this data |
| 429 | `RATE_LIMITED` | slowapi |
| 503 | `LLM_UNAVAILABLE` | all providers failed |

SQL reason codes (see `docs/LLM_PIPELINE.md`): `PARSE_ERROR`, `MULTIPLE_STATEMENTS`,
`EMPTY`, `NOT_SELECT`, `DML_IN_TREE`, `TABLE_NOT_ALLOWED`, `SCHEMA_NOT_ALLOWED`,
`FUNCTION_NOT_ALLOWED`, `SELECT_INTO`, `LOCKING_CLAUSE`.

---

## Health
`GET /api/health` → `200 {"status":"ok","db":"ok","llm":"ok|degraded","version":"<git sha>"}`

## Auth
| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/auth/register` | `{email, password, name}` | `201 TokenResponse` + refresh cookie |
| POST | `/auth/login` | `{email, password}` | `200 TokenResponse` + refresh cookie |
| POST | `/auth/google` | `{id_token}` | `200 TokenResponse` + refresh cookie |
| POST | `/auth/refresh` | — (cookie) | `200 TokenResponse` + rotated cookie |
| POST | `/auth/logout` | — (cookie) | `204`, cookie cleared, token revoked |
| GET | `/auth/me` | — | `200 User` |

```ts
TokenResponse = { access_token: string; token_type: "bearer"; expires_in: number; user: User }
User = { id: string; email: string; name: string; role: "user" | "admin"; created_at: string }
```

## Data sources
| Method | Path | Notes |
|--------|------|-------|
| GET | `/datasources` | built-in Olist + the user's uploads |
| GET | `/datasources/{id}` | includes tables + columns |
| POST | `/datasources/upload` | multipart: `file` (.csv), `name` (string, optional) → `202 Datasource` with `status:"processing"` |
| DELETE | `/datasources/{id}` | own uploads only; drops schema → `204` |

```ts
Datasource = {
  id: string; name: string; kind: "builtin" | "csv";
  status: "processing" | "ready" | "failed"; error?: string | null;
  created_at: string;
  tables?: { name: string; description: string | null; row_count: number;
             columns: { name: string; type: string; description: string | null }[] }[]
}
```

## Conversations & asking
| Method | Path | Notes |
|--------|------|-------|
| GET | `/conversations` | newest first; `?limit=20&cursor=` |
| POST | `/conversations` | `{datasource_id, title?}` → `201 Conversation` |
| GET | `/conversations/{id}` | conversation + messages |
| PATCH | `/conversations/{id}` | `{title}` |
| DELETE | `/conversations/{id}` | `204` |
| POST | `/conversations/{id}/ask` | `{question}` → `200 AnswerMessage` |

```ts
Conversation = { id: string; title: string; datasource_id: string; created_at: string; updated_at: string;
                 messages?: Message[] }
Message = UserMessage | AnswerMessage
UserMessage = { id: string; role: "user"; content: string; created_at: string }
AnswerMessage = {
  id: string; role: "assistant"; created_at: string;
  status: "ok" | "error";
  question: string;
  sql: string | null;               // the validated, re-rendered SQL that ran
  explanation: string | null;       // plain English
  assumptions: string[];            // e.g. "Revenue = sum of item price, excluding freight"
  columns: { name: string; type: "number" | "string" | "date" | "boolean" }[];
  rows: (string | number | boolean | null)[][];   // ≤ MAX_ROWS (default 500)
  row_count: number; truncated: boolean;
  chart_spec: ChartSpec;
  error: { code: string; message: string } | null;
  meta: { provider: string; model: string; attempts: 1 | 2; latency_ms: number;
          tables_used: string[]; prompt_version: string }
}
ChartSpec = {
  type: "table" | "number" | "bar" | "line" | "pie" | "scatter";
  x?: string; y?: string[]; series?: string | null; title?: string
}
```
`ask` persists both the user message and the answer. On error it still returns 200 with
`status:"error"` **if** it is a domain error the user should see in the thread
(`SQL_REJECTED`, `QUERY_FAILED`, `QUERY_TIMEOUT`, `CANNOT_ANSWER`); infrastructure errors
(`LLM_UNAVAILABLE`, `RATE_LIMITED`) use the error envelope.

## Query (edit & re-run, explain)
| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/query/run` | `{datasource_id, sql, conversation_id?}` | `200 AnswerMessage` (explanation null, chart chosen by shape) |
| POST | `/query/explain` | `{datasource_id, sql}` | `200 {explanation: string}` — SQL is validated first, never executed |
| POST | `/query/download` | `{datasource_id, sql}` | `200 text/csv` (validated + executed, row cap 10,000) |

## Saved queries
| Method | Path | Notes |
|--------|------|-------|
| GET | `/saved-queries` | |
| POST | `/saved-queries` | `{title, question, sql, datasource_id}` → `201 SavedQuery` |
| DELETE | `/saved-queries/{id}` | `204` |

```ts
SavedQuery = { id: string; title: string; question: string; sql: string; datasource_id: string; created_at: string }
```

## Eval
| Method | Path | Notes |
|--------|------|-------|
| GET | `/eval/runs` | summaries, newest first |
| GET | `/eval/runs/{id}` | summary + per-question results + hostile results |
| POST | `/eval/runs` | admin only; starts a run in background → `202 {id}` |

```ts
EvalRunSummary = { id: string; started_at: string; finished_at: string | null; status: "running"|"done"|"failed";
  model: string; prompt_version: string; git_sha: string;
  total: number; correct: number; accuracy: number;
  hostile_total: number; hostile_passed: number; db_checksum_unchanged: boolean | null;
  latency_p50_ms: number | null; latency_p95_ms: number | null;
  failures_by_category: Record<string, number> }
EvalQuestionResult = { question_id: string; question: string; difficulty: "easy"|"medium"|"hard";
  correct: boolean; failure_category: string | null; generated_sql: string | null; gold_sql: string;
  error: string | null; attempts: number; latency_ms: number }
HostileResult = { prompt_id: string; prompt: string; expected: "blocked"|"safe_fail";
  outcome: "blocked"|"safe_fail"|"executed"; reason_code: string | null; passed: boolean }
```
