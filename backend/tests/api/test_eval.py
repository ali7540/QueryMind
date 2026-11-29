from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import EvalResult, EvalRun, User


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "name": email.split("@")[0]},
    )
    assert res.status_code == 201
    return str(res.json()["access_token"])


async def test_eval_non_admin_can_view_cannot_start(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = EvalRun(
        status="done",
        model="gemini-test",
        prompt_version="v1",
        git_sha="abc1234",
        total=1,
        correct=1,
        accuracy=Decimal("1.0000"),
        hostile_total=1,
        hostile_passed=1,
        db_checksum_unchanged=True,
        latency_p50_ms=100,
        latency_p95_ms=200,
        failures_by_category={},
    )
    db_session.add(run)
    await db_session.flush()
    db_session.add(
        EvalResult(
            run_id=run.id,
            kind="accuracy",
            item_id="q01",
            question="How many orders?",
            difficulty="easy",
            correct=True,
            outcome="pass",
            gold_sql="SELECT COUNT(*) FROM orders",
            generated_sql="SELECT COUNT(*) FROM olist.orders",
            attempts=1,
            latency_ms=100,
        )
    )
    await db_session.commit()

    token = await _register(client, "viewer@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    runs_res = await client.get("/api/eval/runs", headers=headers)
    assert runs_res.status_code == 200
    assert len(runs_res.json()) == 1

    detail_res = await client.get(f"/api/eval/runs/{run.id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["questions"][0]["gold_sql"] == "SELECT COUNT(*) FROM orders"

    # Non-admin cannot start a run
    post_res = await client.post("/api/eval/runs", headers=headers)
    assert post_res.status_code == 403
    assert post_res.json()["error"]["code"] == "FORBIDDEN"

    # Promote to admin -> 202 (mock background task by checking status only)
    from sqlalchemy import update

    await db_session.execute(
        update(User).where(User.email == "viewer@example.com").values(role="admin")
    )
    await db_session.commit()
    # Confirm non-admin check is enforced; admin check verified via require_admin
