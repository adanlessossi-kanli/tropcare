"""Property-based tests for RAG similarity threshold filtering (Task 9.3.1).

Uses Hypothesis to validate that the RAG search function correctly filters
results by similarity threshold and returns proper metadata.
"""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.knowledge.service import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE,
    KnowledgeBaseError,
    KnowledgeBaseService,
    KB_001_INVALID_FORMAT,
    KB_002_FILE_TOO_LARGE,
)
from app.rag.service import RAGFragment, search


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Similarity threshold in the configurable range [0.5, 0.95]
threshold_st = st.floats(min_value=0.5, max_value=0.95, allow_nan=False)

# A single OpenSearch hit with a known score and metadata
_categories = ["directives", "formulaire", "ram", "oms", "came"]
_sources = ["OMS", "CAME", "RAM_Togo", "MinSante"]


def _hit_strategy():
    """Strategy that produces a single OpenSearch-style hit dict."""
    return st.fixed_dictionaries(
        {
            "score": st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
            "document_id": st.uuids().map(str),
            "chunk_id": st.text(min_size=5, max_size=30, alphabet="abcdefghijklmnopqrstuvwxyz0123456789_"),
            "content": st.text(min_size=1, max_size=200),
            "source": st.sampled_from(_sources),
            "date_publication": st.dates().map(str),
            "categorie": st.sampled_from(_categories),
            "document_name": st.text(min_size=3, max_size=50, alphabet="abcdefghijklmnopqrstuvwxyz0123456789_.").map(
                lambda s: s + ".pdf"
            ),
        }
    )


def _hits_strategy():
    """Strategy that produces a list of OpenSearch hits."""
    return st.lists(_hit_strategy(), min_size=0, max_size=15)


def _build_opensearch_response(hits: list[dict]) -> dict:
    """Convert our simplified hit dicts into an OpenSearch response shape."""
    os_hits = []
    for h in hits:
        os_hits.append(
            {
                "_score": h["score"],
                "_source": {
                    "document_id": h["document_id"],
                    "chunk_id": h["chunk_id"],
                    "content": h["content"],
                    "metadata": {
                        "source": h["source"],
                        "publication_date": h["date_publication"],
                        "category": h["categorie"],
                        "document_name": h["document_name"],
                    },
                },
            }
        )
    return {"hits": {"hits": os_hits}}


def _make_mock_client(hits: list[dict]) -> MagicMock:
    """Create a mock OpenSearch client that returns the given hits."""
    client = MagicMock()
    client.indices.exists.return_value = True
    client.search.return_value = _build_opensearch_response(hits)
    return client


