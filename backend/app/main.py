"""TropCare FastAPI application entry point."""

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from strawberry.fastapi import GraphQLRouter
from strawberry.http import GraphQLHTTPResponse
from strawberry.types import ExecutionResult

from app.api.auth_routes import router as auth_router
from app.api.document_routes import router as document_router
from app.audit.correlation import CorrelationIdMiddleware
from app.auth.middleware import AuthMiddleware
from app.auth.service import AuthService
from app.config import get_settings
from app.db.session import async_session_factory
from app.graphql.context import get_context
from app.graphql.errors import ErrorCode, make_rest_error_body
from app.graphql.schema import _custom_process_errors, schema
from app.ratelimit.middleware import limiter, rate_limit_exceeded_handler
from app.security.tls import SecurityHeadersMiddleware

logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(
    title="TropCare API",
    version="0.1.0",
    docs_url="/api/docs" if settings.ENVIRONMENT == "development" else None,
    redoc_url=None,
)


# --- REST error handlers (Req 7.10) ---


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return structured REST error for validation failures."""
    correlation_id = getattr(request.state, "correlation_id", None) or str(uuid.uuid4())
    body = make_rest_error_body(
        ErrorCode.INTERNAL_ERROR,
        f"Erreur de validation : {exc.errors()}",
        correlation_id,
    )
    return JSONResponse(status_code=422, content=body)


@app.exception_handler(Exception)
async def generic_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Catch-all handler: log full error, return correlation_id (Req 7.10)."""
    correlation_id = getattr(request.state, "correlation_id", None) or str(uuid.uuid4())
    logger.exception("Unhandled error", extra={"correlation_id": correlation_id})
    body = make_rest_error_body(
        ErrorCode.INTERNAL_ERROR,
        "Erreur interne du serveur",
        correlation_id,
    )
    return JSONResponse(status_code=500, content=body)


# --- Rate limiting (slowapi) ---
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_middleware(SlowAPIMiddleware)

# Authentication middleware — wraps ALL requests (GraphQL + REST)
app.add_middleware(AuthMiddleware)

# Correlation ID middleware — outermost, assigns unique ID to every request (Exigence 11.7)
app.add_middleware(CorrelationIdMiddleware)

# Security headers middleware — HSTS, X-Content-Type-Options, X-Frame-Options (Exigence 11.2)
app.add_middleware(SecurityHeadersMiddleware)

# CORS middleware — allow frontend (Next.js) to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register auth REST routes (Req 7.13 — /api/v1/ prefix)
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])

# Register document upload REST routes (Req 7.13 — /api/v1/ prefix)
app.include_router(document_router, prefix="/api/v1/documents", tags=["documents"])

# Register GraphQL router (Strawberry code-first, Req 7.1)
# Conditional introspection: enabled in dev, disabled in prod (Req 7.7)
# Custom error formatting with extensions (code + correlation_id) per Req 7.9


class TropCareGraphQLRouter(GraphQLRouter):  # type: ignore[type-arg]
    """Custom GraphQL router with error formatting (Req 7.9)."""

    async def process_result(
        self, request: Request, result: ExecutionResult
    ) -> GraphQLHTTPResponse:
        """Override to inject code + correlation_id into error extensions."""
        data: GraphQLHTTPResponse = {"data": result.data}

        if result.errors:
            data["errors"] = _custom_process_errors(result.errors)

        if result.extensions:
            data["extensions"] = result.extensions

        return data


graphql_router = TropCareGraphQLRouter(
    schema,
    context_getter=get_context,
    allow_queries_via_get=False,
)
app.include_router(graphql_router, prefix="/graphql")


@app.on_event("startup")
async def on_startup() -> None:
    """Run Alembic migrations and create the initial admin account if needed."""
    # Run Alembic migrations to ensure the database schema is up to date
    await _run_alembic_upgrade()

    # Create the initial admin account if the database is empty
    try:
        auth_service = AuthService()
        async with async_session_factory() as session:
            await auth_service.ensure_initial_admin(session)
            await session.commit()
        logger.info("Initial admin check completed")
    except Exception:
        logger.exception("Failed to create initial admin account")


async def _run_alembic_upgrade() -> None:
    """Execute ``alembic upgrade head`` as a subprocess to avoid blocking the event loop."""
    import asyncio

    proc = await asyncio.create_subprocess_exec(
        "alembic", "upgrade", "head",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if stdout:
        for line in stdout.decode().strip().splitlines():
            logger.info(line)
    if stderr:
        for line in stderr.decode().strip().splitlines():
            logger.info(line)

    if proc.returncode != 0:
        logger.error("Alembic migration failed with exit code %d", proc.returncode)
    else:
        logger.info("Alembic migrations applied successfully")


@app.get("/api/v1/health")
async def health_check() -> dict:
    """Health check endpoint (Req 7.8)."""
    return {"status": "ok"}
