"""GraphQL and REST error formatting for TropCare.

GraphQL errors conform to the GraphQL spec: errors array with message,
locations, and extensions containing code + correlation_id (Req 7.9).

REST errors use HTTP status code + JSON body with code, message,
correlation_id (Req 7.10).
"""

from __future__ import annotations

import logging
import uuid
from enum import Enum
from typing import Any

from graphql import GraphQLError

logger = logging.getLogger(__name__)


class ErrorCode(str, Enum):
    """Application error codes matching the design document."""

    # Authentification
    INVALID_CREDENTIALS = "AUTH_001"
    TOKEN_EXPIRED = "AUTH_002"
    INSUFFICIENT_PERMISSIONS = "AUTH_003"
    ACCOUNT_LOCKED = "AUTH_004"
    PASSWORD_CHANGE_REQUIRED = "AUTH_005"
    SESSION_LIMIT_EXCEEDED = "AUTH_006"

    # Patient
    PATIENT_NOT_FOUND = "PAT_001"
    DUPLICATE_PATIENT = "PAT_002"
    PATIENT_LOCKED = "PAT_003"
    INVALID_STATUS_TRANSITION = "PAT_004"
    MISSING_REQUIRED_FIELDS = "PAT_005"

    # Pipeline
    PIPELINE_TIMEOUT = "PIPE_001"
    AGENT_TIMEOUT = "PIPE_002"
    LLM_UNAVAILABLE = "PIPE_003"

    # RAG
    OPENSEARCH_UNAVAILABLE = "RAG_001"
    INDEXATION_FAILED = "RAG_002"

    # Documents
    INVALID_FILE_FORMAT = "DOC_001"
    FILE_TOO_LARGE = "DOC_002"
    S3_UPLOAD_FAILED = "DOC_003"

    # Synchronisation
    SYNC_CONFLICT = "SYNC_001"

    # Général
    INTERNAL_ERROR = "GEN_001"
    QUERY_TOO_DEEP = "GEN_002"
    QUERY_TOO_COMPLEX = "GEN_003"
    LAST_ADMIN_DELETION = "GEN_004"
    RATE_LIMIT_EXCEEDED = "GEN_005"


def make_graphql_error(
    message: str,
    code: str | ErrorCode,
    correlation_id: str | None = None,
) -> GraphQLError:
    """Create a GraphQLError with extensions containing code and correlation_id."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())
    code_str = code.value if isinstance(code, ErrorCode) else code
    return GraphQLError(
        message=message,
        extensions={
            "code": code_str,
            "correlation_id": correlation_id,
        },
    )


def format_graphql_error(error: GraphQLError, correlation_id: str | None = None) -> dict[str, Any]:
    """Format a GraphQLError into the spec-compliant response shape.

    Ensures every error has extensions with code + correlation_id.
    """
    formatted: dict[str, Any] = {"message": error.message}

    if error.locations:
        formatted["locations"] = [
            {"line": loc.line, "column": loc.column} for loc in error.locations
        ]

    if error.path:
        formatted["path"] = error.path

    extensions = dict(error.extensions) if error.extensions else {}
    if "code" not in extensions:
        extensions["code"] = ErrorCode.INTERNAL_ERROR.value
    if "correlation_id" not in extensions:
        extensions["correlation_id"] = correlation_id or str(uuid.uuid4())

    formatted["extensions"] = extensions
    return formatted


def make_rest_error_body(
    code: str | ErrorCode,
    message: str,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Build a REST error response body (Req 7.10)."""
    if correlation_id is None:
        correlation_id = str(uuid.uuid4())
    code_str = code.value if isinstance(code, ErrorCode) else code
    return {
        "error": {
            "code": code_str,
            "message": message,
            "correlation_id": correlation_id,
        }
    }
