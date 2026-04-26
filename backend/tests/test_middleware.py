"""Unit tests for the authentication middleware."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.auth.middleware import _is_public
from app.auth.service import AuthService

# ---------------------------------------------------------------------------
# _is_public helper tests
# ---------------------------------------------------------------------------


class TestIsPublic:
    def test_login_is_public(self):
        assert _is_public("/api/v1/auth/login") is True

    def test_refresh_is_public(self):
        assert _is_public("/api/v1/auth/refresh") is True

    def test_health_is_public(self):
        assert _is_public("/api/v1/health") is True

    def test_docs_is_public(self):
        assert _is_public("/api/docs") is True

    def test_openapi_json_is_public(self):
        assert _is_public("/openapi.json") is True

    def test_random_path_is_not_public(self):
        assert _is_public("/api/v1/patients") is False

    def test_graphql_is_not_public(self):
        assert _is_public("/graphql") is False

    def test_docs_subpath_is_public(self):
        assert _is_public("/api/docs/oauth2-redirect") is True


# ---------------------------------------------------------------------------
# Integration tests using the real FastAPI app
# ---------------------------------------------------------------------------

# We need to patch settings so JWT keys are available without real files.
_PRIVATE_KEY_FOR_TESTS = None
_PUBLIC_KEY_FOR_TESTS = None


def _generate_test_keys():
    """Generate an RSA key pair for tests (cached at module level)."""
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
    expired: bool = False,
) -> str:
    _generate_test_keys()
    now = datetime.now(timezone.utc)
    exp = now - timedelta(hours=1) if expired else now + timedelta(hours=1)
    payload = {
        "sub": sub,
        "role": role,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": exp,
        "session_id": session_id,
    }
    return jwt.encode(payload, _PRIVATE_KEY_FOR_TESTS, algorithm="RS256")


class _FakeSettings:
    """Minimal settings stub that provides JWT keys without files."""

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
    """Patch get_settings and the middleware's DB session factory.

    Also ensures the middleware's AuthService uses the test RSA keys,
    even when the app was already imported by another test module.
    """
    _generate_test_keys()

    def _verify_with_test_key(self, token: str) -> dict:
        import jwt as pyjwt
        return pyjwt.decode(token, _PUBLIC_KEY_FOR_TESTS, algorithms=["RS256"])

    with patch("app.config.get_settings", return_value=_FakeSettings()), \
         patch("app.auth.service.get_settings", return_value=_FakeSettings()), \
         patch.object(
             AuthService, "verify_access_token", _verify_with_test_key,
         ), \
         patch("app.auth.middleware.async_session_factory") as mock_factory:

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
        yield mock_factory


@pytest.mark.asyncio
async def test_public_endpoint_no_auth_required(_patch_settings):
    """Health check should work without a token."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_protected_endpoint_missing_token(_patch_settings):
    """A request without Authorization header should get 401."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/patients")
    assert resp.status_code == 401
    body = resp.json()
    assert body["error"]["code"] == "AUTH_001"


@pytest.mark.asyncio
async def test_protected_endpoint_expired_token(_patch_settings):
    """An expired JWT should return AUTH_002."""
    from app.main import app

    token = _make_token(expired=True)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/patients",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 401
    body = resp.json()
    assert body["error"]["code"] == "AUTH_002"


@pytest.mark.asyncio
async def test_protected_endpoint_invalid_token(_patch_settings):
    """A garbage token should return AUTH_001."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/patients",
            headers={"Authorization": "Bearer not.a.real.token"},
        )
    assert resp.status_code == 401
    body = resp.json()
    assert body["error"]["code"] == "AUTH_001"


@pytest.mark.asyncio
async def test_valid_token_passes_through(_patch_settings):
    """A valid JWT should pass the middleware (even if the route 404s)."""
    from app.main import app

    token = _make_token()

    # The autouse fixture already mocks async_session_factory to return
    # scalar_one_or_none() = None (not revoked), so no extra patch needed.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/patients",
            headers={"Authorization": f"Bearer {token}"},
        )
    # The route doesn't exist, so we expect 404 (not 401)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_revoked_token_returns_401(_patch_settings):
    """A revoked token should return 401."""
    from app.main import app

    token = _make_token()

    # Configure the mock session factory to simulate a revoked token:
    # scalar_one_or_none() returns a truthy value (token found in revocation list).
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = MagicMock()  # truthy = revoked
    mock_session.execute = AsyncMock(return_value=mock_result)
    _patch_settings.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    _patch_settings.return_value.__aexit__ = AsyncMock(return_value=False)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/patients",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 401
    body = resp.json()
    assert body["error"]["code"] == "AUTH_001"
    assert "révoqué" in body["error"]["message"]
