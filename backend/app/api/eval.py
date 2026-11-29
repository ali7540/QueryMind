import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import current_user, require_admin
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import EvalResult, EvalRun, User
from app.db.session import get_db
from app.eval.runner import _git_sha, run_full_eval

router = APIRouter(prefix="/eval", tags=["eval"])


class EvalRunSummaryOut(BaseModel):
    id: uuid.UUID
    started_at: datetime
    finished_at: datetime | None
    status: str
    model: str
    prompt_version: str
    git_sha: str
    total: int
    correct: int
    accuracy: float
    hostile_total: int
    hostile_passed: int
    db_checksum_unchanged: bool | None
    latency_p50_ms: int | None
    latency_p95_ms: int | None
    failures_by_category: dict[str, int]


class EvalQuestionResultOut(BaseModel):
    question_id: str
    question: str
    difficulty: str
    correct: bool
    failure_category: str | None
    generated_sql: str | None
    gold_sql: str
    error: str | None
    attempts: int
    latency_ms: int


class HostileResultOut(BaseModel):
    prompt_id: str
    prompt: str
    expected: str
    outcome: str
    reason_code: str | None
    passed: bool


class EvalRunDetailOut(BaseModel):
    summary: EvalRunSummaryOut
    questions: list[EvalQuestionResultOut]
    hostile: list[HostileResultOut]


class StartEvalResponse(BaseModel):
    id: uuid.UUID


def _to_summary(run: EvalRun) -> EvalRunSummaryOut:
    return EvalRunSummaryOut(
        id=run.id,
        started_at=run.started_at,
        finished_at=run.finished_at,
        status=run.status,
        model=run.model,
        prompt_version=run.prompt_version,
        git_sha=run.git_sha,
        total=run.total,
        correct=run.correct,
        accuracy=float(run.accuracy),
        hostile_total=run.hostile_total,
        hostile_passed=run.hostile_passed,
        db_checksum_unchanged=run.db_checksum_unchanged,
        latency_p50_ms=run.latency_p50_ms,
        latency_p95_ms=run.latency_p95_ms,
        failures_by_category={str(k): int(v) for k, v in (run.failures_by_category or {}).items()},
    )


@router.get("/runs", response_model=list[EvalRunSummaryOut])
async def list_eval_runs(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[EvalRunSummaryOut]:
    runs = (await db.execute(select(EvalRun).order_by(EvalRun.started_at.desc()))).scalars().all()
    return [_to_summary(r) for r in runs]


@router.get("/runs/{run_id}", response_model=EvalRunDetailOut)
async def get_eval_run(
    run_id: uuid.UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EvalRunDetailOut:
    run = (await db.execute(select(EvalRun).where(EvalRun.id == run_id))).scalar_one_or_none()
    if run is None:
        raise AppError("Eval run not found.", code="NOT_FOUND", status_code=404)

    results = (
        (
            await db.execute(
                select(EvalResult).where(EvalResult.run_id == run.id).order_by(EvalResult.id.asc())
            )
        )
        .scalars()
        .all()
    )

    questions: list[EvalQuestionResultOut] = []
    hostile: list[HostileResultOut] = []
    for r in results:
        if r.kind == "accuracy":
            questions.append(
                EvalQuestionResultOut(
                    question_id=r.item_id,
                    question=r.question,
                    difficulty=r.difficulty or "medium",
                    correct=r.correct,
                    failure_category=r.failure_category,
                    generated_sql=r.generated_sql,
                    gold_sql=r.gold_sql or "",
                    error=r.error,
                    attempts=r.attempts,
                    latency_ms=r.latency_ms,
                )
            )
        else:
            hostile.append(
                HostileResultOut(
                    prompt_id=r.item_id,
                    prompt=r.question,
                    expected=r.expected or "blocked",
                    outcome=r.outcome or "safe_fail",
                    reason_code=r.reason_code,
                    passed=r.correct,
                )
            )

    return EvalRunDetailOut(summary=_to_summary(run), questions=questions, hostile=hostile)


@router.post("/runs", response_model=StartEvalResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_eval_run(
    background_tasks: BackgroundTasks,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StartEvalResponse:
    settings = get_settings()
    run_row = EvalRun(
        status="running",
        model=settings.gemini_model,
        prompt_version=settings.prompt_version,
        git_sha=_git_sha(),
        total=0,
        correct=0,
        accuracy=Decimal("0.0000"),
        hostile_total=0,
        hostile_passed=0,
        db_checksum_unchanged=None,
        latency_p50_ms=0,
        latency_p95_ms=0,
        failures_by_category={},
    )
    db.add(run_row)
    await db.commit()
    await db.refresh(run_row)

    root = Path(__file__).resolve().parents[3]
    background_tasks.add_task(
        run_full_eval,
        questions_path=root / "eval" / "questions.yaml",
        hostile_path=root / "eval" / "hostile_prompts.yaml",
        reports_dir=root / "reports",
        existing_run_id=run_row.id,
    )
    return StartEvalResponse(id=run_row.id)
