"""OpenSearch indexing module for the RAG pipeline.

Manages the ``tropcare-knowledge`` k-NN index: creation, document chunk
indexing, and deletion by document_id.
"""

from __future__ import annotations

import logging
from typing import Any

from opensearchpy import OpenSearch

from app.config import get_settings

logger = logging.getLogger(__name__)

INDEX_NAME = "tropcare-knowledge"

# ---------------------------------------------------------------------------
# Index mapping & settings (from design doc)
# ---------------------------------------------------------------------------

_INDEX_BODY: dict[str, Any] = {
    "mappings": {
        "properties": {
            "document_id": {"type": "keyword"},
            "chunk_id": {"type": "keyword"},
            "content": {"type": "text", "analyzer": "french"},
            "embedding": {
                "type": "knn_vector",
                "dimension": 1536,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "nmslib",
                    "parameters": {
                        "ef_construction": 256,
                        "m": 16,
                    },
                },
            },
            "metadata": {
                "properties": {
                    "source": {"type": "keyword"},
                    "category": {"type": "keyword"},
                    "publication_date": {"type": "date"},
                    "document_name": {"type": "text"},
                },
            },
        },
    },
    "settings": {
        "index": {
            "knn": True,
            "knn.algo_param.ef_search": 256,
            "number_of_shards": 1,
            "number_of_replicas": 0,
        },
    },
}


# ---------------------------------------------------------------------------
# Client helper
# ---------------------------------------------------------------------------

def _get_client() -> OpenSearch:
    """Return an OpenSearch client configured from application settings."""
    settings = get_settings()
    url = settings.OPENSEARCH_URL
    return OpenSearch(
        hosts=[url],
        use_ssl=url.startswith("https"),
        verify_certs=False,
    )


# ---------------------------------------------------------------------------
# Index lifecycle
# ---------------------------------------------------------------------------

def ensure_index(client: OpenSearch | None = None) -> None:
    """Create the k-NN index if it does not already exist (idempotent)."""
    if client is None:
        client = _get_client()
    if not client.indices.exists(index=INDEX_NAME):
        client.indices.create(index=INDEX_NAME, body=_INDEX_BODY)
        logger.info("Created OpenSearch index '%s'", INDEX_NAME)
    else:
        logger.debug("OpenSearch index '%s' already exists", INDEX_NAME)


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------

def index_chunks(
    chunks: list[dict[str, Any]],
    client: OpenSearch | None = None,
) -> None:
    """Index a list of chunk documents into OpenSearch.

    Each element in *chunks* must be a dict with at least:
    - ``document_id``
    - ``chunk_id``
    - ``content``
    - ``embedding`` (list[float])
    - ``metadata`` (dict)
    """
    if client is None:
        client = _get_client()
    ensure_index(client)

    for chunk in chunks:
        doc_id = chunk["chunk_id"]
        client.index(
            index=INDEX_NAME,
            id=doc_id,
            body=chunk,
        )
    logger.info("Indexed %d chunks into '%s'", len(chunks), INDEX_NAME)


# ---------------------------------------------------------------------------
# Deletion
# ---------------------------------------------------------------------------

def delete_document_chunks(
    document_id: str,
    client: OpenSearch | None = None,
) -> int:
    """Delete all chunks belonging to *document_id*. Returns deleted count."""
    if client is None:
        client = _get_client()

    if not client.indices.exists(index=INDEX_NAME):
        return 0

    body = {
        "query": {
            "term": {
                "document_id": document_id,
            },
        },
    }
    resp = client.delete_by_query(index=INDEX_NAME, body=body)
    deleted = resp.get("deleted", 0)
    logger.info(
        "Deleted %d chunks for document_id='%s' from '%s'",
        deleted,
        document_id,
        INDEX_NAME,
    )
    return deleted