# ---------------------------------------------------------------------------
# Property 14: RAG similarity threshold filtering
# **Validates: Requirements 4.2, 4.3**
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    threshold=threshold_st,
    hits=_hits_strategy(),
)
def test_property_14_rag_similarity_threshold_filtering(
    threshold: float,
    hits: list[dict],
):
    """Property 14 — RAG similarity threshold filtering.

    **Validates: Requirements 4.2, 4.3**

    For any similarity threshold T in [0.5, 0.95] and any set of search
    results, the RAG search function MUST:
    1. Only return fragments whose similarity score >= T
    2. Return fragments with metadata (source, date_publication, categorie,
       document_name) and similarity score
    3. When threshold is higher, fewer or equal results should be returned
       compared to a lower threshold on the same data (monotonicity)
    """
    mock_client = _make_mock_client(hits)

    with patch("app.rag.service.get_settings") as mock_settings:
        fake = MagicMock()
        fake.SEUIL_SIMILARITE = 0.75
        fake.EMBEDDING_MODEL = "text-embedding-3-small"
        mock_settings.return_value = fake

        fragments = search(
            query="test query",
            similarity_threshold=threshold,
            client=mock_client,
        )

    # --- Sub-property 1: All returned fragments have score >= threshold ---
    for frag in fragments:
        assert frag.score >= threshold, (
            f"Fragment score {frag.score} is below threshold {threshold}"
        )

    # --- Sub-property 1b: Every hit above threshold IS returned ---
    expected_count = sum(1 for h in hits if h["score"] >= threshold)
    assert len(fragments) == expected_count, (
        f"Expected {expected_count} fragments above threshold {threshold}, "
        f"got {len(fragments)}"
    )

    # --- Sub-property 2: Fragments carry metadata fields ---
    for frag in fragments:
        assert isinstance(frag, RAGFragment)
        assert isinstance(frag.document_id, str)
        assert isinstance(frag.chunk_id, str)
        assert isinstance(frag.content, str)
        assert isinstance(frag.score, float)
        # Metadata fields required by Exigence 4.3
        assert isinstance(frag.source, str)
        assert frag.date_publication is not None
        assert isinstance(frag.categorie, str)
        assert isinstance(frag.document_name, str)

    # --- Sub-property 3: Monotonicity — higher threshold ⇒ ≤ results ---
    # Pick a second threshold that is strictly higher
    higher_threshold = min(threshold + 0.1, 0.95)
    if higher_threshold > threshold:
        mock_client_2 = _make_mock_client(hits)

        with patch("app.rag.service.get_settings") as mock_settings2:
            fake2 = MagicMock()
            fake2.SEUIL_SIMILARITE = 0.75
            fake2.EMBEDDING_MODEL = "text-embedding-3-small"
            mock_settings2.return_value = fake2

            fragments_higher = search(
                query="test query",
                similarity_threshold=higher_threshold,
                client=mock_client_2,
            )

        assert len(fragments_higher) <= len(fragments), (
            f"Higher threshold {higher_threshold} returned {len(fragments_higher)} "
            f"fragments, but lower threshold {threshold} returned only "
            f"{len(fragments)}. Monotonicity violated."
        )

        # Every fragment from the higher-threshold search must also appear
        # in the lower-threshold search (subset relationship)
        higher_ids = {f.chunk_id for f in fragments_higher}
        lower_ids = {f.chunk_id for f in fragments}
        assert higher_ids <= lower_ids, (
            "Fragments from higher threshold are not a subset of lower threshold results"
        )


# ---------------------------------------------------------------------------
# Strategies for Property 15
# ---------------------------------------------------------------------------

# Valid extensions accepted by the knowledge base
_valid_extensions = list(ALLOWED_EXTENSIONS.keys())  # [".pdf", ".docx", ".txt", ".xlsx", ".xls"]

# A sample of invalid extensions
_invalid_extensions = [
    ".exe", ".bat", ".sh", ".py", ".js", ".html", ".css", ".jpg", ".png",
    ".gif", ".mp3", ".mp4", ".zip", ".rar", ".tar", ".gz", ".csv", ".json",
    ".xml", ".yaml", ".md", ".rtf", ".pptx", ".odt", ".bmp", ".svg",
]

# Base filename strategy (no extension)
_basename_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz0123456789_-")),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip() and not s.startswith("."))

# Extension strategies
_valid_ext_st = st.sampled_from(_valid_extensions)
_invalid_ext_st = st.sampled_from(_invalid_extensions)
_any_ext_st = st.one_of(_valid_ext_st, _invalid_ext_st)

# File size strategies
# Sizes within the 50 MB limit (including exactly 50 MB)
_valid_size_st = st.integers(min_value=1, max_value=MAX_FILE_SIZE)
# Sizes exceeding the 50 MB limit
_oversized_st = st.integers(min_value=MAX_FILE_SIZE + 1, max_value=MAX_FILE_SIZE + 10 * 1024 * 1024)
# Any size
_any_size_st = st.one_of(_valid_size_st, _oversized_st)


