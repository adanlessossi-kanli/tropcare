"""Document chunking module for the RAG pipeline.

Splits documents into chunks of ~512 tokens (whitespace-based) with 64-token
overlap.  Each chunk carries metadata inherited from the parent document.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ChunkMetadata:
    """Metadata attached to every chunk."""

    document_id: str
    chunk_index: int
    source: str = ""
    date_publication: Optional[str] = None
    categorie: str = ""


@dataclass
class Chunk:
    """A single text chunk with its metadata."""

    content: str
    metadata: ChunkMetadata


# ---------------------------------------------------------------------------
# Tokenisation helpers (simple whitespace-based)
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> list[str]:
    """Split *text* on whitespace and return the list of tokens."""
    return text.split()


def _detokenize(tokens: list[str]) -> str:
    """Join tokens back into a string."""
    return " ".join(tokens)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

CHUNK_SIZE = 512
CHUNK_OVERLAP = 64


# Paragraph / sentence separators used for splitting before tokenisation.
_PARAGRAPH_SEP = "\n\n"
_SENTENCE_SEPS = (".", "!", "?")


def _split_paragraphs(text: str) -> list[str]:
    """Split text into paragraphs (non-empty)."""
    return [p.strip() for p in text.split(_PARAGRAPH_SEP) if p.strip()]


def _split_sentences(text: str) -> list[str]:
    """Rudimentary sentence splitter — splits on sentence-ending punctuation."""
    sentences: list[str] = []
    current: list[str] = []
    for char in text:
        current.append(char)
        if char in _SENTENCE_SEPS:
            sentence = "".join(current).strip()
            if sentence:
                sentences.append(sentence)
            current = []
    # Remaining text that didn't end with punctuation
    remainder = "".join(current).strip()
    if remainder:
        sentences.append(remainder)
    return sentences


def chunk_document(
    content: str,
    document_id: str,
    source: str = "",
    date_publication: Optional[str] = None,
    categorie: str = "",
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    """Split *content* into overlapping chunks with metadata.

    Strategy:
    1. Split into paragraphs first.
    2. Tokenise each paragraph; if a paragraph exceeds *chunk_size* tokens,
       fall back to sentence splitting within that paragraph.
    3. Accumulate tokens into chunks of *chunk_size* with *chunk_overlap*
       token overlap between consecutive chunks.
    """
    if not content or not content.strip():
        return []

    # --- Phase 1: obtain a flat list of segments (paragraphs / sentences) ---
    segments: list[str] = []
    for para in _split_paragraphs(content):
        if len(_tokenize(para)) <= chunk_size:
            segments.append(para)
        else:
            # Paragraph too large — split into sentences
            segments.extend(_split_sentences(para))

    # --- Phase 2: merge segments into token-bounded chunks with overlap ---
    all_tokens: list[str] = []
    for seg in segments:
        all_tokens.extend(_tokenize(seg))

    if not all_tokens:
        return []

    chunks: list[Chunk] = []
    start = 0
    chunk_index = 0

    while start < len(all_tokens):
        end = min(start + chunk_size, len(all_tokens))
        chunk_tokens = all_tokens[start:end]
        chunk_text = _detokenize(chunk_tokens)

        meta = ChunkMetadata(
            document_id=document_id,
            chunk_index=chunk_index,
            source=source,
            date_publication=date_publication,
            categorie=categorie,
        )
        chunks.append(Chunk(content=chunk_text, metadata=meta))

        chunk_index += 1
        # Advance by (chunk_size - overlap), but at least 1 token to avoid
        # infinite loops on very small overlap values.
        step = max(chunk_size - chunk_overlap, 1)
        start += step

    return chunks
