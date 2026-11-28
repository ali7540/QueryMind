import asyncio
import csv
import io
from dataclasses import dataclass
from pathlib import Path

import asyncpg

from app.core.config import get_settings


@dataclass(frozen=True)
class TableSpec:
    name: str
    csv_filename: str
    ddl: str
    columns: tuple[str, ...]
    int_columns: tuple[str, ...] = ()


TABLES: tuple[TableSpec, ...] = (
    TableSpec(
        name="customers",
        csv_filename="olist_customers_dataset.csv",
        ddl="""
            CREATE TABLE olist.customers (
                customer_id text PRIMARY KEY,
                customer_unique_id text NOT NULL,
                customer_zip_code_prefix text NOT NULL,
                customer_city text NOT NULL,
                customer_state text NOT NULL
            )
        """,
        columns=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
    ),
    TableSpec(
        name="geolocation",
        csv_filename="olist_geolocation_dataset.csv",
        ddl="""
            CREATE TABLE olist.geolocation (
                geolocation_zip_code_prefix text NOT NULL,
                geolocation_lat double precision NOT NULL,
                geolocation_lng double precision NOT NULL,
                geolocation_city text NOT NULL,
                geolocation_state text NOT NULL
            )
        """,
        columns=(
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ),
    ),
    TableSpec(
        name="orders",
        csv_filename="olist_orders_dataset.csv",
        ddl="""
            CREATE TABLE olist.orders (
                order_id text PRIMARY KEY,
                customer_id text NOT NULL,
                order_status text NOT NULL,
                order_purchase_timestamp timestamp,
                order_approved_at timestamp,
                order_delivered_carrier_date timestamp,
                order_delivered_customer_date timestamp,
                order_estimated_delivery_date timestamp
            )
        """,
        columns=(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
    ),
    TableSpec(
        name="order_items",
        csv_filename="olist_order_items_dataset.csv",
        ddl="""
            CREATE TABLE olist.order_items (
                order_id text NOT NULL,
                order_item_id integer NOT NULL,
                product_id text NOT NULL,
                seller_id text NOT NULL,
                shipping_limit_date timestamp,
                price numeric(12, 2) NOT NULL,
                freight_value numeric(12, 2) NOT NULL,
                PRIMARY KEY (order_id, order_item_id)
            )
        """,
        columns=(
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
        int_columns=("order_item_id",),
    ),
    TableSpec(
        name="order_payments",
        csv_filename="olist_order_payments_dataset.csv",
        ddl="""
            CREATE TABLE olist.order_payments (
                order_id text NOT NULL,
                payment_sequential integer NOT NULL,
                payment_type text NOT NULL,
                payment_installments integer NOT NULL,
                payment_value numeric(12, 2) NOT NULL,
                PRIMARY KEY (order_id, payment_sequential)
            )
        """,
        columns=(
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
        int_columns=("payment_sequential", "payment_installments"),
    ),
    TableSpec(
        name="order_reviews",
        csv_filename="olist_order_reviews_dataset.csv",
        ddl="""
            CREATE TABLE olist.order_reviews (
                review_id text NOT NULL,
                order_id text NOT NULL,
                review_score integer NOT NULL,
                review_comment_title text,
                review_comment_message text,
                review_creation_date timestamp,
                review_answer_timestamp timestamp,
                PRIMARY KEY (review_id, order_id)
            )
        """,
        columns=(
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ),
        int_columns=("review_score",),
    ),
    TableSpec(
        name="products",
        csv_filename="olist_products_dataset.csv",
        ddl="""
            CREATE TABLE olist.products (
                product_id text PRIMARY KEY,
                product_category_name text,
                product_name_length integer,
                product_description_length integer,
                product_photos_qty integer,
                product_weight_g integer,
                product_length_cm integer,
                product_height_cm integer,
                product_width_cm integer
            )
        """,
        columns=(
            "product_id",
            "product_category_name",
            "product_name_length",
            "product_description_length",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        int_columns=(
            "product_name_length",
            "product_description_length",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
    ),
    TableSpec(
        name="sellers",
        csv_filename="olist_sellers_dataset.csv",
        ddl="""
            CREATE TABLE olist.sellers (
                seller_id text PRIMARY KEY,
                seller_zip_code_prefix text NOT NULL,
                seller_city text NOT NULL,
                seller_state text NOT NULL
            )
        """,
        columns=(
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ),
    ),
    TableSpec(
        name="category_translation",
        csv_filename="product_category_name_translation.csv",
        ddl="""
            CREATE TABLE olist.category_translation (
                product_category_name text PRIMARY KEY,
                product_category_name_english text NOT NULL
            )
        """,
        columns=("product_category_name", "product_category_name_english"),
    ),
    TableSpec(
        name="marketing_leads",
        csv_filename="olist_marketing_qualified_leads_dataset.csv",
        ddl="""
            CREATE TABLE olist.marketing_leads (
                mql_id text PRIMARY KEY,
                first_contact_date timestamp,
                landing_page_id text,
                origin text
            )
        """,
        columns=("mql_id", "first_contact_date", "landing_page_id", "origin"),
    ),
    TableSpec(
        name="closed_deals",
        csv_filename="olist_closed_deals_dataset.csv",
        ddl="""
            CREATE TABLE olist.closed_deals (
                mql_id text PRIMARY KEY,
                seller_id text,
                sdr_id text,
                sr_id text,
                won_date timestamp,
                business_segment text,
                lead_type text,
                lead_behaviour_profile text,
                has_company boolean,
                has_gtin boolean,
                average_stock text,
                business_type text,
                declared_product_catalog_size integer,
                declared_monthly_revenue numeric(12, 2)
            )
        """,
        columns=(
            "mql_id",
            "seller_id",
            "sdr_id",
            "sr_id",
            "won_date",
            "business_segment",
            "lead_type",
            "lead_behaviour_profile",
            "has_company",
            "has_gtin",
            "average_stock",
            "business_type",
            "declared_product_catalog_size",
            "declared_monthly_revenue",
        ),
        int_columns=("declared_product_catalog_size",),
    ),
)

INDEXES: tuple[str, ...] = (
    "CREATE INDEX ix_olist_orders_customer_id ON olist.orders (customer_id)",
    "CREATE INDEX ix_olist_orders_purchase_ts ON olist.orders (order_purchase_timestamp)",
    "CREATE INDEX ix_olist_orders_status ON olist.orders (order_status)",
    "CREATE INDEX ix_olist_order_items_order_id ON olist.order_items (order_id)",
    "CREATE INDEX ix_olist_order_items_product_id ON olist.order_items (product_id)",
    "CREATE INDEX ix_olist_order_items_seller_id ON olist.order_items (seller_id)",
    "CREATE INDEX ix_olist_order_payments_order_id ON olist.order_payments (order_id)",
    "CREATE INDEX ix_olist_order_reviews_order_id ON olist.order_reviews (order_id)",
    "CREATE INDEX ix_olist_products_category ON olist.products (product_category_name)",
    "CREATE INDEX ix_olist_customers_unique_id ON olist.customers (customer_unique_id)",
    "CREATE INDEX ix_olist_customers_state ON olist.customers (customer_state)",
    "CREATE INDEX ix_olist_geolocation_zip ON olist.geolocation (geolocation_zip_code_prefix)",
    "CREATE INDEX ix_olist_closed_deals_seller_id ON olist.closed_deals (seller_id)",
)

RELATIONSHIPS: tuple[tuple[str, str, str, str], ...] = (
    ("orders", "customer_id", "customers", "customer_id"),
    ("order_items", "order_id", "orders", "order_id"),
    ("order_items", "product_id", "products", "product_id"),
    ("order_items", "seller_id", "sellers", "seller_id"),
    ("order_payments", "order_id", "orders", "order_id"),
    ("order_reviews", "order_id", "orders", "order_id"),
    ("products", "product_category_name", "category_translation", "product_category_name"),
    ("customers", "customer_zip_code_prefix", "geolocation", "geolocation_zip_code_prefix"),
    ("sellers", "seller_zip_code_prefix", "geolocation", "geolocation_zip_code_prefix"),
    ("closed_deals", "mql_id", "marketing_leads", "mql_id"),
    ("closed_deals", "seller_id", "sellers", "seller_id"),
)


def _find_csv(data_dir: Path, filename: str) -> Path:
    matches = list(data_dir.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Could not find {filename} under {data_dir}")
    return matches[0]


def _normalize_csv_for_int_columns(csv_path: Path, spec: TableSpec) -> io.BytesIO:
    """Normalize float-formatted integers (e.g. '10.0' -> '10') for Postgres COPY."""
    int_indices = {spec.columns.index(col) for col in spec.int_columns}
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        writer.writerow(header)
        for row in reader:
            for idx in int_indices:
                val = row[idx].strip()
                if val.endswith(".0"):
                    row[idx] = val[:-2]
            writer.writerow(row)
    return io.BytesIO(buf.getvalue().encode("utf-8"))


async def load_olist() -> None:
    settings = get_settings()
    dsn = settings.admin_database_url.replace("postgresql+asyncpg://", "postgresql://")
    data_dir = Path(__file__).resolve().parents[2] / "data" / "raw"

    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute("DROP SCHEMA IF EXISTS olist CASCADE")
        await conn.execute("CREATE SCHEMA olist")

        total_rows = 0
        for spec in TABLES:
            await conn.execute(spec.ddl)
            csv_path = _find_csv(data_dir, spec.csv_filename)
            if spec.int_columns:
                source = _normalize_csv_for_int_columns(csv_path, spec)
                await conn.copy_to_table(
                    spec.name,
                    schema_name="olist",
                    source=source,
                    format="csv",
                    header=True,
                    columns=spec.columns,
                )
            else:
                with csv_path.open("rb") as f:
                    await conn.copy_to_table(
                        spec.name,
                        schema_name="olist",
                        source=f,
                        format="csv",
                        header=True,
                        columns=spec.columns,
                    )
            count = await conn.fetchval(f"SELECT COUNT(*) FROM olist.{spec.name}")
            total_rows += int(count)
            print(f"{spec.name:24s} {count:>10,d}")

        for idx_sql in INDEXES:
            await conn.execute(idx_sql)

        print(f"{'TOTAL':24s} {total_rows:>10,d}")

        ds_id = await conn.fetchval(
            """
            INSERT INTO app.datasources (owner_id, name, kind, schema_name, status)
            VALUES (NULL, 'Olist E-Commerce', 'builtin', 'olist', 'ready')
            ON CONFLICT (schema_name) DO UPDATE
                SET name = EXCLUDED.name,
                    kind = EXCLUDED.kind,
                    status = 'ready',
                    error = NULL
            RETURNING id
            """
        )

        await conn.execute(
            "DELETE FROM app.table_relationships WHERE datasource_id = $1",
            ds_id,
        )
        await conn.executemany(
            """
            INSERT INTO app.table_relationships
                (datasource_id, from_table, from_column, to_table, to_column)
            VALUES ($1, $2, $3, $4, $5)
            """,
            [(ds_id, f_t, f_c, t_t, t_c) for f_t, f_c, t_t, t_c in RELATIONSHIPS],
        )

        # Preserve analyst_ro grants if role already exists
        has_ro = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst_ro')"
        )
        if has_ro:
            await conn.execute("GRANT USAGE ON SCHEMA olist TO analyst_ro")
            await conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA olist TO analyst_ro")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(load_olist())
