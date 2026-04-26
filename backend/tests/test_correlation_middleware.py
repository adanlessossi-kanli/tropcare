"""Unit tests for the CorrelationIdMiddleware (Exigence 11.7)."""

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.audit.correlation import CorrelationIdMiddleware


def _make_app():
    """Create a minimal Starlette app with the correlation middleware."""

    async def homepage(request: Request) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", None)
        return JSONResponse({"correlation_id": corr_id})

    app = Starlette(routes=[Route("/", homepage)])
    app.add_middleware(CorrelationIdMiddleware)
    return app


def test_correlation_id_is_set_on_request_state():
    """Every request should have a correlation_id in request.state."""
    client = TestClient(_make_app())
    resp = client.get("/")
    data = resp.json()
    assert data["correlation_id"] is not None
    assert len(data["correlation_id"]) == 36  # UUID4 format


def test_correlation_id_in_response_header():
    """The X-Correlation-ID header should be present in the response."""
    client = TestClient(_make_app())
    resp = client.get("/")
    assert "x-correlation-id" in resp.headers
    assert resp.headers["x-correlation-id"] == resp.json()["correlation_id"]


def test_correlation_id_unique_per_request():
    """Each request should get a unique correlation_id."""
    client = TestClient(_make_app())
    ids = {client.get("/").json()["correlation_id"] for _ in range(5)}
    assert len(ids) == 5
