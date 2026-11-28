import uuid
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Datasource, TableRelationship
from app.llm.base import ProviderError
from app.llm.mock import MockProvider
from app.schema_catalog.builder import TableDescription, build_catalog
from app.schema_catalog.retriever import retrieve_schema


class FailingEmbedProvider(MockProvider):
    async def embed(
        self, texts: list[str], task: Literal["document", "query"]
    ) -> list[list[float]]:
        raise ProviderError("Embedding API down", retryable=True)


async def _seed_olist_subset(db: AsyncSession) -> Datasource:
    ds = Datasource(
        owner_id=None,
        name="Olist Subset",
        kind="builtin",
        schema_name="olist_subset",
        status="ready",
    )
    db.add(ds)
    await db.flush()

    from sqlalchemy import text

    await db.execute(text("CREATE SCHEMA IF NOT EXISTS olist_subset"))
    await db.execute(
        text(
            "CREATE TABLE olist_subset.customers "
            "(customer_id text PRIMARY KEY, customer_state text)"
        )
    )
    await db.execute(
        text(
            "CREATE TABLE olist_subset.orders "
            "(order_id text PRIMARY KEY, customer_id text, order_status text, "
            "order_purchase_timestamp timestamp)"
        )
    )
    await db.execute(
        text(
            "CREATE TABLE olist_subset.order_items "
            "(order_id text, order_item_id int, product_id text, price numeric)"
        )
    )
    await db.execute(
        text(
            "CREATE TABLE olist_subset.products "
            "(product_id text PRIMARY KEY, product_category_name text)"
        )
    )
    await db.execute(
        text(
            "CREATE TABLE olist_subset.category_translation "
            "(product_category_name text PRIMARY KEY, product_category_name_english text)"
        )
    )
    await db.execute(
        text("INSERT INTO olist_subset.orders VALUES ('o1', 'c1', 'delivered', now())")
    )
    await db.commit()

    descriptions = {
        "customers": TableDescription("Customer accounts.", {"customer_state": "State"}),
        "orders": TableDescription(
            "one row per order placed.",
            {
                "order_id": "Order PK",
                "order_purchase_timestamp": "when the customer placed the order",
            },
        ),
        "order_items": TableDescription(
            "Line items per order; revenue = SUM(price).",
            {"price": "Item price in BRL"},
        ),
        "products": TableDescription(
            "Product catalog with product category names.",
            {"product_category_name": "Portuguese category"},
        ),
        "category_translation": TableDescription(
            "Maps Portuguese product category name to English.",
            {"product_category_name_english": "English category"},
        ),
    }

    rels = [
        ("orders", "customer_id", "customers", "customer_id"),
        ("order_items", "order_id", "orders", "order_id"),
        ("order_items", "product_id", "products", "product_id"),
        ("products", "product_category_name", "category_translation", "product_category_name"),
    ]
    for ft, fc, tt, tc in rels:
        db.add(
            TableRelationship(
                datasource_id=ds.id, from_table=ft, from_column=fc, to_table=tt, to_column=tc
            )
        )
    await db.commit()

    await build_catalog(
        db,
        datasource_id=ds.id,
        schema_name="olist_subset",
        embed_provider=MockProvider(embed_dim=768),
        descriptions=descriptions,
    )
    return ds


async def test_retrieve_revenue_by_product_category(db_session: AsyncSession) -> None:
    ds = await _seed_olist_subset(db_session)
    res = await retrieve_schema(
        db_session,
        datasource_id=ds.id,
        datasource_kind="builtin",
        question="revenue by product category",
        embed_provider=MockProvider(embed_dim=768),
        top_k=5,
    )
    assert res.retrieval_mode == "hybrid"
    assert "order_items" in res.tables
    assert "products" in res.tables
    assert "category_translation" in res.tables


async def test_fk_expansion_adds_order_items_for_products_and_orders(
    db_session: AsyncSession,
) -> None:
    ds = await _seed_olist_subset(db_session)
    res = await retrieve_schema(
        db_session,
        datasource_id=ds.id,
        datasource_kind="builtin",
        question="unrelated xyz",
        previous_tables=["products", "orders"],
        embed_provider=MockProvider(embed_dim=768),
        top_k=1,
        max_tables=7,
    )
    assert "order_items" in res.tables


async def test_embedding_failure_falls_back_to_fts_only(db_session: AsyncSession) -> None:
    ds = await _seed_olist_subset(db_session)
    res = await retrieve_schema(
        db_session,
        datasource_id=ds.id,
        datasource_kind="builtin",
        question="revenue by product category",
        embed_provider=FailingEmbedProvider(embed_dim=768),
    )
    assert res.retrieval_mode == "fts_only"
    assert len(res.tables) > 0


async def test_rendered_orders_schema_matches_adr_0003_format(
    db_session: AsyncSession,
) -> None:
    ds = await _seed_olist_subset(db_session)
    res = await retrieve_schema(
        db_session,
        datasource_id=ds.id,
        datasource_kind="builtin",
        question="how many orders placed",
        previous_tables=["orders"],
        embed_provider=MockProvider(embed_dim=768),
    )
    assert "orders — one row per order placed. (1 rows)" in res.schema_text
    assert "  customer_id text → customers.customer_id" in res.schema_text
    assert "  order_status text  values: delivered" in res.schema_text
    assert "  order_purchase_timestamp timestamp" in res.schema_text
    assert "Joins:" in res.schema_text
    assert isinstance(uuid.UUID(str(ds.id)), uuid.UUID)
    _ = (await db_session.execute(select(Datasource))).scalars().all()
