import uuid

from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.datasources.csv_loader import (
    load_csv_into_postgres_and_catalog,
    parse_and_validate_csv,
    sanitize_headers,
)
from app.db.models import CatalogEntry, Datasource
from app.llm.base import ProviderError
from app.llm.mock import MockProvider
from app.llm.router import LLMRouter
from app.pipeline.ask import AskPipeline, SQLGeneration
from app.sql.validator import SQLRejected, validate_sql


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": email.split("@")[0]},
    )
    assert res.status_code == 201
    return str(res.json()["access_token"])


def test_weird_headers_sanitized_deterministically() -> None:
    headers = sanitize_headers(["Order Date", "123abc", "Amount", "Amount", "", "   "])
    assert headers == ["order_date", "c_123abc", "amount", "amount_2", "col_5", "col_6"]


def test_type_inference_on_fixture() -> None:
    csv_bytes = (
        b"Order Date,Units,Price,Active,Notes\n"
        b"2024-01-01,10,19.99,true,ok\n"
        b"2024-01-02,20,25.50,false,done\n"
    )
    table_name, cols, types, records = parse_and_validate_csv(
        csv_bytes, filename="Sales 2024.csv", max_mb=10, max_rows=1000
    )
    assert table_name == "sales_2024"
    assert cols == ["order_date", "units", "price", "active", "notes"]
    assert types == ["date", "bigint", "double precision", "boolean", "text"]
    assert len(records) == 2


async def test_csv_upload_limits_and_errors(client: AsyncClient) -> None:
    token = await _register(client, "csvlim@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Bad extension -> 400
    bad_ext = await client.post(
        "/api/datasources/upload",
        files={"file": ("notes.txt", b"a,b\n1,2\n", "text/plain")},
        headers=headers,
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["error"]["code"] == "VALIDATION_ERROR"

    # Oversize -> 413
    big = b"a,b\n" + (b"1,2\n" * (3 * 1024 * 1024))
    too_big = await client.post(
        "/api/datasources/upload",
        files={"file": ("big.csv", big, "text/csv")},
        headers=headers,
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "FILE_TOO_LARGE"

    # 5 uploads succeed, 6th -> 409
    small_csv = b"item,qty\napple,5\nbanana,3\n"
    for i in range(5):
        r = await client.post(
            "/api/datasources/upload",
            files={"file": (f"up_{i}.csv", small_csv, "text/csv")},
            headers=headers,
        )
        assert r.status_code == 202

    sixth = await client.post(
        "/api/datasources/upload",
        files={"file": ("up_5.csv", small_csv, "text/csv")},
        headers=headers,
    )
    assert sixth.status_code == 409
    assert sixth.json()["error"]["code"] == "CONFLICT"


async def test_csv_isolation_delete_and_ask_pipeline(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    token_a = await _register(client, "csva@example.com")
    token_b = await _register(client, "csvb@example.com")

    csv_bytes = b"product,sales\nWidget,100\nGadget,250\n"
    up_res = await client.post(
        "/api/datasources/upload",
        files={"file": ("my_sales.csv", csv_bytes, "text/csv")},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert up_res.status_code == 202
    ds_id = uuid.UUID(up_res.json()["id"])

    ds = (await db_session.execute(select(Datasource).where(Datasource.id == ds_id))).scalar_one()
    table_name, col_names, col_types, records = parse_and_validate_csv(
        csv_bytes, filename="my_sales.csv", max_mb=10, max_rows=1000
    )
    mock = MockProvider(
        default_response=SQLGeneration(
            sql="SELECT product, sales FROM my_sales ORDER BY sales DESC",
            explanation="Lists products by sales.",
        ),
        embed_dim=768,
    )
    router = LLMRouter([mock], embed_provider=mock)
    await load_csv_into_postgres_and_catalog(
        datasource_id=ds.id,
        schema_name=ds.schema_name,
        table_name=table_name,
        col_names=col_names,
        col_types=col_types,
        records=records,
        db_override=db_session,
        router_override=router,
    )

    try:
        # User B cannot get or delete User A's upload
        get_b = await client.get(
            f"/api/datasources/{ds_id}", headers={"Authorization": f"Bearer {token_b}"}
        )
        assert get_b.status_code == 404
        del_b = await client.delete(
            f"/api/datasources/{ds_id}", headers={"Authorization": f"Bearer {token_b}"}
        )
        assert del_b.status_code == 404

        # Cross-tenant validator check
        try:
            validate_sql(
                f"SELECT * FROM {ds.schema_name}.my_sales",
                allowed_schema="u_other",
                allowed_tables={"my_sales"},
            )
            raise AssertionError("Expected SQLRejected")
        except SQLRejected as rej:
            assert rej.reason == "SCHEMA_NOT_ALLOWED"

        # Ask pipeline works on uploaded CSV
        ask_res = await AskPipeline(router).run(
            db_session,
            question="Show products by sales",
            datasource_id=ds.id,
            datasource_kind="csv",
            schema_name=ds.schema_name,
            user_id=ds.owner_id,
            allowed_tables={"my_sales"},
        )
        assert ask_res.status == "ok"
        assert ask_res.rows == [["Gadget", 250], ["Widget", 100]]
    finally:
        # Delete drops schema and catalog rows
        del_a = await client.delete(
            f"/api/datasources/{ds_id}", headers={"Authorization": f"Bearer {token_a}"}
        )
        assert del_a.status_code == 204
        schema_exists = await db_session.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = :s)"
            ),
            {"s": ds.schema_name},
        )
        assert schema_exists is False
        cat_rows = (
            (
                await db_session.execute(
                    select(CatalogEntry).where(CatalogEntry.datasource_id == ds_id)
                )
            )
            .scalars()
            .all()
        )
        assert cat_rows == []


async def test_k6_fallback_provider_records_meta(db_session: AsyncSession) -> None:
    ds = Datasource(
        owner_id=None, name="Olist", kind="builtin", schema_name="olist", status="ready"
    )
    db_session.add(ds)
    await db_session.flush()
    db_session.add(
        CatalogEntry(
            datasource_id=ds.id,
            table_name="orders",
            column_name=None,
            doc_text="Table orders: one row per order.",
            embedding=[0.01] * 768,
        )
    )
    await db_session.commit()

    failing_primary = MockProvider(
        name="gemini",
        model="gemini-bad-key",
        default_response=ProviderError("API key not valid", retryable=False, status_code=401),
    )
    fallback = MockProvider(
        name="gemini_fallback",
        model="gemini-lite-fb",
        default_response=SQLGeneration(
            sql="SELECT COUNT(*) AS cnt FROM orders",
            explanation="Counts orders via fallback.",
        ),
    )
    router = LLMRouter(
        [failing_primary, fallback], embed_provider=fallback, backoff_range=(0.0, 0.0)
    )
    res = await AskPipeline(router).run(
        db_session,
        question="How many orders?",
        datasource_id=ds.id,
        datasource_kind="builtin",
        schema_name="olist",
        user_id=None,
    )
    assert res.status == "ok"
    assert res.provider == "gemini_fallback"
    assert res.model == "gemini-lite-fb"
