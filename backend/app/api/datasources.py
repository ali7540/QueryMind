import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import DatasourceOut, TableDetailOut
from app.auth.deps import current_user
from app.datasources.service import (
    get_datasource_for_user,
    get_datasource_tables_detail,
    list_datasources_for_user,
)
from app.db.models import User
from app.db.session import get_db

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
