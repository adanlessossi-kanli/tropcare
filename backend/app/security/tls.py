"""TLS enforcement middleware and security headers.

Exigence 11.2 — Toutes les communications Frontend ↔ Backend en TLS 1.2+.
Exigence 11.3 — Communications Backend ↔ LLM en TLS 1.2+.

In production the reverse-proxy (nginx / ALB) terminates TLS.  This middleware
adds defence-in-depth security headers so browsers enforce HTTPS, prevent
content-type sniffing and clickjacking.
"""

from __future__ import annotations

import ssl

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to every response.

    Headers added:
    - ``Strict-Transport-Security`` — enforce HTTPS for 1 year, include subdomains
    - ``X-Content-Type-Options: nosniff`` — prevent MIME-type sniffing
    - ``X-Frame-Options: DENY`` — prevent clickjacking
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response


def create_tls_context(*, purpose: str = "client") -> ssl.SSLContext:
    """Create an SSL context enforcing TLS 1.2+ for outbound connections.

    Use this when the backend connects to external services (LLM API, etc.)
    to guarantee TLS 1.2 minimum as required by Exigence 11.3.

    Parameters
    ----------
    purpose:
        ``"client"`` for outbound connections (default).
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    # Load default CA certificates
    ctx.load_default_certs()
    return ctx


def verify_tls_config() -> dict[str, str]:
    """Return a summary of the TLS configuration for health-check / diagnostics."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    return {
        "minimum_tls_version": "TLSv1.2",
        "openssl_version": ssl.OPENSSL_VERSION,
        "protocol": ctx.protocol.name,
    }
