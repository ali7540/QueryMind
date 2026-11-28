import asyncio
from dataclasses import dataclass
from typing import Protocol

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class GoogleTokenInfo:
    sub: str
    email: str
    name: str


class GoogleVerifier(Protocol):
    async def verify(self, token: str) -> GoogleTokenInfo:
        """Verify a Google ID token and return user identity claims."""
        ...


class RealGoogleVerifier:
    """Verifies Google ID tokens against Google's public keys."""

    async def verify(self, token: str) -> GoogleTokenInfo:
        settings = get_settings()
        if not settings.google_client_id:
            raise AppError(
                "Google sign-in is not configured.",
                code="UNAUTHENTICATED",
                status_code=401,
            )
        try:
            idinfo = await asyncio.to_thread(
                google_id_token.verify_oauth2_token,
                token,
                google_requests.Request(),
                settings.google_client_id,
            )
        except Exception as exc:
            raise AppError(
                "Invalid Google ID token.",
                code="UNAUTHENTICATED",
                status_code=401,
            ) from exc

        if not idinfo.get("email_verified") or not idinfo.get("email") or not idinfo.get("sub"):
            raise AppError(
                "Google account email is not verified.",
                code="UNAUTHENTICATED",
                status_code=401,
            )
        name = str(idinfo.get("name") or str(idinfo["email"]).split("@", 1)[0])
        return GoogleTokenInfo(
            sub=str(idinfo["sub"]),
            email=str(idinfo["email"]),
            name=name,
        )


def get_google_verifier() -> GoogleVerifier:
    """FastAPI dependency returning the Google ID-token verifier."""
    return RealGoogleVerifier()
