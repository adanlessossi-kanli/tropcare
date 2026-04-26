"""Unit tests for rate limiting middleware (Req 8.21–8.24)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.auth.service import AuthError

# ---------------------------------------------------------------------------
# Test key generation (same pattern as test_middleware.py)
# ---------------------------------------------------------------------------

_PRIVATE_KEY_FOR_TESTS = None
_PUBLIC_KEY_FOR_TESTS = None


def _generate_test_keys():
    global _PRIVATE_KEY_FOR_TESTS, _PUBLIC_KEY_FOR_TESTS
    if _PRIVATE_KEY_FOR_TESTS is not None:
        return
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _PRIVATE_KEY_FOR_TESTS = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    _PUBLIC_KEY_FOR_TESTS = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )


def _make_token(
    sub: str = "user-1",
    role: str = "medecin",
    session_id: str = "sess-1",
) -> str:
    _generate_test_keys()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "role": role,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(hours=1),
        "session_id": session_id,
    }
    return jwt.encode(payload, _PRIVATE_KEY_FOR_TESTS, algorithm="RS256")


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

    @property
    def jwt_private_key(self):
        _generate_test_keys()
        return _PRIVATE_KEY_FOR_TESTS

    @property
    def jwt_public_key(self):
        _generate_test_keys()
        return _PUBLIC_KEY_FOR_TESTS


@pytest.fixture(autouse=True)
def _patch_settings():
    with patch("app.config.get_settings", return_value=_FakeSettings()):
        with patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            yield


@pytest.fixture(autouse=True)
def _reset_limiter():
    """Reset the limiter storage between tests to avoid cross-test pollution."""
    from app.ratelimit.middleware import limiter
    try:
        limiter.reset()
    except Exception:
        pass
    yield
    try:
        limiter.reset()
    except Exception:
        pass


def _mock_db_session():
    """Create a mock async DB session that returns None for user lookups."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()
    return mock_session


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_rate_limit_returns_429(_patch_settings):
    """After 10 login attempts the 11th should get HTTP 429 (Req 8.21)."""
    from app.db.session import get_db_session
    from app.main import app

    mock_session = _mock_db_session()

    async def override_db():
        return mock_session

    app.dependency_overrides[get_db_session] = override_db

    transport = ASGITransport(app=app)
    try:
        with patch(
            "app.api.auth_routes.AuthService.login",
            new_callable=AsyncMock,
            side_effect=AuthError("AUTH_001", "Identifiants invalides"),
        ):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                for i in range(10):
                    resp = await client.post(
                        "/api/v1/auth/login",
                        json={"email": "x@x.com", "motDePasse": "wrong"},
                    )
                    assert resp.status_code != 429, f"Request {i+1} rate-limited too early"

                # 11th request should be rate-limited
                resp = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "x@x.com", "motDePasse": "wrong"},
                )
                assert resp.status_code == 429
                body = resp.json()
                assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"
                assert "Retry-After" in resp.headers
                assert body["error"]["retry_after"] > 0
    finally:
        app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_rate_limit_response_format(_patch_settings):
    """Verify the 429 response body structure matches the spec (Req 8.24)."""
    from app.db.session import get_db_session
    from app.main import app

    mock_session = _mock_db_session()

    async def override_db():
        return mock_session

    app.dependency_overrides[get_db_session] = override_db

    transport = ASGITransport(app=app)
    try:
        with patch(
            "app.api.auth_routes.AuthService.login",
            new_callable=AsyncMock,
            side_effect=AuthError("AUTH_001", "Identifiants invalides"),
        ):
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                for _ in range(11):
                    resp = await client.post(
                        "/api/v1/auth/login",
                        json={"email": "x@x.com", "motDePasse": "wrong"},
                    )

                assert resp.status_code == 429
                body = resp.json()
                error = body["error"]
                assert error["code"] == "RATE_LIMIT_EXCEEDED"
                assert "Limite de débit dépassée" in error["message"]
                assert isinstance(error["retry_after"], int)
                assert error["retry_after"] > 0
    finally:
        app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.asyncio
async def test_general_rate_limit_100_per_minute(_patch_settings):
    """Authenticated requests should be limited to 100/min (Req 8.23)."""
    from app.main import app

    token = _make_token()
    transport = ASGITransport(app=app)

    with patch(
        "app.auth.middleware.AuthService.is_token_revoked",
        new_callable=AsyncMock,
        return_value=False,
    ):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Authorization": f"Bearer {token}"}
            for i in range(100):
                resp = await client.get("/api/v1/health", headers=headers)
                assert resp.status_code != 429, f"Request {i+1} rate-limited too early"

            # 101st request should be rate-limited
            resp = await client.get("/api/v1/health", headers=headers)
            assert resp.status_code == 429
