"""Property-based tests for GraphQL error format conformance (Task 12.3.3).

**Validates: Requirement 7.9**

Property 21: For any GraphQL error (validation error, internal error, etc.),
the formatted response SHALL contain a spec-compliant structure with message,
extensions (code + correlation_id), and optional locations/path.
"""

from __future__ import annotations

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from graphql import GraphQLError, SourceLocation

from app.graphql.errors import ErrorCode, format_graphql_error, make_graphql_error


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_error_with_locations(
    message: str,
    locations: list[SourceLocation] | None,
    path: list | None,
    extensions: dict | None = None,
) -> GraphQLError:
    """Create a GraphQLError with explicit locations/path.

    GraphQLError.__init__ does not accept a `locations` kwarg directly;
    we set the slot attribute after construction.
    """
    error = GraphQLError(message=message, path=path, extensions=extensions)
    if locations:
        error.locations = locations
    return error


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

error_messages = st.text(min_size=1, max_size=200)
correlation_ids = st.text(min_size=1, max_size=100)
error_codes = st.sampled_from(list(ErrorCode))

# Locations: list of (line, column) pairs
location_pair = st.builds(
    SourceLocation,
    line=st.integers(min_value=1, max_value=1000),
    column=st.integers(min_value=1, max_value=1000),
)
optional_locations = st.one_of(st.none(), st.lists(location_pair, min_size=1, max_size=5))

# Path: list of strings and ints
path_segment = st.one_of(
    st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N"))),
    st.integers(min_value=0, max_value=100),
)
optional_path = st.one_of(st.none(), st.lists(path_segment, min_size=1, max_size=5))


# ---------------------------------------------------------------------------
# Property 21 — Error format structure (Req 7.9)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    message=error_messages,
    code=error_codes,
    correlation_id=correlation_ids,
    locations=optional_locations,
    path=optional_path,
)
def test_format_graphql_error_structure(
    message: str,
    code: ErrorCode,
    correlation_id: str,
    locations: list[SourceLocation] | None,
    path: list | None,
) -> None:
    """Feature: tropcare, Property 21: Format d'erreur GraphQL conforme à la spécification

    **Validates: Requirements 7.9**

    For any error message, code, and optional locations/path,
    format_graphql_error must produce a dict with:
    - 'message' key (string)
    - 'extensions' key (dict) containing 'code' (string) and 'correlation_id' (string)
    - Optional 'locations' key (list of {line, column} dicts) if locations are present
    - Optional 'path' key (list) if path is present
    """
    error = _make_error_with_locations(
        message=message,
        locations=locations,
        path=path,
        extensions={"code": code.value, "correlation_id": correlation_id},
    )
    result = format_graphql_error(error, correlation_id)

    # Must have 'message'
    assert "message" in result
    assert isinstance(result["message"], str)
    assert result["message"] == message

    # Must have 'extensions' with 'code' and 'correlation_id'
    assert "extensions" in result
    assert isinstance(result["extensions"], dict)
    assert "code" in result["extensions"]
    assert isinstance(result["extensions"]["code"], str)
    assert "correlation_id" in result["extensions"]
    assert isinstance(result["extensions"]["correlation_id"], str)

    # Locations present only if provided
    if locations:
        assert "locations" in result
        assert isinstance(result["locations"], list)
        for loc in result["locations"]:
            assert "line" in loc
            assert "column" in loc
    else:
        assert "locations" not in result

    # Path present only if provided
    if path:
        assert "path" in result
        assert isinstance(result["path"], list)
    else:
        assert "path" not in result


# ---------------------------------------------------------------------------
# Property 21 — Error code preservation (Req 7.9)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    message=error_messages,
    code=error_codes,
    correlation_id=correlation_ids,
)
def test_make_graphql_error_preserves_code(
    message: str,
    code: ErrorCode,
    correlation_id: str,
) -> None:
    """Feature: tropcare, Property 21: Format d'erreur GraphQL conforme à la spécification

    **Validates: Requirements 7.9**

    For any ErrorCode enum value, make_graphql_error must create a GraphQLError
    whose extensions contain the exact code string.
    """
    error = make_graphql_error(message, code, correlation_id)

    assert isinstance(error, GraphQLError)
    assert error.extensions is not None
    assert error.extensions["code"] == code.value


# ---------------------------------------------------------------------------
# Property 21 — Correlation ID presence (Req 7.9)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    message=error_messages,
    code=error_codes,
)
def test_formatted_error_has_nonempty_correlation_id(
    message: str,
    code: ErrorCode,
) -> None:
    """Feature: tropcare, Property 21: Format d'erreur GraphQL conforme à la spécification

    **Validates: Requirements 7.9**

    For any formatted error, the extensions.correlation_id must be a non-empty string.
    """
    error = make_graphql_error(message, code)
    result = format_graphql_error(error)

    assert "extensions" in result
    cid = result["extensions"]["correlation_id"]
    assert isinstance(cid, str)
    assert len(cid) > 0


# ---------------------------------------------------------------------------
# Property 21 — Default code assignment (Req 7.9)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(message=error_messages)
def test_default_code_for_error_without_extensions(message: str) -> None:
    """Feature: tropcare, Property 21: Format d'erreur GraphQL conforme à la spécification

    **Validates: Requirements 7.9**

    For any GraphQLError without extensions, format_graphql_error must assign
    GEN_001 (INTERNAL_ERROR) as the default code.
    """
    error = GraphQLError(message=message)
    result = format_graphql_error(error)

    assert result["extensions"]["code"] == ErrorCode.INTERNAL_ERROR.value


# ---------------------------------------------------------------------------
# Property 21 — All ErrorCode values produce valid errors (Req 7.9)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    code=error_codes,
    message=error_messages,
)
def test_all_error_codes_produce_valid_structure(
    code: ErrorCode,
    message: str,
) -> None:
    """Feature: tropcare, Property 21: Format d'erreur GraphQL conforme à la spécification

    **Validates: Requirements 7.9**

    For every value in the ErrorCode enum, make_graphql_error and
    format_graphql_error must produce valid, spec-compliant error structures.
    """
    error = make_graphql_error(message, code)
    result = format_graphql_error(error)

    # Structure checks
    assert "message" in result
    assert isinstance(result["message"], str)
    assert result["message"] == message

    assert "extensions" in result
    ext = result["extensions"]
    assert isinstance(ext, dict)
    assert ext["code"] == code.value
    assert isinstance(ext["correlation_id"], str)
    assert len(ext["correlation_id"]) > 0
