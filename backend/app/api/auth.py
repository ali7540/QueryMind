from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import current_user
from app.auth.google import GoogleVerifier, get_google_verifier
from app.auth.refresh import REFRESH_COOKIE_NAME, clear_refresh_cookie, set_refresh_cookie
from app.auth.schemas import (
    GoogleLoginRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.auth.service import (
    login_google,
    login_user,
    logout_session,
    refresh_session,
    register_user,
)
from app.core.rate_limit import limiter
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def register(
    request: Request,
    response: Response,
    body: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    token_resp, raw_refresh = await register_user(
        db, email=body.email, password=body.password, name=body.name
    )
    set_refresh_cookie(response, raw_refresh)
    return token_resp


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    token_resp, raw_refresh = await login_user(db, email=body.email, password=body.password)
    set_refresh_cookie(response, raw_refresh)
    return token_resp


@router.post("/google", response_model=TokenResponse)
async def google_login(
    response: Response,
    body: GoogleLoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    verifier: Annotated[GoogleVerifier, Depends(get_google_verifier)],
) -> TokenResponse:
    token_resp, raw_refresh = await login_google(db, id_token=body.id_token, verifier=verifier)
    set_refresh_cookie(response, raw_refresh)
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    token_resp, new_refresh = await refresh_session(db, raw_refresh_token=raw_refresh)
    set_refresh_cookie(response, new_refresh)
    return token_resp


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    await logout_session(db, raw_refresh_token=raw_refresh)
    clear_refresh_cookie(response)


@router.get("/me", response_model=UserOut)
async def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return UserOut.model_validate(user)
