"""Unit tests for the RAG document chunker."""

from __future__ import annotations

from app.rag.chunker import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    chunk_document,
    _tokenize,
)


# ---------------------------------------------------------------------------
# Basic behaviour
# ---------------------------------------------------------------------------


def test_empty_content_returns_no_chunks():
    assert chunk_document("", document_id="d1") == []
    assert chunk_document("   ", document_id="d1") == []


def test_single_short_paragraph():
    text = "Bonjour le monde"
    chunks = chunk_document(text, document_id="doc-1", source="test")
    assert len(chunks) == 1
    assert chunks[0].content == text
    assert chunks[0].metadata.document_id == "doc-1"
    assert chunks[0].metadata.chunk_index == 0
    assert chunks[0].metadata.source == "test"


def test_metadata_propagated():
    chunks = chunk_document(
        "Hello world",
        document_id="d42",
        source="OMS",
        date_publication="2024-01-15",
        categorie="directives",
    )
    meta = chunks[0].metadata
    assert meta.document_id == "d42"
    assert meta.source == "OMS"
    assert meta.date_publication == "2024-01-15"
    assert meta.categorie == "directives"


# ---------------------------------------------------------------------------
# Chunking with overlap
# ---------------------------------------------------------------------------


def test_long_document_produces_overlapping_chunks():
    # Create a document with exactly 1024 tokens
    tokens = [f"word{i}" for i in range(1024)]
    text = " ".join(tokens)

    chunks = chunk_document(text, document_id="long")

    # With 512 chunk size and 64 overlap, step = 448
    # Chunks: [0:512], [448:960], [896:1024]
    assert len(chunks) == 3

    # Verify overlap: last 64 tokens of chunk 0 == first 64 tokens of chunk 1
    c0_tokens = _tokenize(chunks[0].content)
    c1_tokens = _tokenize(chunks[1].content)
    assert c0_tokens[-CHUNK_OVERLAP:] == c1_tokens[:CHUNK_OVERLAP]

    # Chunk indices are sequential
    for i, chunk in enumerate(chunks):
        assert chunk.metadata.chunk_index == i


def test_exact_chunk_size_produces_overlapping_chunks():
    # With 512 tokens and step=448 (512-64), the second window starts at 448
    # and captures tokens [448:512], so we get 2 chunks with overlap.
    tokens = [f"t{i}" for i in range(CHUNK_SIZE)]
    text = " ".join(tokens)
    chunks = chunk_document(text, document_id="exact")
    assert len(chunks) == 2
    # The second chunk is the overlap tail
    c1_tokens = _tokenize(chunks[1].content)
    assert len(c1_tokens) == CHUNK_OVERLAP  # 64 tokens


# ---------------------------------------------------------------------------
# Paragraph / sentence splitting
# ---------------------------------------------------------------------------


def test_paragraph_splitting():
    para1 = " ".join(["alpha"] * 100)
    para2 = " ".join(["beta"] * 100)
    text = para1 + "\n\n" + para2

    chunks = chunk_document(text, document_id="para")
    # Total 200 tokens < 512, so single chunk
    assert len(chunks) == 1
    assert "alpha" in chunks[0].content
    assert "beta" in chunks[0].content


def test_large_paragraph_falls_back_to_sentences():
    # A single paragraph with 600 tokens split across sentences
    sentence1 = " ".join(["mot"] * 300) + "."
    sentence2 = " ".join(["autre"] * 300) + "."
    text = sentence1 + " " + sentence2  # single paragraph (no \n\n)

    chunks = chunk_document(text, document_id="sent")
    # 600+ tokens > 512, so we get multiple chunks
    assert len(chunks) >= 2
