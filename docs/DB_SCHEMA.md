# Database schema

One PostgreSQL 16 database with the `vector` extension. Three kinds of schema:

| Schema | Contents | Written by | Read by |
|--------|----------|-----------|---------|
| `app` | users, conversations, catalog, eval… | `app_rw` (Alembic + app) | `app_rw` |
| `olist` | built-in e-commerce data | loader script (owner role) | `analyst_ro` |
| `u_<shortid>` | one per CSV upload | `app_rw` (CSV loader) | `analyst_ro` |

## Roles (`backend/scripts/create_roles.sql`, run once per environment)
```sql
CREATE ROLE app_rw LOGIN PASSWORD :'app_pw';
CREATE ROLE analyst_ro LOGIN PASSWORD :'ro_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER ROLE analyst_ro SET default_transaction_read_only = on;
ALTER ROLE analyst_ro SET statement_timeout = '5s';
ALTER ROLE analyst_ro CONNECTION LIMIT 10;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA app FROM analyst_ro;   -- explicit: no app access
GRANT USAGE ON SCHEMA olist TO analyst_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA olist TO analyst_ro;
-- CSV loader, per upload: GRANT USAGE ON SCHEMA u_x TO analyst_ro; GRANT SELECT ON ALL TABLES IN SCHEMA u_x TO analyst_ro;
```
On Neon, create roles via the console/API if `CREATE ROLE` is restricted, then run the GRANTs.
Cross-tenant isolation between `u_*` schemas is enforced by the validator allowlist
(ADR-0007), since `analyst_ro` can technically read all of them.

---

## Schema `app` (Alembic-managed)

### users
| column | type | notes |
|---|---|---|
| id | uuid PK | `gen_random_uuid()` |
| email | citext UNIQUE NOT NULL | |
| name | text NOT NULL | |
| password_hash | text NULL | null for Google-only users |
| google_sub | text UNIQUE NULL | |
| role | text NOT NULL default 'user' | CHECK in ('user','admin') |
| created_at | timestamptz default now() | |

### refresh_tokens
| id uuid PK | user_id uuid FK→users ON DELETE CASCADE | token_hash text UNIQUE | family_id uuid | expires_at timestamptz | revoked_at timestamptz NULL | created_at |
Index: `(user_id)`, `(family_id)`.

### datasources
| column | type | notes |
|---|---|---|
| id | uuid PK | |
| owner_id | uuid FK→users NULL | NULL = built-in (Olist) |
| name | text NOT NULL | |
| kind | text NOT NULL | 'builtin' \| 'csv' |
| schema_name | text UNIQUE NOT NULL | 'olist' or 'u_<shortid>' |
| status | text NOT NULL | 'processing' \| 'ready' \| 'failed' |
| error | text NULL | |
| created_at | timestamptz | |
Index: `(owner_id)`.

### catalog_entries (schema retrieval index)
| column | type | notes |
|---|---|---|
| id | bigserial PK | |
| datasource_id | uuid FK→datasources ON DELETE CASCADE | |
| table_name | text NOT NULL | |
| column_name | text NULL | NULL = table-level entry |
| data_type | text NULL | |
| description | text NULL | business description |
| sample_values | jsonb NULL | up to 10 distinct values for low-cardinality text columns |
| row_count | bigint NULL | table-level only |
| doc_text | text NOT NULL | text that was embedded (table + description + columns) |
| embedding | vector(`EMBED_DIM`) | default 768 |
| search_tsv | tsvector GENERATED from doc_text | |
Indexes: `(datasource_id, table_name)`, GIN `(search_tsv)`, HNSW `(embedding vector_cosine_ops)`.

### table_relationships
| datasource_id uuid FK | from_table text | from_column text | to_table text | to_column text |
Used for FK expansion during retrieval (Olist relationships are declared in a seed, since
some Olist data violates strict FKs).

### conversations
| id uuid PK | user_id uuid FK→users CASCADE | datasource_id uuid FK→datasources CASCADE | title text | created_at | updated_at |
Index: `(user_id, updated_at DESC)`.

### messages
| column | type | notes |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK CASCADE | |
| role | text | 'user' \| 'assistant' |
| content | text | user question (user role) |
| status | text NULL | 'ok' \| 'error' |
| sql | text NULL | validated SQL that ran |
| explanation | text NULL | |
| assumptions | jsonb NULL | |
| chart_spec | jsonb NULL | |
| result_preview | jsonb NULL | first 50 rows + columns (full results are not stored) |
| row_count | int NULL | |
| error_code | text NULL | |
| error_message | text NULL | |
| provider | text NULL | |
| model | text NULL | |
| attempts | smallint NULL | |
| latency_ms | int NULL | |
| tables_used | text[] NULL | |
| prompt_version | text NULL | |
| created_at | timestamptz | |
Index: `(conversation_id, created_at)`.
Reopening a conversation shows `result_preview`; a "Re-run" button re-executes `sql` for full results.

