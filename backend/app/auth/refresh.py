import hashlib
import secrets

from fastapi import Response

from app.core.config import get_settings

REFRESH_COOKIE_NAME = "qm_refresh"
REFRESH_COOKIE_PATH = "/api/auth"


def generate_refresh_token() -> str:
    """Generate a 256-bit URL-safe random refresh token."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """Return the SHA-256 hex digest of a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def set_refresh_cookie(response: Response, token: str) -> None:
    """Set the HttpOnly refresh token cookie scoped to /api/auth."""
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.refresh_token_ttl_days * 86400,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.env == "production",
        samesite="lax",
    )


def clear_refresh_cookie(response: Response) -> None:
    """Clear the refresh token cookie."""
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.env == "production",
        samesite="lax",
    )
