from app.core.errors import AppError
from app.core.sentry import _before_send


def test_before_send_drops_4xx_and_scrubs_headers() -> None:
    # < 500 domain error is dropped
    dropped = _before_send(
        {"request": {"headers": {"Authorization": "Bearer secret"}}},
        {"exc_info": (AppError, AppError("Not found", code="NOT_FOUND", status_code=404), None)},
    )
    assert dropped is None

    # 500 error is kept and sensitive headers are scrubbed
    event = {
        "request": {
            "headers": {
                "Authorization": "Bearer secret-jwt",
                "Cookie": "qm_refresh=abc",
                "X-Goog-Api-Key": "secret-key",
                "User-Agent": "pytest",
            }
        }
    }
    kept = _before_send(
        event,
        {"exc_info": (RuntimeError, RuntimeError("boom"), None)},
    )
    assert kept is not None
    headers = kept["request"]["headers"]
    assert headers["Authorization"] == "[scrubbed]"
    assert headers["Cookie"] == "[scrubbed]"
    assert headers["X-Goog-Api-Key"] == "[scrubbed]"
    assert headers["User-Agent"] == "pytest"