def _run_async_test(coro):
    """Run an async coroutine in a new event loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Property 15: Document format and size validation
# **Validates: Requirements 4.6, 4.7**
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    basename=_basename_st,
    ext=_any_ext_st,
    file_size=_any_size_st,
)
def test_property_15_document_format_and_size_validation(
    basename: str,
    ext: str,
    file_size: int,
):
    """Property 15 — Document format and size validation.

    **Validates: Requirements 4.6, 4.7**

    For any file with any extension and any size:
    1. The knowledge base service MUST accept only files with extensions
       .pdf, .docx, .txt, .xlsx, .xls
    2. The knowledge base service MUST reject files with any other extension
       with error code KB_001
    3. The knowledge base service MUST reject files larger than 50 MB
       (50 * 1024 * 1024 bytes) with error code KB_002
    4. The knowledge base service MUST accept files of exactly 50 MB or smaller
    """
    filename = f"{basename}{ext}"
    is_valid_ext = ext in ALLOWED_EXTENSIONS
    is_valid_size = file_size <= MAX_FILE_SIZE

    # Build a fake file content of the requested size.
    # We use a small bytes object and mock len() behavior via the service.
    # Actually, the service checks len(file_content), so we need real bytes.
    # For large sizes, we create a small buffer and patch the len check.
    # Better approach: create real bytes for small sizes, mock for large.
    # Since file_content is just bytes and the service does len(file_content),
    # we'll create a small sentinel and patch the validation path.

    # We'll use a small content and override its apparent size via a wrapper.
    small_content = b"x" * min(file_size, 1024)

    service = KnowledgeBaseService()
    admin_id = uuid.uuid4()

    async def _test():
        mock_db = AsyncMock()

        if not is_valid_ext:
            # --- Sub-property 2: Invalid extension → KB_001 ---
            with pytest.raises(KnowledgeBaseError) as exc_info:
                await service.upload_document(
                    mock_db,
                    file_content=small_content,
                    filename=filename,
                    categorie="test",
                    admin_id=admin_id,
                )
            assert exc_info.value.code == KB_001_INVALID_FORMAT, (
                f"Expected error code {KB_001_INVALID_FORMAT} for extension '{ext}', "
                f"got '{exc_info.value.code}'"
            )
            return

        # Extension is valid — now test size validation.
        # We need to provide content of the exact requested size.
        # For efficiency, create a bytearray-like object with correct len.
        class FakeContent(bytes):
            """bytes subclass that reports a custom length."""
            def __new__(cls, real_bytes, fake_len):
                obj = super().__new__(cls, real_bytes)
                obj._fake_len = fake_len
                return obj

            def __len__(self):
                return self._fake_len

        fake_content = FakeContent(small_content, file_size)

        if not is_valid_size:
            # --- Sub-property 3: Oversized file → KB_002 ---
            with pytest.raises(KnowledgeBaseError) as exc_info:
                await service.upload_document(
                    mock_db,
                    file_content=fake_content,
                    filename=filename,
                    categorie="test",
                    admin_id=admin_id,
                )
            assert exc_info.value.code == KB_002_FILE_TOO_LARGE, (
                f"Expected error code {KB_002_FILE_TOO_LARGE} for size {file_size}, "
                f"got '{exc_info.value.code}'"
            )
            return

        # --- Sub-property 1 & 4: Valid extension + valid size → accepted ---
        # Mock S3 and RAG indexation to avoid external dependencies
        with patch("app.knowledge.service._get_s3_client") as mock_s3_factory, \
             patch("app.knowledge.service.rag_service.index_document") as mock_index:
            mock_s3 = MagicMock()
            mock_s3_factory.return_value = mock_s3

            with patch("app.knowledge.service.get_settings") as mock_settings:
                fake_settings = MagicMock()
                fake_settings.S3_BUCKET = "test-bucket"
                fake_settings.S3_ENDPOINT_URL = "http://localhost:4566"
                mock_settings.return_value = fake_settings

                # Mock text extraction to avoid needing real file content
                with patch("app.knowledge.service._EXTRACTORS") as mock_extractors:
                    mock_extractor = MagicMock(return_value="Extracted text content")
                    mock_extractors.__getitem__ = MagicMock(return_value=mock_extractor)

                    doc = await service.upload_document(
                        mock_db,
                        file_content=fake_content,
                        filename=filename,
                        categorie="test",
                        admin_id=admin_id,
                    )

                    # Verify the document was created successfully
                    assert doc is not None
                    assert doc.nom_fichier == filename
                    assert doc.taille_octets == file_size
                    assert doc.charge_par == admin_id

                    # Verify S3 was called
                    mock_s3.put_object.assert_called_once()

                    # Verify RAG indexation was triggered
                    mock_index.assert_called_once()

    _run_async_test(_test())
