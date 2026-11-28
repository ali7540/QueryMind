# ADR-0003: How the schema is presented and relevant tables are chosen

**Status:** Accepted · 2026-11-28 · Answers PRD ADR question 1

## Context
The PRD requires prompts to include only relevant tables. Olist has 11 tables (small enough
to fit in a prompt), but uploads and the "design for" target imply larger schemas, and
irrelevant tables measurably confuse models (wrong joins, e.g. joining geolocation by zip
and multiplying rows).

## Options
1. Send the full schema every time
2. Keyword matching of question words to table/column names
3. Vector similarity over table documents
4. Hybrid: vector + full-text, fused with RRF, then FK-path expansion

## Decision
Option 4. Each table is represented as one document (business description, columns with
types/descriptions, sample values of low-cardinality columns). We take the top 5 by RRF over
pgvector cosine and Postgres full-text rank, always add the previous turn's tables, then add
tables on the shortest FK path between selected tables (≤ 2 hops, cap 7).

Schema format in the prompt: compact text per table, e.g.
```
orders — one row per order placed. (99,441 rows)
  order_id text PK
  customer_id text → customers.customer_id
  order_status text  values: delivered, shipped, canceled, unavailable, invoiced, processing, created, approved
  order_purchase_timestamp timestamp — when the customer placed the order
Joins: order_items.order_id = orders.order_id
```
Business definitions (revenue, delivered, late) are in the system prompt, not the schema.

## Why
- Full-text catches exact names ("payment type", "seller"); vectors catch synonyms
  ("revenue" → order_items.price, "ratings" → order_reviews).
- FK expansion fixes the classic failure where retrieval finds `products` and `orders` but
  misses `order_items`, which joins them.
- Sample values let the model write `order_status = 'delivered'` instead of guessing `'Delivered'`.

## Consequences
- Retrieval can miss; measured separately as retrieval recall in the eval, so we know
  whether to fix retrieval or prompting.
- Needs an embedding call per question (fallback: full-text only).
- Must evaluate: top-k = 3 vs 5 vs all-tables on the 40 questions; record results here.

## Evaluation results
| setting | accuracy | retrieval recall | notes |
|---|---|---|---|
| all tables | _TBD_ | 100% | |
| top-3 + FK | _TBD_ | _TBD_ | |
| top-5 + FK | _TBD_ | _TBD_ | |
