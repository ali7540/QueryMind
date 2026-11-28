import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import CreateSavedQueryRequest, SavedQueryOut
from app.auth.deps import current_user
from app.core.errors import AppError
from app.datasources.service import get_datasource_for_user
from app.db.models import SavedQuery, User
from app.db.session import get_db

router = APIRouter(prefix="/saved-queries", tags=["saved-queries"])


@router.get("", response_model=list[SavedQueryOut])
async def list_saved_queries(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SavedQueryOut]:
    rows = (
        (
            await db.execute(
                select(SavedQuery)
                .where(SavedQuery.user_id == user.id)
                .order_by(SavedQuery.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [SavedQueryOut.model_validate(r) for r in rows]


@router.post("", response_model=SavedQueryOut, status_code=status.HTTP_201_CREATED)
async def create_saved_query(
    body: CreateSavedQueryRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SavedQueryOut:
    await get_datasource_for_user(db, body.datasource_id, user.id)
    sq = SavedQuery(
        user_id=user.id,
        datasource_id=body.datasource_id,
        title=body.title.strip(),
        question=body.question.strip(),
        sql=body.sql.strip(),
    )
    db.add(sq)
    await db.commit()
    await db.refresh(sq)
    return SavedQueryOut.model_validate(sq)


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_query(
    saved_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    sq = (
        await db.execute(
            select(SavedQuery).where(SavedQuery.id == saved_id, SavedQuery.user_id == user.id)
        )
    ).scalar_one_or_none()
    if sq is None:
        raise AppError("Saved query not found.", code="NOT_FOUND", status_code=404)
    await db.delete(sq)
    await db.commit()
