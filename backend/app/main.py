import uuid
from collections.abc import Awaitable, Callable

import sentry_sdk
import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.conversations import router as conversations_router
from app.api.datasources import router as datasources_router
from app.api.eval import router as eval_router
from app.api.health import router as health_router
from app.api.query import router as query_router
from app.api.saved import router as saved_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import register_rate_limiter
from app.core.sentry import init_sentry


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)
    init_sentry()

    application = FastAPI(title="QueryMind API", version=settings.app_version)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        sentry_sdk.set_tag("request_id", request_id)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    register_error_handlers(application)
    register_rate_limiter(application)
    application.include_router(health_router, prefix="/api")
    application.include_router(auth_router, prefix="/api")
    application.include_router(datasources_router, prefix="/api")
    application.include_router(conversations_router, prefix="/api")
    application.include_router(query_router, prefix="/api")
    application.include_router(saved_router, prefix="/api")
    application.include_router(eval_router, prefix="/api")

    @application.get("/")
    async def root() -> dict[str, str]:
        return {"status": "ok", "service": "querymind-backend"}

    if settings.env == "development":

        @application.get("/api/debug/sentry")
        async def sentry_debug() -> None:
            raise RuntimeError("Sentry test from QueryMind backend")

    return application


app = create_app()
