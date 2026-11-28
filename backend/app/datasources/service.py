import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import CatalogEntry, Datasource


async def list_datasources_for_user(db: AsyncSession, user_id: uuid.UUID) -> list[Datasource]:
    """List built-in datasources plus those owned by the user."""
    rows = (
        (
            await db.execute(
                select(Datasource)
                .where(or_(Datasource.owner_id.is_(None), Datasource.owner_id == user_id))
                .order_by(Datasource.kind.asc(), Datasource.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def get_datasource_for_user(
    db: AsyncSession, datasource_id: uuid.UUID, user_id: uuid.UUID
) -> Datasource:
    """Fetch a datasource if built-in or owned by user; else raise 404."""
    ds = (
        await db.execute(
            select(Datasource).where(
                Datasource.id == datasource_id,
                or_(Datasource.owner_id.is_(None), Datasource.owner_id == user_id),
            )
        )
    ).scalar_one_or_none()
    if ds is None:
        raise AppError("Datasource not found.", code="NOT_FOUND", status_code=404)
    return ds


async def get_allowed_tables(db: AsyncSession, datasource_id: uuid.UUID) -> set[str] | None:
    """Return known table names from catalog_entries, or None if not yet cataloged."""
    names = (
        (
            await db.execute(
                select(CatalogEntry.table_name).where(
                    CatalogEntry.datasource_id == datasource_id, CatalogEntry.column_name.is_(None)
                )
            )
        )
        .scalars()
        .all()
    )
    return set(names) if names else None


async def get_datasource_tables_detail(
    db: AsyncSession, datasource_id: uuid.UUID
) -> list[dict[str, object]]:
    """Return table + column metadata from catalog_entries for GET /datasources/{id}."""
    entries = (
        (
            await db.execute(
                select(CatalogEntry)
                .where(CatalogEntry.datasource_id == datasource_id)
                .order_by(CatalogEntry.table_name, CatalogEntry.id)
            )
        )
        .scalars()
        .all()
    )

    tables: dict[str, dict[str, object]] = {}
    for entry in entries:
        if entry.column_name is None:
            tables[entry.table_name] = {
                "name": entry.table_name,
                "description": entry.description,
                "row_count": entry.row_count or 0,
                "columns": [],
            }
        else:
            tbl = tables.setdefault(
                entry.table_name,
                {"name": entry.table_name, "description": None, "row_count": 0, "columns": []},
            )
            cols = tbl["columns"]
            if isinstance(cols, list):
                cols.append(
                    {
                        "name": entry.column_name,
                        "type": entry.data_type or "text",
                        "description": entry.description,
                    }
                )
    return list(tables.values())
