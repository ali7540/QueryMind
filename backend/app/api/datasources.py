import uuid
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import DatasourceOut, TableDetailOut
from app.auth.deps import current_user
from app.core.config import get_settings
from app.datasources.csv_loader import (
    create_csv_datasource,
    delete_csv_datasource,
    load_csv_into_postgres_and_catalog,
)
from app.datasources.service import (
    get_allowed_tables,
    get_datasource_for_user,
    get_datasource_tables_detail,
    list_datasources_for_user,
)
from app.db.models import User
from app.db.session import get_db
from app.sql.executor import execute_sql
from app.sql.validator import validate_sql

router = APIRouter(prefix="/datasources", tags=["datasources"])


@router.get("", response_model=list[DatasourceOut])
async def list_datasources(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DatasourceOut]:
    rows = await list_datasources_for_user(db, user.id)
    return [
        DatasourceOut(
            id=ds.id,
            name=ds.name,
            kind=ds.kind,  # type: ignore[arg-type]
            status=ds.status,  # type: ignore[arg-type]
            error=ds.error,
            created_at=ds.created_at,
        )
        for ds in rows
    ]


@router.get("/{datasource_id}", response_model=DatasourceOut)
async def get_datasource(
    datasource_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DatasourceOut:
    ds = await get_datasource_for_user(db, datasource_id, user.id)
    raw_tables = await get_datasource_tables_detail(db, ds.id)
    tables = [TableDetailOut.model_validate(t) for t in raw_tables]
    return DatasourceOut(
        id=ds.id,
        name=ds.name,
        kind=ds.kind,  # type: ignore[arg-type]
        status=ds.status,  # type: ignore[arg-type]
        error=ds.error,
        created_at=ds.created_at,
        tables=tables,
    )


@router.post("/upload", response_model=DatasourceOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_csv(
    background_tasks: BackgroundTasks,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    name: Annotated[str | None, Form()] = None,
) -> DatasourceOut:
    raw_bytes = await file.read()
    ds, table_name, col_names, col_types, records = await create_csv_datasource(
        db,
        user_id=user.id,
        name=name,
        filename=file.filename or "upload.csv",
        raw_bytes=raw_bytes,
    )
    background_tasks.add_task(
        load_csv_into_postgres_and_catalog,
        datasource_id=ds.id,
        schema_name=ds.schema_name,
        table_name=table_name,
        col_names=col_names,
        col_types=col_types,
        records=records,
    )
    return DatasourceOut(
        id=ds.id,
        name=ds.name,
        kind=ds.kind,  # type: ignore[arg-type]
        status=ds.status,  # type: ignore[arg-type]
        error=ds.error,
        created_at=ds.created_at,
    )


@router.get("/{datasource_id}/preview")
async def preview_datasource(
    datasource_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    settings = get_settings()
    ds = await get_datasource_for_user(db, datasource_id, user.id)
    allowed = await get_allowed_tables(db, ds.id)
    if not allowed:
        return {"columns": [], "rows": []}
    first_table = sorted(allowed)[0]
    validated = validate_sql(
        f'SELECT * FROM "{first_table}" LIMIT 20',
        allowed_schema=ds.schema_name,
        allowed_tables=allowed,
        max_rows=20,
    )
    res = await execute_sql(
        validated,
        schema_name=ds.schema_name,
        max_rows=20,
        timeout_ms=settings.query_timeout_ms,
        app_db=db,
        user_id=user.id,
        datasource_id=ds.id,
        source="user",
        sql_original=validated.sql,
    )
    return {"columns": res.columns, "rows": res.rows}


@router.delete("/{datasource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_datasource(
    datasource_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    await delete_csv_datasource(db, datasource_id=datasource_id, user_id=user.id)
