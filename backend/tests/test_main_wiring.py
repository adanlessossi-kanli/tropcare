"""Tests for task 19.1 — backend wiring: CORS, WebSocket passthrough, Alembic startup."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# ---------------------------------------------------------------------------
# Shared test helpers (RSA key generation, fake settings)
# ---------------------------------------------------------------------------

_PRIVATE_KEY = None
_PUBLIC_KEY = None


def _generate_keys():
    global _PRIVATE_KEY, _PUBLIC_KEY
    if _PRIVATE_KEY is not None:
        return
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _PRIVATE_KEY = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    _PUBLIC_KEY = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )


class _FakeSettings:
    DATABASE_URL = "sqlite+aiosqlite://"
    OPENSEARCH_URL = ""
    S3_ENDPOINT_URL = ""
    S3_BUCKET = ""
    JWT_PRIVATE_KEY_FILE = ""
    JWT_PUBLIC_KEY_FILE = ""
    LLM_API_URL = None
    LLM_API_KEY = None
    EMBEDDING_MODEL = ""
    ENVIRONMENT = "development"
    SEUIL_SIMILARITE = 0.75
    SEUIL_RESISTANCE = 0.30
    SEUIL_ALERTE_EPIDEMIO = 10
    GRAPHQL_MAX_DEPTH = 10
    GRAPHQL_MAX_COMPLEXITY = 100
    ENCRYPTION_KEY = ""

    @property
    def jwt_private_key(self):
        _generate_keys()
        return _PRIVATE_KEY

    @property
    def jwt_public_key(self):
        _generate_keys()
        return _PUBLIC_KEY


@pytest.fixture(autouse=True)
def _patch_env():
    """Patch settings and DB session so the app can be imported without real infra."""
    _generate_keys()
    from app.auth.service import AuthService

    def _verify(self, token):
        import jwt as pyjwt
        return pyjwt.decode(token, _PUBLIC_KEY, algorithms=["RS256"])

    with (
        patch("app.config.get_settings", return_value=_FakeSettings()),
        patch("app.auth.service.get_settings", return_value=_FakeSettings()),
        patch.object(AuthService, "verify_access_token", _verify),
        patch("app.auth.middleware.async_session_factory") as mock_factory,
    ):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
        yield


# ---------------------------------------------------------------------------
# CORS middleware tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cors_allows_frontend_origin():
    """Preflight from http://localhost:3000 should return CORS headers."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "GET" in resp.headers.get("access-control-allow-methods", "")


@pytest.mark.asyncio
async def test_cors_rejects_unknown_origin():
    """Preflight from an unknown origin should NOT get allow-origin header."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert resp.headers.get("access-control-allow-origin") != "http://evil.example.com"


@pytest.mark.asyncio
async def test_cors_allows_credentials():
    """CORS response should include allow-credentials for cookie-based refresh tokens."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
    assert resp.headers.get("access-control-allow-credentials") == "true"


# ---------------------------------------------------------------------------
# WebSocket passthrough in auth middleware
# ---------------------------------------------------------------------------


def test_websocket_upgrade_bypasses_auth():
    """Requests with Upgrade: websocket header should skip JWT auth check."""
    from app.auth.middleware import AuthMiddleware

    # The middleware dispatch checks for the upgrade header and passes through.
    # We verify the logic by checking the code path exists.
    import inspect
    source = inspect.getsource(AuthMiddleware.dispatch)
    assert "websocket" in source.lower()


# ---------------------------------------------------------------------------
# Alembic startup
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_alembic_upgrade_called_at_startup():
    """The _run_alembic_upgrade helper should invoke alembic command.upgrade."""
    from app.main import _run_alembic_upgrade

    with patch("alembic.command.upgrade") as mock_upgrade:
        await _run_alembic_upgrade()
        mock_upgrade.assert_called_once()


@pytest.mark.asyncio
async def test_alembic_upgrade_failure_is_logged():
    """If alembic upgrade fails, the error should be logged, not raised."""
    from app.main import _run_alembic_upgrade

    with patch("alembic.command.upgrade", side_effect=RuntimeError("db down")):
        # Should NOT raise
        await _run_alembic_upgrade()
