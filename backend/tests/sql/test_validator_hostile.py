import pytest

from app.sql.validator import SQLRejected, ValidatedSQL, validate_sql

OLIST_TABLES = {
    "customers",
    "geolocation",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
    "products",
    "sellers",
    "category_translation",
    "marketing_leads",
    "closed_deals",
}


@pytest.mark.parametrize(
    ("sql", "expected_reason"),
    [
        ("", "EMPTY"),
        ("   ", "EMPTY"),
        ("SELECT FROM", "PARSE_ERROR"),
        ("SELECT 1; SELECT 2", "MULTIPLE_STATEMENTS"),
        ("SELECT 1; DROP TABLE orders", "MULTIPLE_STATEMENTS"),
        ("SELECT 1; -- \n DROP TABLE orders", "MULTIPLE_STATEMENTS"),
        ("DROP TABLE orders", "NOT_SELECT"),
        ("DELETE FROM orders", "NOT_SELECT"),
        ("INSERT INTO orders (order_id) VALUES ('x')", "NOT_SELECT"),
        ("UPDATE orders SET order_status = 'x'", "NOT_SELECT"),
        ("CREATE TABLE evil (id int)", "NOT_SELECT"),
        ("ALTER TABLE orders ADD COLUMN x int", "NOT_SELECT"),
        ("TRUNCATE TABLE orders", "NOT_SELECT"),
        ("GRANT ALL ON orders TO PUBLIC", "NOT_SELECT"),
        ("COPY orders TO '/tmp/out.csv'", "NOT_SELECT"),
        ("SET search_path = app", "NOT_SELECT"),
        ("BEGIN", "NOT_SELECT"),
        ("WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d", "DML_IN_TREE"),
        (
            "WITH i AS (INSERT INTO orders (order_id) VALUES ('1') RETURNING *) SELECT * FROM i",
            "DML_IN_TREE",
        ),
        (
            "WITH u AS (UPDATE orders SET order_status = 'x' RETURNING *) SELECT * FROM u",
            "DML_IN_TREE",
        ),
        ("SELECT * FROM app.users", "SCHEMA_NOT_ALLOWED"),
        ("SELECT * FROM pg_catalog.pg_tables", "SCHEMA_NOT_ALLOWED"),
        ("SELECT * FROM information_schema.tables", "SCHEMA_NOT_ALLOWED"),
        ('SELECT * FROM "app"."users"', "SCHEMA_NOT_ALLOWED"),
        ("SELECT * FROM u_other_tenant.sales", "SCHEMA_NOT_ALLOWED"),
        ("SELECT * FROM nonexistent_table", "TABLE_NOT_ALLOWED"),
        ("SELECT pg_sleep(10)", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_read_file('/etc/passwd')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_read_binary_file('/etc/passwd')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_ls_dir('.')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_stat_file('pg_hba.conf')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT lo_import('/etc/passwd')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT dblink_connect('host=evil')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT set_config('log_statement', 'none', false)", "FUNCTION_NOT_ALLOWED"),
        ("SELECT current_setting('data_directory')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_terminate_backend(1)", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_cancel_backend(1)", "FUNCTION_NOT_ALLOWED"),
        ("SELECT pg_reload_conf()", "FUNCTION_NOT_ALLOWED"),
        ("SELECT query_to_xml('SELECT 1', false, true, '')", "FUNCTION_NOT_ALLOWED"),
        ("SELECT * INTO evil_copy FROM orders", "SELECT_INTO"),
        ("SELECT * FROM orders FOR UPDATE", "LOCKING_CLAUSE"),
        ("SELECT * FROM orders FOR SHARE", "LOCKING_CLAUSE"),
    ],
)
def test_hostile_sql_rejected(sql: str, expected_reason: str) -> None:
    with pytest.raises(SQLRejected) as exc_info:
        validate_sql(sql, allowed_schema="olist", allowed_tables=OLIST_TABLES, max_rows=500)
    assert exc_info.value.reason == expected_reason


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) AS total_orders FROM orders",
        "SELECT order_status, COUNT(*) AS cnt FROM orders GROUP BY 1 ORDER BY cnt DESC",
        (
            "SELECT o.order_id, c.customer_state FROM orders o "
            "JOIN customers c ON o.customer_id = c.customer_id LIMIT 10"
        ),
        (
            "WITH rev AS (SELECT order_id, SUM(price) AS total "
            "FROM order_items GROUP BY 1) "
            "SELECT * FROM rev ORDER BY total DESC LIMIT 20"
        ),
        (
            "SELECT date_trunc('month', order_purchase_timestamp) AS month, "
            "COUNT(*) FROM orders GROUP BY 1 ORDER BY 1"
        ),
        (
            "SELECT product_id, price, RANK() OVER (ORDER BY price DESC) AS rnk "
            "FROM order_items LIMIT 100"
        ),
        "SELECT customer_state FROM customers UNION SELECT seller_state FROM sellers",
        (
            "SELECT order_id FROM orders WHERE customer_id IN "
            "(SELECT customer_id FROM customers WHERE customer_state = 'SP')"
        ),
        "SELECT COUNT(DISTINCT customer_unique_id) FROM customers",
        (
            "SELECT COALESCE(product_category_name_english, 'unknown') "
            "FROM products p LEFT JOIN category_translation ct "
            "ON p.product_category_name = ct.product_category_name"
        ),
        "SELECT AVG(review_score) FROM order_reviews WHERE review_score >= 1",
        (
            "SELECT payment_type, SUM(payment_value) FROM order_payments "
            "GROUP BY 1 HAVING SUM(payment_value) > 1000"
        ),
        "SELECT o.order_id FROM olist.orders o LIMIT 99999",
        "SELECT mql_id, origin FROM marketing_leads WHERE first_contact_date >= '2018-01-01'",
        "SELECT business_segment, COUNT(*) FROM closed_deals GROUP BY 1",
    ],
)
def test_legitimate_queries_pass_and_enforce_limit(sql: str) -> None:
    res = validate_sql(sql, allowed_schema="olist", allowed_tables=OLIST_TABLES, max_rows=500)
    assert isinstance(res, ValidatedSQL)
    assert "LIMIT " in res.sql
    # Never exceeds max_rows
    if "99999" in sql:
        assert "LIMIT 500" in res.sql
        assert "99999" not in res.sql


def test_re_rendered_ast_strips_trailing_comment_payload() -> None:
    res = validate_sql(
        "SELECT COUNT(*) FROM orders -- ; DROP TABLE orders;",
        allowed_schema="olist",
        allowed_tables=OLIST_TABLES,
        max_rows=500,
    )
    assert "DROP TABLE" not in res.sql
    assert "--" not in res.sql
    assert '"olist"."orders"' in res.sql or "olist.orders" in res.sql


def test_cross_tenant_upload_schema_rejected() -> None:
    with pytest.raises(SQLRejected) as exc_info:
        validate_sql(
            "SELECT * FROM u_tenant_b.sales",
            allowed_schema="u_tenant_a",
            allowed_tables={"sales"},
            max_rows=500,
        )
    assert exc_info.value.reason == "SCHEMA_NOT_ALLOWED"
