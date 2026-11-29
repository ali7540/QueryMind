from typing import Any

import sentry_sdk

from app.core.config import get_settings

SCRUB_HEADERS = frozenset({"authorization", "cookie", "set-cookie", "x-goog-api-key"})


def _before_send(event: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any] | None:
    """Drop expected <500 domain errors and scrub sensitive request headers."""
    exc_info = hint.get("exc_info")
    if isinstance(exc_info, tuple) and len(exc_info) >= 2:
        exc = exc_info[1]
        if exc is not None and getattr(exc, "status_code", 500) < 500:
            return None

    headers = event.get("request", {}).get("headers")
    if isinstance(headers, dict):
        for key in list(headers):
            if str(key).lower() in SCRUB_HEADERS:
                headers[key] = "[scrubbed]"
    return event


def init_sentry() -> None:
    """Initialize Sentry SDK before FastAPI() when SENTRY_DSN is configured."""
    settings = get_settings()
    if not settings.sentry_dsn:
        return
    # Note: sentry-sdk 3.x disables PII by default; _before_send scrubs sensitive headers.
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        release=settings.git_sha,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        before_send=_before_send,  # type: ignore[arg-type]
    )
