"""Strawberry GraphQL schema assembly for TropCare.

Code-first approach: Python types are the source of truth (Req 7.1).
All responses serialized as JSON (Req 7.11).
Subscriptions emit pipeline progression events (Req 7.3).
Depth limiting: max 10 levels (Req 7.5).
Complexity limiting: max 100 points, configurable (Req 7.6).
Conditional introspection: enabled in dev, disabled in prod (Req 7.7).
"""

import logging
from typing import Any

import strawberry
from graphql import DocumentNode, GraphQLError
from strawberry.extensions import DisableIntrospection

from app.config import get_settings
from app.graphql.errors import ErrorCode, format_graphql_error, make_graphql_error
from app.graphql.extensions import (
    DEFAULT_MAX_COMPLEXITY,
    DEFAULT_MAX_DEPTH,
    compute_query_complexity,
    compute_query_depth,
)
from app.graphql.mutations import Mutation
from app.graphql.queries import Query
from app.graphql.subscriptions import Subscription

logger = logging.getLogger(__name__)

settings = get_settings()


def _get_max_complexity() -> int:
    """Return the configured max complexity (default 100)."""
    return int(getattr(settings, "GRAPHQL_MAX_COMPLEXITY", DEFAULT_MAX_COMPLEXITY))


def _get_max_depth() -> int:
    """Return the configured max depth (default 10)."""
    return int(getattr(settings, "GRAPHQL_MAX_DEPTH", DEFAULT_MAX_DEPTH))


class DepthAndComplexityExtension(strawberry.extensions.SchemaExtension):
    """Reject queries exceeding depth or complexity limits."""

    def on_operation(self) -> Any:
        """Check depth and complexity before execution."""
        execution_context = self.execution_context
        document: DocumentNode | None = getattr(execution_context, "graphql_document", None)

        if document is not None:
            # Depth check (Req 7.5)
            max_depth = _get_max_depth()
            depth = compute_query_depth(document)
            if depth > max_depth:
                msg = (
                    f"La profondeur de la requête ({depth}) dépasse la limite "
                    f"maximale autorisée ({max_depth} niveaux)"
                )
                raise make_graphql_error(msg, ErrorCode.QUERY_TOO_DEEP)

            # Complexity check (Req 7.6)
            max_complexity = _get_max_complexity()
            complexity = compute_query_complexity(document)
            if complexity > max_complexity:
                msg = (
                    f"La complexité de la requête ({complexity} points) dépasse "
                    f"la limite maximale autorisée ({max_complexity} points)"
                )
                raise make_graphql_error(msg, ErrorCode.QUERY_TOO_COMPLEX)

        yield


def _custom_process_errors(
    errors: list[GraphQLError],
    response: Any = None,
) -> list[dict[str, Any]]:
    """Format GraphQL errors with extensions (code + correlation_id) per Req 7.9."""
    # Try to extract correlation_id from the execution context
    correlation_id = None
    if response and hasattr(response, "extensions"):
        correlation_id = (response.extensions or {}).get("correlation_id")

    formatted = []
    for error in errors:
        # Map PermissionError to proper error code
        original = error.original_error
        if original is not None and not error.extensions:
            if isinstance(original, PermissionError):
                error = GraphQLError(
                    message=str(original),
                    nodes=error.nodes,
                    source=error.source,
                    positions=error.positions,
                    path=error.path,
                    extensions={
                        "code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
                        "correlation_id": correlation_id or "",
                    },
                )
        formatted.append(format_graphql_error(error, correlation_id))

    return formatted


# Conditional introspection (Req 7.7)
_enable_introspection = settings.ENVIRONMENT == "development"

_extensions: list[type] = [DepthAndComplexityExtension]
if not _enable_introspection:
    _extensions.append(DisableIntrospection)

schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    subscription=Subscription,
    extensions=_extensions,
)
