from typing import Annotated

import sentry_sdk
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import sentry_sdk
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import decode_access_token
from app.core.errors import AppError
from app.db.models import User
from app.db.session import get_db

_bearer_scheme = HTTPBearer(auto_error=False)


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Resolve the authenticated user from the Bearer JWT access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("Authentication required.", code="UNAUTHENTICATED", status_code=401)

    payload = decode_access_token(credentials.credentials)
    user = (await db.execute(select(User).where(User.id == payload.user_id))).scalar_one_or_none()
    if user is None:
        raise AppError("User not found.", code="UNAUTHENTICATED", status_code=401)
    sentry_sdk.set_user({"id": str(user.id)})
    return user


async def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    """Ensure the authenticated user has the admin role."""
    if user.role != "admin":
        raise AppError("Admin access required.", code="FORBIDDEN", status_code=403)
    return user