### saved_queries
| id uuid PK | user_id FK CASCADE | datasource_id FK CASCADE | title text | question text | sql text | created_at |

### query_audit
| id bigserial PK | user_id uuid NULL | datasource_id uuid | source text ('llm'\|'user'\|'eval') | sql_original text | sql_executed text NULL | allowed bool | reason_code text NULL | duration_ms int NULL | row_count int NULL | db_error text NULL | created_at |
Index: `(user_id, created_at DESC)`, `(allowed)`.

### eval_runs
| id uuid PK | status text | started_at | finished_at NULL | model text | prompt_version text | git_sha text | total int | correct int | accuracy numeric(5,4) | hostile_total int | hostile_passed int | db_checksum_unchanged bool NULL | latency_p50_ms int | latency_p95_ms int | failures_by_category jsonb |

### eval_results
| id bigserial PK | run_id FK CASCADE | kind text ('accuracy'\|'hostile') | item_id text | question text | difficulty text NULL | expected text NULL | correct bool | outcome text NULL | failure_category text NULL | reason_code text NULL | generated_sql text NULL | gold_sql text NULL | error text NULL | attempts smallint | latency_ms int |

---

## Schema `olist` (loaded by `scripts/load_olist.py`)
Source: Kaggle "Brazilian E-Commerce Public Dataset by Olist" (9 CSVs) + "Marketing Funnel
by Olist" (2 CSVs). Download manually into `data/raw/` (Kaggle login required).
Column names are cleaned (Olist's misspelled `lenght` → `length`); table names shortened.

| table | source file | approx rows | key |
|---|---|---|---|
| customers | olist_customers_dataset.csv | 99k | customer_id |
| geolocation | olist_geolocation_dataset.csv | 1.0M | none (duplicates exist) |
| orders | olist_orders_dataset.csv | 99k | order_id |
| order_items | olist_order_items_dataset.csv | 113k | (order_id, order_item_id) |
| order_payments | olist_order_payments_dataset.csv | 104k | (order_id, payment_sequential) |
| order_reviews | olist_order_reviews_dataset.csv | 99k | (review_id, order_id) — review_id not unique |
| products | olist_products_dataset.csv | 33k | product_id |
| sellers | olist_sellers_dataset.csv | 3k | seller_id |
| category_translation | product_category_name_translation.csv | 71 | product_category_name |
| marketing_leads | olist_marketing_qualified_leads_dataset.csv | 8k | mql_id |
| closed_deals | olist_closed_deals_dataset.csv | 842 | mql_id |
Total ≈ 1.55M rows across 11 tables. The loader prints actual counts — record them in
README and here.

### Columns
- **customers**: customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state
- **geolocation**: geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state
- **orders**: order_id, customer_id, order_status, order_purchase_timestamp, order_approved_at, order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date
- **order_items**: order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value
- **order_payments**: order_id, payment_sequential, payment_type, payment_installments, payment_value
- **order_reviews**: review_id, order_id, review_score, review_comment_title, review_comment_message, review_creation_date, review_answer_timestamp
- **products**: product_id, product_category_name, product_name_length, product_description_length, product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm
- **sellers**: seller_id, seller_zip_code_prefix, seller_city, seller_state
- **category_translation**: product_category_name, product_category_name_english
- **marketing_leads**: mql_id, first_contact_date, landing_page_id, origin
- **closed_deals**: mql_id, seller_id, sdr_id, sr_id, won_date, business_segment, lead_type, lead_behaviour_profile, has_company, has_gtin, average_stock, business_type, declared_product_catalog_size, declared_monthly_revenue

Types: ids text; timestamps `timestamp`; money `numeric(12,2)`; counts/sizes integer;
lat/lng double precision; flags boolean.

### Relationships (seeded into app.table_relationships)
orders.customer_id → customers.customer_id · order_items.order_id → orders.order_id ·
order_items.product_id → products.product_id · order_items.seller_id → sellers.seller_id ·
order_payments.order_id → orders.order_id · order_reviews.order_id → orders.order_id ·
products.product_category_name → category_translation.product_category_name ·
customers.customer_zip_code_prefix → geolocation.geolocation_zip_code_prefix ·
sellers.seller_zip_code_prefix → geolocation.geolocation_zip_code_prefix ·
closed_deals.mql_id → marketing_leads.mql_id · closed_deals.seller_id → sellers.seller_id

### Indexes (and the queries they serve)
| index | serves |
|---|---|
| orders(customer_id) | per-customer joins, repeat-purchase questions |
| orders(order_purchase_timestamp) | time-series / date-range filters |
| orders(order_status) | status filters |
| order_items(order_id), (product_id), (seller_id) | revenue by product/seller/category |
| order_payments(order_id) | payment joins |
| order_reviews(order_id) | review joins |
| products(product_category_name) | category grouping |
| customers(customer_unique_id), (customer_state) | unique-customer and state questions |
| geolocation(geolocation_zip_code_prefix) | zip joins |
| closed_deals(seller_id) | marketing → seller revenue |
