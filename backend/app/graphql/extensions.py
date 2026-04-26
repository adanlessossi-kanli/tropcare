"""Strawberry GraphQL extensions for query depth and complexity limiting.

- Depth limiting: max 10 levels (Req 7.5, error code GEN_002)
- Complexity limiting: max 100 points, configurable (Req 7.6, error code GEN_003)
"""

from __future__ import annotations

import logging
from typing import Any

from graphql import (
    DocumentNode,
    FieldNode,
    FragmentSpreadNode,
    InlineFragmentNode,
    OperationDefinitionNode,
)

logger = logging.getLogger(__name__)

DEFAULT_MAX_DEPTH = 10
DEFAULT_MAX_COMPLEXITY = 100


def _compute_depth(
    node: FieldNode | InlineFragmentNode | FragmentSpreadNode,
    fragments: dict[str, Any],
    current_depth: int = 1,
) -> int:
    """Recursively compute the depth of a selection set."""
    if not getattr(node, "selection_set", None) or not node.selection_set:
        return current_depth

    max_depth = current_depth
    for selection in node.selection_set.selections:
        if isinstance(selection, FieldNode):
            child_depth = _compute_depth(selection, fragments, current_depth + 1)
            max_depth = max(max_depth, child_depth)
        elif isinstance(selection, InlineFragmentNode):
            child_depth = _compute_depth(selection, fragments, current_depth)
            max_depth = max(max_depth, child_depth)
        elif isinstance(selection, FragmentSpreadNode):
            fragment = fragments.get(selection.name.value)
            if fragment:
                child_depth = _compute_depth(fragment, fragments, current_depth)
                max_depth = max(max_depth, child_depth)

    return max_depth


def compute_query_depth(document: DocumentNode) -> int:
    """Compute the maximum depth of all operations in a GraphQL document."""
    fragments = {
        defn.name.value: defn
        for defn in document.definitions
        if hasattr(defn, "name") and defn.name and hasattr(defn, "selection_set")
        and not isinstance(defn, OperationDefinitionNode)
    }

    max_depth = 0
    for defn in document.definitions:
        if isinstance(defn, OperationDefinitionNode) and defn.selection_set:
            for selection in defn.selection_set.selections:
                if isinstance(selection, (FieldNode, InlineFragmentNode, FragmentSpreadNode)):
                    depth = _compute_depth(selection, fragments)
                    max_depth = max(max_depth, depth)

    return max_depth


def _count_fields(
    node: FieldNode | InlineFragmentNode | FragmentSpreadNode,
    fragments: dict[str, Any],
) -> int:
    """Count total field selections (complexity points) in a node."""
    count = 0
    if isinstance(node, FieldNode):
        count = 1

    if getattr(node, "selection_set", None) and node.selection_set:
        for selection in node.selection_set.selections:
            if isinstance(selection, FieldNode):
                count += _count_fields(selection, fragments)
            elif isinstance(selection, InlineFragmentNode):
                count += _count_fields(selection, fragments)
            elif isinstance(selection, FragmentSpreadNode):
                fragment = fragments.get(selection.name.value)
                if fragment:
                    count += _count_fields(fragment, fragments)

    return count


def compute_query_complexity(document: DocumentNode) -> int:
    """Compute the complexity (total field count) of a GraphQL document."""
    fragments = {
        defn.name.value: defn
        for defn in document.definitions
        if hasattr(defn, "name") and defn.name and hasattr(defn, "selection_set")
        and not isinstance(defn, OperationDefinitionNode)
    }

    total = 0
    for defn in document.definitions:
        if isinstance(defn, OperationDefinitionNode) and defn.selection_set:
            for selection in defn.selection_set.selections:
                if isinstance(selection, (FieldNode, InlineFragmentNode, FragmentSpreadNode)):
                    total += _count_fields(selection, fragments)

    return total
