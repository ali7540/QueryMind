import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.google import GoogleVerifier
from app.auth.jwt import create_access_token
from app.auth.passwords import hash_password, verify_password
from app.auth.refresh import generate_refresh_token, hash_refresh_token
from app.auth.schemas import TokenResponse, UserOut
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import RefreshToken, User


async def _issue_tokens(
    db: AsyncSession,
    user: User,
    *,
    family_id: uuid.UUID | None = None,
) -> tuple[TokenResponse, str]:
    settings = get_settings()
    access_token, expires_in = create_access_token(user.id, user.role)
    raw_refresh = generate_refresh_token()
    token_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        family_id=family_id or uuid.uuid4(),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(token_row)
    await db.commit()
    await db.refresh(user)
    return (
        TokenResponse(
            access_token=access_token,
            expires_in=expires_in,
            user=UserOut.model_validate(user),
        ),
        raw_refresh,
    )


async def register_user(
    db: AsyncSession, *, email: str, password: str, name: str
) -> tuple[TokenResponse, str]:
    normalized_email = email.strip()
    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError("Email is already registered.", code="CONFLICT", status_code=409)

    user = User(
        email=normalized_email,
        name=name.strip(),
        password_hash=hash_password(password),
        role="user",
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise AppError("Email is already registered.", code="CONFLICT", status_code=409) from exc

    return await _issue_tokens(db, user)


async def login_user(db: AsyncSession, *, email: str, password: str) -> tuple[TokenResponse, str]:
    user = (await db.execute(select(User).where(User.email == email.strip()))).scalar_one_or_none()
    if (
        user is None
        or user.password_hash is None
        or not verify_password(password, user.password_hash)
    ):
        raise AppError("Invalid email or password.", code="UNAUTHENTICATED", status_code=401)
    return await _issue_tokens(db, user)


async def login_google(
    db: AsyncSession, *, id_token: str, verifier: GoogleVerifier
) -> tuple[TokenResponse, str]:
    info = await verifier.verify(id_token)
    user = (await db.execute(select(User).where(User.google_sub == info.sub))).scalar_one_or_none()

    if user is None:
        user = (await db.execute(select(User).where(User.email == info.email))).scalar_one_or_none()
        if user is not None:
            user.google_sub = info.sub
            await db.flush()
        else:
            user = User(
                email=info.email,
                name=info.name,
                google_sub=info.sub,
                role="user",
            )
            db.add(user)
            await db.flush()

    return await _issue_tokens(db, user)


async def refresh_session(
    db: AsyncSession, *, raw_refresh_token: str | None
) -> tuple[TokenResponse, str]:
    if not raw_refresh_token:
        raise AppError("Missing refresh token.", code="UNAUTHENTICATED", status_code=401)

    token_hash = hash_refresh_token(raw_refresh_token)
    token_row = (
        await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()

    if token_row is None:
        raise AppError("Invalid refresh token.", code="UNAUTHENTICATED", status_code=401)

    now = datetime.now(UTC)
    if token_row.revoked_at is not None:
        # Reuse detected: revoke every token in this family for this user
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == token_row.user_id,
                RefreshToken.family_id == token_row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await db.commit()
        raise AppError(
            "Refresh token reuse detected.",
            code="UNAUTHENTICATED",
            status_code=401,
        )

    if token_row.expires_at <= now:
        raise AppError("Refresh token expired.", code="UNAUTHENTICATED", status_code=401)

    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one_or_none()
    if user is None:
        raise AppError("User not found.", code="UNAUTHENTICATED", status_code=401)

    token_row.revoked_at = now
    await db.flush()
    return await _issue_tokens(db, user, family_id=token_row.family_id)


async def logout_session(db: AsyncSession, *, raw_refresh_token: str | None) -> None:
    if not raw_refresh_token:
        return
    token_hash = hash_refresh_token(raw_refresh_token)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == token_hash, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()
