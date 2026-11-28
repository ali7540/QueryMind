from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.google import GoogleTokenInfo, GoogleVerifier, get_google_verifier
from app.auth.jwt import create_access_token
from app.auth.refresh import REFRESH_COOKIE_NAME
from app.db.models import RefreshToken, User
from app.main import app


class FakeGoogleVerifier:
    def __init__(self, info: GoogleTokenInfo) -> None:
        self._info = info

    async def verify(self, token: str) -> GoogleTokenInfo:
        if token == "bad-token":
            from app.core.errors import AppError

            raise AppError("Invalid Google ID token.", code="UNAUTHENTICATED", status_code=401)
        return self._info


async def test_register_login_me_and_db_hashes(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    reg = await client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "password123", "name": "Alice"},
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["token_type"] == "bearer"
    assert reg_body["user"]["email"] == "alice@example.com"
    assert reg_body["user"]["role"] == "user"
    assert REFRESH_COOKIE_NAME in reg.cookies

    # Verify password is stored as argon2 hash and refresh token is hashed in DB
    user = (
        await db_session.execute(select(User).where(User.email == "alice@example.com"))
    ).scalar_one()
    assert user.password_hash is not None
    assert user.password_hash.startswith("$argon2")

    raw_cookie = reg.cookies[REFRESH_COOKIE_NAME]
    rt_row = (
        await db_session.execute(select(RefreshToken).where(RefreshToken.user_id == user.id))
    ).scalar_one()
    assert rt_row.token_hash != raw_cookie
    assert len(rt_row.token_hash) == 64

    # Login
    login = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    access_token = login.json()["access_token"]

    # /me
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


async def test_duplicate_email_409(client: AsyncClient) -> None:
    payload = {"email": "dup@example.com", "password": "password123", "name": "Dup"}
    first = await client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = await client.post("/api/auth/register", json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CONFLICT"


async def test_wrong_password_401(client: AsyncClient) -> None:
    await client.post(
        "/api/auth/register",
        json={"email": "bob@example.com", "password": "password123", "name": "Bob"},
    )
    bad = await client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_expired_access_token_401(client: AsyncClient, db_session: AsyncSession) -> None:
    reg = await client.post(
        "/api/auth/register",
        json={"email": "exp@example.com", "password": "password123", "name": "Exp"},
    )
    user_id = reg.json()["user"]["id"]
    user = (await db_session.execute(select(User).where(User.id == user_id))).scalar_one()
    expired_token, _ = create_access_token(user.id, user.role, expires_delta=timedelta(seconds=-10))
    res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_refresh_rotation_and_reuse_revokes_family(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/auth/register",
        json={"email": "rot@example.com", "password": "password123", "name": "Rot"},
    )
    assert reg.status_code == 201
    old_cookie = reg.cookies[REFRESH_COOKIE_NAME]

    # First refresh rotates cookie
    ref1 = await client.post("/api/auth/refresh", cookies={REFRESH_COOKIE_NAME: old_cookie})
    assert ref1.status_code == 200
    new_cookie = ref1.cookies[REFRESH_COOKIE_NAME]
    assert new_cookie != old_cookie

    # Reusing the old token triggers reuse detection and revokes the whole family
    reuse = await client.post("/api/auth/refresh", cookies={REFRESH_COOKIE_NAME: old_cookie})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "UNAUTHENTICATED"

    # Even the newer token in the same family is now revoked
    after_reuse = await client.post("/api/auth/refresh", cookies={REFRESH_COOKIE_NAME: new_cookie})
    assert after_reuse.status_code == 401


async def test_logout_revokes_refresh_token(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/auth/register",
        json={"email": "out@example.com", "password": "password123", "name": "Out"},
    )
    cookie_val = reg.cookies[REFRESH_COOKIE_NAME]

    out = await client.post("/api/auth/logout", cookies={REFRESH_COOKIE_NAME: cookie_val})
    assert out.status_code == 204

    after_logout = await client.post("/api/auth/refresh", cookies={REFRESH_COOKIE_NAME: cookie_val})
    assert after_logout.status_code == 401


async def test_google_login_with_fake_verifier(client: AsyncClient) -> None:
    fake = FakeGoogleVerifier(
        GoogleTokenInfo(sub="google-sub-123", email="guser@example.com", name="Google User")
    )

    def _override_verifier() -> GoogleVerifier:
        return fake

    app.dependency_overrides[get_google_verifier] = _override_verifier
    try:
        res = await client.post("/api/auth/google", json={"id_token": "valid-fake-token"})
        assert res.status_code == 200
        body = res.json()
        assert body["user"]["email"] == "guser@example.com"
        assert body["user"]["name"] == "Google User"
        assert REFRESH_COOKIE_NAME in res.cookies

        bad = await client.post("/api/auth/google", json={"id_token": "bad-token"})
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "UNAUTHENTICATED"
    finally:
        app.dependency_overrides.pop(get_google_verifier, None)
