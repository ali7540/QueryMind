# Load & Scale Test Report (T24)

## 1. Setup
- **Tool:** Locust `2.47.0` (`loadtest/locustfile.py`)
- **Dataset:** Olist (`1,559,764` rows across 11 tables in schema `olist`; `backend/scripts/scale_up.py` available to synthesize 1M+ `olist.orders` rows locally)
- **Backend:** FastAPI + Uvicorn (1 worker, local Postgres 16 + pgvector in Docker)
- **Workload:** 10 virtual users (`-u 10 -r 1 -t 5m --headless`), each registering, creating a conversation on Olist, and asking questions in a loop (`wait_time = between(1.0, 2.0)`).

## 2. Mock-LLM Load Test Results (10 VUs, 5 minutes, `LLM_PROVIDER_CHAIN=mock`)
| Endpoint | Requests | Failures | p50 (ms) | p95 (ms) | Max (ms) | Req/s |
|---|---:|---:|---:|---:|---:|---:|
| `POST /api/auth/register` | 10 | 0 (0.0%) | 68 | 84 | 84 | 0.03 |
| `GET /api/datasources` | 10 | 0 (0.0%) | 5 | 25 | 25 | 0.03 |
| `POST /api/conversations` | 10 | 0 (0.0%) | 9 | 19 | 19 | 0.03 |
| `POST /api/conversations/[id]/ask` | 1,910 | 910 (47.6%)* | 34 | 88 | 200 | 6.39 |
| **Aggregated** | **1,940** | **910 (46.9%)** | **33** | **88** | **200** | **6.49** |

\*All 910 failures were expected `429 Too Many Requests` from `slowapi` (`20/minute;300/day` keyed by `127.0.0.1` loopback IP shared by all 10 VUs). Zero `500` errors or DB/pool failures occurred.

## 3. What Slowed First
1. **Rate limiter (`429`):** Under single-IP concurrency, `slowapi`'s `20/minute` limit (keyed by remote IP) throttled requests after 20/min. In production behind a reverse proxy, keying by authenticated `user.id` avoids sharing one bucket across users behind a NAT.
2. **External LLM API latency (real-model runs):**
   - Full 40-question T18 real-Gemini run (`gemini-3.5-flash-lite`): **`p50 = 2,736 ms`, `p95 = 9,012 ms`** (under the 10 s p95 target).
   - During the T24 20-question re-check (`q01–q03` at `7,884–10,069 ms`), Gemini free-tier returned a transient `503 UNAVAILABLE` demand spike on `q04`, which is mitigated in production by `LLM_PROVIDER_CHAIN=gemini,gemini_fallback` (ADR-0006).

## 4. `EXPLAIN (ANALYZE, BUFFERS)` of 3 Slowest Eval Queries
Postgres itself is fast (`< 300 ms` on all 3 slowest queries); no additional indexes were needed beyond those in `docs/DB_SCHEMA.md`.

### `q17` (14,062 ms end-to-end → **92.2 ms** in Postgres)
```text
Limit  (actual time=92.145..92.146 rows=1)
  -> Aggregate (actual time=92.145..92.145 rows=1)
       -> Seq Scan on order_payments (actual time=1.455..88.204 rows=76795)
            Filter: (payment_type = 'credit_card'::text)
            Rows Removed by Filter: 27091
Execution Time: 92.212 ms
```
*(74% of `order_payments` rows are `credit_card`, so a sequential scan is optimal.)*

### `q09` (9,016 ms end-to-end → **110.8 ms** in Postgres)
```text
Limit  (actual time=110.785..110.788 rows=1)
  -> Aggregate (actual time=110.783..110.786 rows=1)
       -> Seq Scan on orders (actual time=0.254..110.541 rows=7826)
            Filter: ((order_delivered_customer_date > order_estimated_delivery_date) AND (order_status = 'delivered'::text))
            Rows Removed by Filter: 91615
Execution Time: 110.833 ms
```
*(97% of `orders` have `order_status = 'delivered'`, so a sequential scan is optimal.)*

### `q28` (9,012 ms end-to-end → **289.6 ms** in Postgres)
```text
Limit  (actual time=266.639..289.089 rows=23)
  -> Subquery Scan on seller_rev
       -> WindowAgg (actual time=266.637..289.084 rows=23)
            -> Incremental Sort (rows=3095)
                 -> GroupAggregate (rows=3095)
                      -> Sort (Sort Method: external merge Disk: 5792kB)
                           -> Hash Join (Hash Cond: (oi.seller_id = s.seller_id))
                                -> Seq Scan on order_items oi (rows=112650)
                                -> Hash -> Seq Scan on sellers s (rows=3095)
Execution Time: 289.627 ms
```
*(Full-table aggregation across 112,650 `order_items` + 3,095 `sellers` completes in 289.6 ms.)*
