# CONCEPTS

**Written by you, in your own words.** Interviewers will ask you about these. The coding
agent may add headings, but not the explanations. Aim for 3–6 sentences per concept:
what it is, why this project needs it, and one trade-off.

## Text-to-SQL & LLMs
- [ ] How an LLM turns a question into SQL, and why it hallucinates columns
- [ ] Structured output (JSON schema) — why we don't parse free text
- [ ] Schema linking / retrieval — why "only relevant tables" improves accuracy
- [ ] Embeddings and cosine similarity; pgvector; HNSW index
- [ ] Full-text search (tsvector, ts_rank) and Reciprocal Rank Fusion
- [ ] Self-correction loops — when they help, why we cap them at one
- [ ] Prompt injection — direct vs indirect; why prompts alone can't stop it
- [ ] Provider fallback, rate limits, retries with jitter
- [ ] Execution accuracy vs exact-match evaluation

## SQL & databases
- [ ] Parsing SQL into an AST (sqlglot) vs regex checks
- [ ] Postgres roles, GRANT/REVOKE, schemas, search_path
- [ ] Read-only transactions; statement_timeout
- [ ] Indexes used by this project and how `EXPLAIN ANALYZE` shows they help
- [ ] Joins that multiply rows (fan-out) — the geolocation trap
- [ ] Window functions and CTEs (used in hard eval questions)
- [ ] COPY for bulk loading; why not row-by-row INSERT

## Backend
- [ ] FastAPI dependency injection; async I/O and connection pools
- [ ] JWT access tokens vs refresh tokens; rotation and reuse detection
- [ ] Password hashing with argon2; why not SHA-256
- [ ] Google ID-token verification
- [ ] Rate limiting; idempotency; background tasks
- [ ] Multi-tenant isolation (ADR-0007)

## Frontend
- [ ] Server vs client components in Next.js; rewrites/proxy
- [ ] Keeping tokens in memory vs localStorage (XSS)
- [ ] Choosing a chart from result shape

## DevOps
- [ ] Docker multi-stage builds; CI/CD with GitHub Actions
- [ ] Environment-based config and secret management
- [ ] Observability: logs, error tracking, latency percentiles (p50/p95)
- [ ] Load testing — what "what slowed down first" means
