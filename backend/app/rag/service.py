"""RAG service — embedding generation, k-NN search, document indexing.

Provides the core RAG operations consumed by the pipeline agents and the
knowledge-base management layer.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Optional

from opensearchpy import OpenSearch

from app.config import get_settings
from app.rag.chunker import chunk_document
from app.rag.indexer import (
    INDEX_NAME,
    _get_client,
    delete_document_chunks,
    index_chunks,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

EMBEDDING_DIM = 1536


@dataclass
class RAGFragment:
    """A single search result fragment returned by the RAG engine."""

    document_id: str
    chunk_id: str
    content: str
    score: float
    source: str
    date_publication: Optional[str]
    categorie: str
    document_name: str


# ---------------------------------------------------------------------------
# Embedding generation (stub / deterministic hash-based)
# ---------------------------------------------------------------------------


def generate_embedding(text: str) -> list[float]:
    """Generate a deterministic embedding vector from *text*.

    This is a **stub** implementation that derives a reproducible 1536-dim
    vector from the SHA-256 hash of the input text.  The actual LLM-based
    embedding integration will replace this in a later task.

    The model name is read from ``Settings.EMBEDDING_MODEL`` for future use
    but is not consumed by the stub.
    """
    settings = get_settings()
    _model = settings.EMBEDDING_MODEL  # noqa: F841 — reserved for real impl

    digest = hashlib.sha256(text.encode("utf-8")).digest()

    # Expand the 32-byte digest into EMBEDDING_DIM floats by cycling through
    # the digest bytes and converting pairs into floats in [-1, 1].
    embedding: list[float] = []
    for i in range(EMBEDDING_DIM):
        # Use two bytes from the cycling digest to produce a float
        b1 = digest[i % len(digest)]
        b2 = digest[(i + 1) % len(digest)]
        val = ((b1 << 8) | b2) / 65535.0 * 2.0 - 1.0  # map to [-1, 1]
        embedding.append(val)

    # Normalise to unit length so cosine similarity is meaningful.
    norm = sum(v * v for v in embedding) ** 0.5
    if norm > 0:
        embedding = [v / norm for v in embedding]

    return embedding


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def search(
    query: str,
    similarity_threshold: float | None = None,
    max_results: int = 10,
    client: OpenSearch | None = None,
) -> list[RAGFragment]:
    """Execute a k-NN search on OpenSearch and return matching fragments.

    Parameters
    ----------
    query:
        Natural-language query text.
    similarity_threshold:
        Minimum cosine similarity score.  Defaults to
        ``Settings.SEUIL_SIMILARITE`` (0.75).
    max_results:
        Maximum number of fragments to return (default 10).
    client:
        Optional pre-built OpenSearch client (useful for testing).
    """
    settings = get_settings()
    if similarity_threshold is None:
        similarity_threshold = settings.SEUIL_SIMILARITE

    if client is None:
        client = _get_client()

    if not client.indices.exists(index=INDEX_NAME):
        return []

    query_embedding = generate_embedding(query)

    body = {
        "size": max_results,
        "query": {
            "knn": {
                "embedding": {
                    "vector": query_embedding,
                    "k": max_results,
                },
            },
        },
    }

    resp = client.search(index=INDEX_NAME, body=body)

    fragments: list[RAGFragment] = []
    for hit in resp.get("hits", {}).get("hits", []):
        score = hit.get("_score", 0.0)
        if score < similarity_threshold:
            continue

        src = hit.get("_source", {})
        metadata = src.get("metadata", {})

        fragments.append(
            RAGFragment(
                document_id=src.get("document_id", ""),
                chunk_id=src.get("chunk_id", ""),
                content=src.get("content", ""),
                score=score,
                source=metadata.get("source", ""),
                date_publication=metadata.get("publication_date"),
                categorie=metadata.get("category", ""),
                document_name=metadata.get("document_name", ""),
            )
        )

    return fragments


# ---------------------------------------------------------------------------
# Document indexing
# ---------------------------------------------------------------------------


def index_document(
    document_id: str,
    content: str,
    metadata: dict,
    client: OpenSearch | None = None,
) -> None:
    """Chunk *content*, generate embeddings, and index into OpenSearch.

    Parameters
    ----------
    document_id:
        Unique identifier for the source document.
    content:
        Full text content of the document.
    metadata:
        Dict with optional keys: ``source``, ``date_publication``,
        ``categorie``, ``document_name``.
    client:
        Optional pre-built OpenSearch client.
    """
    if client is None:
        client = _get_client()

    chunks = chunk_document(
        content=content,
        document_id=document_id,
        source=metadata.get("source", ""),
        date_publication=metadata.get("date_publication"),
        categorie=metadata.get("categorie", ""),
    )

    if not chunks:
        logger.warning("No chunks produced for document_id='%s'", document_id)
        return

    os_docs: list[dict] = []
    for chunk in chunks:
        embedding = generate_embedding(chunk.content)
        chunk_id = f"{document_id}_chunk_{chunk.metadata.chunk_index}"
        os_docs.append(
            {
                "document_id": document_id,
                "chunk_id": chunk_id,
                "content": chunk.content,
                "embedding": embedding,
                "metadata": {
                    "source": chunk.metadata.source,
                    "category": chunk.metadata.categorie,
                    "publication_date": chunk.metadata.date_publication,
                    "document_name": metadata.get("document_name", ""),
                },
            }
        )

    index_chunks(os_docs, client=client)
    logger.info(
        "Indexed document_id='%s' — %d chunks", document_id, len(os_docs)
    )


# ---------------------------------------------------------------------------
# Document deletion
# ---------------------------------------------------------------------------


def delete_document(
    document_id: str,
    client: OpenSearch | None = None,
) -> None:
    """Remove all chunks for *document_id* from OpenSearch."""
    if client is None:
        client = _get_client()
    deleted = delete_document_chunks(document_id, client=client)
    logger.info(
        "Deleted document_id='%s' — %d chunks removed", document_id, deleted
    )
