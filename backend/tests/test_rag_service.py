"""Unit tests for the RAG service (embedding generation and data structures)."""

from __future__ import annotations

from app.rag.service import EMBEDDING_DIM, RAGFragment, generate_embedding


# ---------------------------------------------------------------------------
# Embedding generation (stub)
# ---------------------------------------------------------------------------


def test_embedding_has_correct_dimension():
    emb = generate_embedding("test input")
    assert len(emb) == EMBEDDING_DIM


def test_embedding_is_deterministic():
    emb1 = generate_embedding("same text")
    emb2 = generate_embedding("same text")
    assert emb1 == emb2


def test_different_texts_produce_different_embeddings():
    emb1 = generate_embedding("text A")
    emb2 = generate_embedding("text B")
    assert emb1 != emb2


def test_embedding_is_unit_normalised():
    emb = generate_embedding("normalisation check")
    norm = sum(v * v for v in emb) ** 0.5
    assert abs(norm - 1.0) < 1e-6


# ---------------------------------------------------------------------------
# RAGFragment dataclass
# ---------------------------------------------------------------------------


def test_rag_fragment_fields():
    frag = RAGFragment(
        document_id="d1",
        chunk_id="d1_chunk_0",
        content="some text",
        score=0.85,
        source="OMS",
        date_publication="2024-06-01",
        categorie="directives",
        document_name="guide.pdf",
    )
    assert frag.document_id == "d1"
    assert frag.score == 0.85
    assert frag.document_name == "guide.pdf"
