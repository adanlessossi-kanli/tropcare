"""Knowledge base management service.

Follows the same pattern as AuditService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom KnowledgeBaseError.

Exigences: 4.5, 4.6, 4.7
"""

from __future__ import annotations

import io
import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

import boto3
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import DocumentConnaissances
from app.rag import service as rag_service

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".xlsx": "excel",
    ".xls": "excel",
}

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


# ---------------------------------------------------------------------------
# Custom error
# ---------------------------------------------------------------------------


@dataclass
class KnowledgeBaseError(Exception):
    """Domain error for knowledge base operations."""

    code: str
    message: str

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


# Error codes
KB_001_INVALID_FORMAT = "KB_001"
KB_002_FILE_TOO_LARGE = "KB_002"
KB_003_NOT_FOUND = "KB_003"
KB_004_EXTRACTION_FAILED = "KB_004"


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------


def _extract_text_pdf(content: bytes) -> str:
    """Extract text from a PDF file using PyPDF2."""
    from PyPDF2 import PdfReader

    reader = PdfReader(io.BytesIO(content))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text)
    return "\n".join(parts)


def _extract_text_docx(content: bytes) -> str:
    """Extract text from a DOCX file using python-docx."""
    from docx import Document

    doc = Document(io.BytesIO(content))
    return "\n".join(p.text for p in doc.paragraphs if p.text)


def _extract_text_txt(content: bytes) -> str:
    """Decode a TXT file as UTF-8."""
    return content.decode("utf-8")


def _extract_text_excel(content: bytes) -> str:
    """Extract text from an Excel file using openpyxl."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    parts: list[str] = []
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    parts.append(str(cell))
    wb.close()
    return " ".join(parts)


_EXTRACTORS: dict[str, callable] = {
    "pdf": _extract_text_pdf,
    "docx": _extract_text_docx,
    "txt": _extract_text_txt,
    "excel": _extract_text_excel,
}


# ---------------------------------------------------------------------------
# S3 helper
# ---------------------------------------------------------------------------


def _get_s3_client():
    """Return a boto3 S3 client configured for LocalStack compatibility."""
    settings = get_settings()
    return boto3.client("s3", endpoint_url=settings.S3_ENDPOINT_URL)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class KnowledgeBaseService:
    """CRUD operations on the knowledge base documents."""

    # ------------------------------------------------------------------
    # Upload
    # ------------------------------------------------------------------

    async def upload_document(
        self,
        db: AsyncSession,
        *,
        file_content: bytes,
        filename: str,
        categorie: str,
        date_publication: date | None = None,
        admin_id: uuid.UUID,
    ) -> DocumentConnaissances:
        """Validate, store in S3, extract text, index in RAG, persist in DB."""
        # --- Validate format ---
        ext = self._get_extension(filename)
        if ext not in ALLOWED_EXTENSIONS:
            raise KnowledgeBaseError(
                code=KB_001_INVALID_FORMAT,
                message=(
                    f"Format de fichier non supporté: '{ext}'. "
                    f"Formats autorisés: {', '.join(ALLOWED_EXTENSIONS.keys())}"
                ),
            )
        doc_format = ALLOWED_EXTENSIONS[ext]

        # --- Validate size ---
        if len(file_content) > MAX_FILE_SIZE:
            raise KnowledgeBaseError(
                code=KB_002_FILE_TOO_LARGE,
                message=(
                    f"Le fichier dépasse la taille maximale autorisée de 50 Mo "
                    f"({len(file_content)} octets)."
                ),
            )

        # --- Create document record (to get the id) ---
        document_id = uuid.uuid4()
        s3_key = f"documents/{document_id}/{filename}"

        doc = DocumentConnaissances(
            id=document_id,
            nom_fichier=filename,
            format=doc_format,
            taille_octets=len(file_content),
            s3_key=s3_key,
            categorie=categorie,
            date_publication=date_publication,
            charge_par=admin_id,
            cree_le=datetime.now(timezone.utc),
            modifie_le=datetime.now(timezone.utc),
        )

        # --- Store in S3 ---
        settings = get_settings()
        s3 = _get_s3_client()
        s3.put_object(
            Bucket=settings.S3_BUCKET,
            Key=s3_key,
            Body=file_content,
            ServerSideEncryption="AES256",
        )

        # --- Extract text ---
        try:
            extractor = _EXTRACTORS[doc_format]
            text_content = extractor(file_content)
        except Exception as exc:
            logger.error(
                "Text extraction failed for '%s': %s", filename, exc
            )
            raise KnowledgeBaseError(
                code=KB_004_EXTRACTION_FAILED,
                message=f"Échec de l'extraction du texte: {exc}",
            )

        # --- Persist in DB ---
        db.add(doc)
        await db.flush()

        # --- Trigger RAG indexation ---
        rag_service.index_document(
            document_id=str(document_id),
            content=text_content,
            metadata={
                "source": categorie,
                "date_publication": (
                    date_publication.isoformat() if date_publication else None
                ),
                "categorie": categorie,
                "document_name": filename,
            },
        )

        logger.info(
            "Document uploaded: id=%s, filename='%s', admin=%s",
            document_id,
            filename,
            admin_id,
        )

        return doc

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    async def delete_document(
        self,
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        admin_id: uuid.UUID,
    ) -> None:
        """Delete a document from S3, OpenSearch, and the database."""
        result = await db.execute(
            select(DocumentConnaissances).where(
                DocumentConnaissances.id == document_id
            )
        )
        doc = result.scalar_one_or_none()
        if doc is None:
            raise KnowledgeBaseError(
                code=KB_003_NOT_FOUND,
                message=f"Document introuvable: {document_id}",
            )

        # Delete from S3
        settings = get_settings()
        s3 = _get_s3_client()
        s3.delete_object(Bucket=settings.S3_BUCKET, Key=doc.s3_key)

        # Delete from OpenSearch
        rag_service.delete_document(str(document_id))

        # Delete DB record
        await db.delete(doc)
        await db.flush()

        logger.info(
            "Document deleted: id=%s, admin=%s", document_id, admin_id
        )

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_document(
        self,
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
    ) -> DocumentConnaissances | None:
        """Return a single document by id, or None."""
        result = await db.execute(
            select(DocumentConnaissances).where(
                DocumentConnaissances.id == document_id
            )
        )
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # List
    # ------------------------------------------------------------------

    async def list_documents(
        self,
        db: AsyncSession,
        *,
        categorie: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[DocumentConnaissances]:
        """List documents with optional category filter."""
        stmt = select(DocumentConnaissances).order_by(
            DocumentConnaissances.cree_le.desc()
        )
        if categorie is not None:
            stmt = stmt.where(DocumentConnaissances.categorie == categorie)
        stmt = stmt.limit(limit).offset(offset)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_extension(filename: str) -> str:
        """Return the lowercased file extension including the dot."""
        import os

        _, ext = os.path.splitext(filename)
        return ext.lower()
