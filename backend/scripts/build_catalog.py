import asyncio

from sqlalchemy import select

from app.core.errors import AppError
from app.db.engines import AppSessionLocal, app_engine
from app.db.models import Datasource
from app.llm.router import LLMRouter
from app.schema_catalog.builder import (
    build_catalog,
    default_olist_descriptions_path,
    load_descriptions_yaml,
)


async def run_build_catalog() -> None:
    router = LLMRouter.from_settings()
    if router.embed_provider is None:
        raise AppError("No embedding provider configured.", code="LLM_UNAVAILABLE", status_code=503)

    descriptions = load_descriptions_yaml(default_olist_descriptions_path())

    async with AppSessionLocal() as db:
        ds = (
            await db.execute(select(Datasource).where(Datasource.schema_name == "olist"))
        ).scalar_one_or_none()
        if ds is None:
            raise RuntimeError(
                "Olist datasource not found in app.datasources. Run make load-olist."
            )

        res = await build_catalog(
            db,
            datasource_id=ds.id,
            schema_name="olist",
            embed_provider=router.embed_provider,
            descriptions=descriptions,
        )
        print(f"Catalog built for olist: {res.table_count} tables, {res.column_count} columns")

    await app_engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_build_catalog())
