"""Starlette authentication middleware.

Intercepts every request, extracts the Bearer token, verifies the JWT,
checks the revocation list, and stores user info in ``request.state``.
Public endpoints are skipped.

Error codes:
- AUTH_001: missing / invalid token
- AUTH_002: token expired
"""

import logging
import uuid

import jwt
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.auth.service import AuthService
from app.db.session import async_session_factory

logger = logging.getLogger(__name__)

# Paths that do NOT require authentication.
PUBLIC_PATHS: set[str] = {
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
    "/api/v1/health",
    "/api/docs",
    "/api/docs/oauth2-redirect",
    "/openapi.json",
}

# Prefixes that are also public (Swagger sub-resources).
PUBLIC_PREFIXES: tuple[str, ...] = (
    "/api/docs",
)


def _is_public(path: str) -> bool:
    """Return True if *path* should bypass authentication."""
    if path in PUBLIC_PATHS:
        return True
    for prefix in PUBLIC_PREFIXES:
        if path.startswith(prefix):
            return True
    return False


def _error_json(code: str, message: str, status: int, correlation_id: str | None = None) -> JSONResponse:
    """Build a structured JSON error response."""
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "correlation_id": correlation_id or str(uuid.uuid4()),
            }
        },
    )


class AuthMiddleware(BaseHTTPMiddleware):
    """JWT authentication middleware applied to all requests."""

    def __init__(self, app):  # noqa: ANN001
        super().__init__(app)
        self._auth_service = AuthService()

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Skip public endpoints
        if _is_public(request.url.path):
            return await call_next(request)

        # Allow WebSocket upgrade requests to pass through — Strawberry handles
        # subscription auth via the GraphQL context (connection_init payload).
        if request.headers.get("upgrade", "").lower() == "websocket":
            return await call_next(request)

        # Retrieve correlation_id set by CorrelationIdMiddleware (if available)
        corr_id = getattr(request.state, "correlation_id", None)

        # --- Extract Bearer token ---
        auth_header = request.headers.get("authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return _error_json("AUTH_001", "Jeton d'accès manquant", 401, corr_id)

        token = auth_header[len("Bearer "):]

        # --- Verify JWT ---
        try:
            payload = self._auth_service.verify_access_token(token)
        except jwt.ExpiredSignatureError:
            return _error_json("AUTH_002", "Jeton d'accès expiré", 401, corr_id)
        except jwt.InvalidTokenError:
            return _error_json("AUTH_001", "Jeton d'accès invalide", 401, corr_id)

        jti: str = payload.get("jti", "")

        # --- Check revocation list ---
        try:
            async with async_session_factory() as session:
                if await self._auth_service.is_token_revoked(jti, session):
                    return _error_json("AUTH_001", "Jeton d'accès révoqué", 401, corr_id)
        except Exception:
            logger.exception("Error checking token revocation")
            return _error_json("AUTH_001", "Erreur de vérification du jeton", 401, corr_id)

        # --- Store user info on request.state ---
        request.state.user_id = payload.get("sub", "")
        request.state.user_role = payload.get("role", "")
        request.state.session_id = payload.get("session_id", "")
        request.state.jti = jti

        return await call_next(request)
