"""Rate limiting middleware using slowapi.

Limits (Req 8.21–8.24):
- POST /api/v1/auth/login : 10 requests/minute per IP address
- soumettreConsultation (pipeline) : 20 requests/minute per authenticated user
- General API (all other GraphQL + REST) : 100 requests/minute per authenticated user

On limit exceeded the response is HTTP 429 with:
- Retry-After header (seconds)
- JSON body with code RATE_LIMIT_EXCEEDED
"""

from __future__ import annotations

import math

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request
from starlette.responses import JSONResponse


def _get_user_or_ip(request: Request) -> str:
    """Return the authenticated user id, falling back to the remote IP."""
    user_id = getattr(getattr(request, "state", None), "user_id", None)
    if user_id:
        return str(user_id)
    return get_remote_address(request)


# Single limiter instance shared across the application.
limiter = Limiter(
    key_func=_get_user_or_ip,
    default_limits=["100/minute"],
    storage_uri="memory://",
)


def rate_limit_exceeded_handler(request: Request, exc: Exception) -> JSONResponse:
    """Custom 429 handler returning structured JSON with Retry-After header."""
    # slowapi's RateLimitExceeded stores the retry-after value in detail.
    retry_after: int = 60  # sensible default
    if hasattr(exc, "detail"):
        # detail is typically a string like "Rate limit exceeded: 10 per 1 minute"
        # The Retry-After value is available on the exception as well.
        pass

    # slowapi sets retry_after on the exception when available.
    if hasattr(exc, "retry_after"):
        try:
            retry_after = int(math.ceil(float(exc.retry_after)))  # type: ignore[union-attr]
        except (TypeError, ValueError):
            retry_after = 60

    return JSONResponse(
        status_code=429,
        headers={"Retry-After": str(retry_after)},
        content={
            "error": {
                "code": "RATE_LIMIT_EXCEEDED",
                "message": f"Limite de débit dépassée. Réessayez dans {retry_after} secondes.",
                "retry_after": retry_after,
            }
        },
    )
