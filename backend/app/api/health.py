from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.llm.router import get_llm_health_status

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["ok", "degraded"]
    db: Literal["ok", "error"]
    llm: Literal["ok", "degraded", "unknown"]
    version: str


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Annotated[AsyncSession, Depends(get_db)]) -> HealthResponse:
    """Check database connectivity and return service health."""
    settings = get_settings()
    db_status: Literal["ok", "error"] = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("health_db_check_failed", error=str(exc))
        db_status = "error"

    overall: Literal["ok", "degraded"] = "ok" if db_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        db=db_status,
        llm=get_llm_health_status(),
        version=settings.app_version,
    )
