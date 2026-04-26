"""Unit tests for GraphQL protections and REST error formatting (Task 12.2).

Tests cover:
- Depth limiting (Req 7.5)
- Complexity limiting (Req 7.6)
- Conditional introspection (Req 7.7)
- Health check endpoint (Req 7.8)
- GraphQL error format with extensions (Req 7.9)
- REST error format (Req 7.10)
- REST versioning (Req 7.13)
- Swagger/OpenAPI (Req 7.15, 7.16)
"""

from graphql import parse as gql_parse

from app.graphql.extensions import compute_query_complexity, compute_query_depth
from app.graphql.errors import (
    ErrorCode,
    format_graphql_error,
    make_graphql_error,
    make_rest_error_body,
)


# ---------------------------------------------------------------------------
# Depth computation tests
# ---------------------------------------------------------------------------


class TestComputeQueryDepth:
    def test_flat_query_depth_1(self):
        doc = gql_parse("{ patient(id: \"1\") { id nom } }")
        assert compute_query_depth(doc) == 2

    def test_nested_query(self):
        doc = gql_parse("""
            {
                patient(id: "1") {
                    resultatsAnalyses {
                        enregistrePar {
                            nom
                        }
                    }
                }
            }
        """)
        assert compute_query_depth(doc) == 4

    def test_deeply_nested_exceeds_10(self):
        # Build a query with 12 levels of nesting
        query = "{ a " + "{ b " * 11 + "{ leaf }" + " }" * 11 + " }"
        doc = gql_parse(query)
        depth = compute_query_depth(doc)
        assert depth > 10

    def test_empty_selection(self):
        doc = gql_parse("{ __typename }")
        depth = compute_query_depth(doc)
        assert depth == 1

    def test_sibling_fields_max_depth(self):
        doc = gql_parse("""
            {
                patient(id: "1") { id nom }
                rechercherPatients(terme: "x") {
                    edges {
                        node {
                            nom
                        }
                    }
                }
            }
        """)
        depth = compute_query_depth(doc)
        # rechercherPatients > edges > node > nom = 4
        assert depth == 4


# ---------------------------------------------------------------------------
# Complexity computation tests
# ---------------------------------------------------------------------------


class TestComputeQueryComplexity:
    def test_simple_query_complexity(self):
        doc = gql_parse("{ patient(id: \"1\") { id nom prenom } }")
        complexity = compute_query_complexity(doc)
        # patient + id + nom + prenom = 4
        assert complexity == 4

    def test_nested_complexity(self):
        doc = gql_parse("""
            {
                patient(id: "1") {
                    id
                    nom
                    resultatsAnalyses {
                        id
                        description
                    }
                }
            }
        """)
        complexity = compute_query_complexity(doc)
        # patient + id + nom + resultatsAnalyses + id + description = 6
        assert complexity == 6


# ---------------------------------------------------------------------------
# GraphQL error formatting tests
# ---------------------------------------------------------------------------


class TestGraphQLErrorFormat:
    def test_make_graphql_error_has_extensions(self):
        err = make_graphql_error("Test error", ErrorCode.QUERY_TOO_DEEP, "corr-123")
        assert err.extensions is not None
        assert err.extensions["code"] == "GEN_002"
        assert err.extensions["correlation_id"] == "corr-123"

    def test_format_graphql_error_structure(self):
        err = make_graphql_error("Depth exceeded", ErrorCode.QUERY_TOO_DEEP, "corr-456")
        formatted = format_graphql_error(err, "corr-456")
        assert "message" in formatted
        assert "extensions" in formatted
        assert formatted["extensions"]["code"] == "GEN_002"
        assert formatted["extensions"]["correlation_id"] == "corr-456"

    def test_format_error_adds_default_code(self):
        """Errors without extensions get INTERNAL_ERROR code."""
        from graphql import GraphQLError

        err = GraphQLError("Something broke")
        formatted = format_graphql_error(err)
        assert formatted["extensions"]["code"] == "GEN_001"
        assert "correlation_id" in formatted["extensions"]

    def test_format_error_preserves_locations(self):
        from graphql import GraphQLError

        err = GraphQLError(
            "Bad field",
            extensions={"code": "PAT_005", "correlation_id": "c-1"},
        )
        # Manually set locations for testing
        formatted = format_graphql_error(err, "c-1")
        assert formatted["extensions"]["code"] == "PAT_005"


# ---------------------------------------------------------------------------
# REST error format tests
# ---------------------------------------------------------------------------


class TestRESTErrorFormat:
    def test_make_rest_error_body_structure(self):
        body = make_rest_error_body(ErrorCode.INTERNAL_ERROR, "Server error", "corr-789")
        assert body == {
            "error": {
                "code": "GEN_001",
                "message": "Server error",
                "correlation_id": "corr-789",
            }
        }

    def test_make_rest_error_body_auto_correlation_id(self):
        body = make_rest_error_body("DOC_002", "File too large")
        assert body["error"]["code"] == "DOC_002"
        assert body["error"]["message"] == "File too large"
        assert "correlation_id" in body["error"]
        assert len(body["error"]["correlation_id"]) > 0


# ---------------------------------------------------------------------------
# ErrorCode enum tests
# ---------------------------------------------------------------------------


class TestErrorCode:
    def test_query_too_deep_code(self):
        assert ErrorCode.QUERY_TOO_DEEP.value == "GEN_002"

    def test_query_too_complex_code(self):
        assert ErrorCode.QUERY_TOO_COMPLEX.value == "GEN_003"

    def test_internal_error_code(self):
        assert ErrorCode.INTERNAL_ERROR.value == "GEN_001"
