from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.errors import ErrorDetail, ErrorEnvelope

limiter = Limiter(key_func=get_remote_address)


async def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code="RATE_LIMITED",
            message="Too many requests. Please try again later.",
            details={"detail": str(exc.detail)},
        )
    )
    return JSONResponse(status_code=429, content=envelope.model_dump())


def register_rate_limiter(app: FastAPI) -> None:
    """Attach slowapi limiter and 429 error-envelope handler to the app."""
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)  # type: ignore[arg-type]
