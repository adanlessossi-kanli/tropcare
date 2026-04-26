"""Property-based tests for GraphQL depth and complexity limiting (Task 12.3.2).

**Validates: Requirements 7.5, 7.6**

Property 20: For any GraphQL query whose nesting depth exceeds 10 levels or
whose complexity exceeds the configured threshold, the Backend SHALL reject
the query with an explicit error message.
"""

from __future__ import annotations

from graphql import parse as gql_parse

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.graphql.extensions import compute_query_depth, compute_query_complexity


# ---------------------------------------------------------------------------
# Strategies — GraphQL query string builders
# ---------------------------------------------------------------------------


def _build_nested_query(depth: int) -> str:
    """Build a GraphQL query string whose computed depth equals `depth`.

    compute_query_depth counts each FieldNode level starting at 1 for the
    outermost field.  So depth=1 → ``{ f0 }``, depth=2 → ``{ f0 { f1 } }``,
    depth=N → N nested FieldNodes.
    """
    if depth <= 0:
        return "{ __typename }"
    # Build from inside out: innermost field is at the target depth
    result = f"f{depth - 1}"
    for i in range(depth - 2, -1, -1):
        result = f"f{i} {{ {result} }}"
    return f"{{ {result} }}"


def _build_flat_query(num_fields: int) -> str:
    """Build a GraphQL query with `num_fields` sibling fields (depth=1)."""
    if num_fields <= 0:
        return "{ __typename }"
    fields = " ".join(f"f{i}" for i in range(num_fields))
    return f"{{ root {{ {fields} }} }}"


def _build_wide_nested_query(breadth: int, depth: int) -> str:
    """Build a query with `breadth` top-level fields each nested to `depth`.

    Total field count ≈ breadth * depth (each branch is a chain).
    """
    if breadth <= 0 or depth <= 0:
        return "{ __typename }"
    branches = []
    for b in range(breadth):
        inner = "leaf"
        for d in range(depth - 1, 0, -1):
            inner = f"d{d} {{ {inner} }}"
        branches.append(f"b{b} {{ {inner} }}")
    return "{ " + " ".join(branches) + " }"


# ---------------------------------------------------------------------------
# Property 20 — Depth limiting (Req 7.5)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(depth=st.integers(min_value=11, max_value=25))
def test_depth_exceeding_limit_detected(depth: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.5**

    For any query with depth > 10, compute_query_depth must return a value > 10.
    """
    query_str = _build_nested_query(depth)
    doc = gql_parse(query_str)
    computed = compute_query_depth(doc)
    assert computed > 10, f"Expected depth > 10 for {depth}-level query, got {computed}"


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(depth=st.integers(min_value=1, max_value=10))
def test_depth_within_limit_accepted(depth: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.5**

    For any query with depth ≤ 10, compute_query_depth must return a value ≤ 10.
    """
    query_str = _build_nested_query(depth)
    doc = gql_parse(query_str)
    computed = compute_query_depth(doc)
    assert computed <= 10, f"Expected depth ≤ 10 for {depth}-level query, got {computed}"


# ---------------------------------------------------------------------------
# Property 20 — Complexity limiting (Req 7.6)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(num_fields=st.integers(min_value=101, max_value=300))
def test_complexity_exceeding_limit_detected(num_fields: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.6**

    For any query with more than 100 field selections, compute_query_complexity
    must return a value > 100.
    """
    query_str = _build_flat_query(num_fields)
    doc = gql_parse(query_str)
    computed = compute_query_complexity(doc)
    # num_fields leaf fields + 1 root field = num_fields + 1
    assert computed > 100, (
        f"Expected complexity > 100 for {num_fields}-field query, got {computed}"
    )


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(num_fields=st.integers(min_value=1, max_value=50))
def test_complexity_within_limit_accepted(num_fields: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.6**

    For any query with ≤ 50 fields (well under 100), compute_query_complexity
    must return a value ≤ 100.
    """
    query_str = _build_flat_query(num_fields)
    doc = gql_parse(query_str)
    computed = compute_query_complexity(doc)
    # num_fields + 1 (root) ≤ 51, well under 100
    assert computed <= 100, (
        f"Expected complexity ≤ 100 for {num_fields}-field query, got {computed}"
    )


# ---------------------------------------------------------------------------
# Property 20 — Depth always non-negative
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(depth=st.integers(min_value=0, max_value=20))
def test_depth_always_non_negative(depth: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.5**

    For any valid GraphQL document, compute_query_depth returns a non-negative integer.
    """
    query_str = _build_nested_query(depth)
    doc = gql_parse(query_str)
    computed = compute_query_depth(doc)
    assert isinstance(computed, int)
    assert computed >= 0, f"Depth must be non-negative, got {computed}"


# ---------------------------------------------------------------------------
# Property 20 — Complexity always non-negative
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(num_fields=st.integers(min_value=0, max_value=100))
def test_complexity_always_non_negative(num_fields: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.6**

    For any valid GraphQL document, compute_query_complexity returns a non-negative integer.
    """
    query_str = _build_flat_query(num_fields)
    doc = gql_parse(query_str)
    computed = compute_query_complexity(doc)
    assert isinstance(computed, int)
    assert computed >= 0, f"Complexity must be non-negative, got {computed}"


# ---------------------------------------------------------------------------
# Property 20 — Depth monotonicity
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(depth=st.integers(min_value=1, max_value=20))
def test_depth_monotonicity(depth: int) -> None:
    """Feature: tropcare, Property 20: Limitation de profondeur et complexité GraphQL

    **Validates: Requirements 7.5**

    Adding a level of nesting to a query must increase or maintain its depth.
    """
    query_base = _build_nested_query(depth)
    query_deeper = _build_nested_query(depth + 1)
    doc_base = gql_parse(query_base)
    doc_deeper = gql_parse(query_deeper)
    depth_base = compute_query_depth(doc_base)
    depth_deeper = compute_query_depth(doc_deeper)
    assert depth_deeper >= depth_base, (
        f"Depth should be monotonic: depth({depth})={depth_base}, "
        f"depth({depth + 1})={depth_deeper}"
    )
