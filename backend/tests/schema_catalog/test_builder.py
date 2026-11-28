from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CatalogEntry, Datasource
from app.llm.mock import MockProvider
from app.schema_catalog.builder import TableDescription, build_catalog


async def test_build_catalog_fixture_and_idempotent_rerun(db_session: AsyncSession) -> None:
    await db_session.execute(text("CREATE SCHEMA IF NOT EXISTS fixture_ds"))
    await db_session.execute(
        text(
            """
            CREATE TABLE fixture_ds.customers (
                customer_id text PRIMARY KEY,
                customer_state text NOT NULL
            )
            """
        )
    )
    await db_session.execute(
        text(
            """
            CREATE TABLE fixture_ds.orders (
                order_id text PRIMARY KEY,
                customer_id text NOT NULL,
                order_status text NOT NULL
            )
            """
        )
    )
    await db_session.execute(
        text(
            """
            INSERT INTO fixture_ds.customers VALUES
                ('c1', 'SP'),
                ('c2', 'RJ')
            """
        )
    )
    await db_session.execute(
        text(
            """
            INSERT INTO fixture_ds.orders VALUES
                ('o1', 'c1', 'delivered'),
                ('o2', 'c2', 'shipped'),
                ('o3', 'c1', 'delivered')
            """
        )
    )

    ds = Datasource(
        owner_id=None,
        name="Fixture",
        kind="builtin",
        schema_name="fixture_ds",
        status="ready",
    )
    db_session.add(ds)
    await db_session.commit()

    descriptions = {
        "customers": TableDescription(
            description="Customer accounts.",
            columns={"customer_id": "Primary key", "customer_state": "State code"},
        ),
        "orders": TableDescription(
            description="Orders placed.",
            columns={"order_id": "Order PK", "order_status": "Current status"},
        ),
    }

    mock = MockProvider(embed_dim=768)
    res1 = await build_catalog(
        db_session,
        datasource_id=ds.id,
        schema_name="fixture_ds",
        embed_provider=mock,
        descriptions=descriptions,
    )
    assert res1.table_count == 2
    assert res1.column_count == 5

    table_entries = (
        (
            await db_session.execute(
                select(CatalogEntry)
                .where(CatalogEntry.datasource_id == ds.id, CatalogEntry.column_name.is_(None))
                .order_by(CatalogEntry.table_name)
            )
        )
        .scalars()
        .all()
    )
    assert [e.table_name for e in table_entries] == ["customers", "orders"]

    customers_doc = table_entries[0].doc_text
    assert customers_doc == (
        "Table customers: Customer accounts. (2 rows). "
        "Columns: customer_id (text, values: c1, c2) — Primary key; "
        "customer_state (text, values: RJ, SP) — State code"
    )

    orders_doc = table_entries[1].doc_text
    assert orders_doc == (
        "Table orders: Orders placed. (3 rows). "
        "Columns: order_id (text, values: o1, o2, o3) — Order PK; "
        "customer_id (text, values: c1, c2); "
        "order_status (text, values: delivered, shipped) — Current status"
    )
    assert table_entries[1].embedding is not None
    assert len(table_entries[1].embedding) == 768

    # Re-running replaces rather than duplicates entries
    res2 = await build_catalog(
        db_session,
        datasource_id=ds.id,
        schema_name="fixture_ds",
        embed_provider=mock,
        descriptions=descriptions,
    )
    assert res2.table_count == 2
    all_entries = (
        (await db_session.execute(select(CatalogEntry).where(CatalogEntry.datasource_id == ds.id)))
        .scalars()
        .all()
    )
    assert len(all_entries) == 2 + 5
