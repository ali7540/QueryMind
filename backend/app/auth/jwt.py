import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.errors import AppError

ALGORITHM = "HS256"


@dataclass(frozen=True)
class TokenPayload:
    user_id: uuid.UUID
    role: str


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    *,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed HS256 JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    ttl = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_ttl_min)
    )
    now = datetime.now(UTC)
    exp = now + ttl
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, max(int(ttl.total_seconds()), 0)


def decode_access_token(token: str) -> TokenPayload:
    """Verify and decode an access token, raising 401 AppError on any failure."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        role = payload.get("role")
        if not isinstance(sub, str) or not isinstance(role, str):
            raise AppError("Invalid access token.", code="UNAUTHENTICATED", status_code=401)
        return TokenPayload(user_id=uuid.UUID(sub), role=role)
    except jwt.ExpiredSignatureError as exc:
        raise AppError("Access token expired.", code="UNAUTHENTICATED", status_code=401) from exc
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AppError("Invalid access token.", code="UNAUTHENTICATED", status_code=401) from exc
