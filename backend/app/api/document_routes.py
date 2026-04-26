"""REST endpoint for document upload (Exigences 4.5, 4.6, 4.7, 7.8).

POST /api/v1/documents/upload — multipart/form-data
Requires authentication (JWT Bearer) and administrator role.
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.exceptions import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.knowledge.service import KnowledgeBaseError, KnowledgeBaseService

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _error_response(code: str, message: str, status_code: int) -> HTTPException:
    """Build a structured error HTTPException."""
    correlation_id = str(uuid.uuid4())
    return HTTPException(
        status_code=status_code,
        detail={
            "error": {
                "code": code,
                "message": message,
                "correlation_id": correlation_id,
            }
        },
    )


def _require_admin(request: Request) -> str:
    """Extract user_id from request.state and verify admin role.

    Returns the user_id string on success.
    Raises 401 if not authenticated, 403 if not admin.
    """
    user_id: str | None = getattr(request.state, "user_id", None)
    user_role: str | None = getattr(request.state, "user_role", None)

    if not user_id or not user_role:
        raise _error_response("AUTH_001", "Authentification requise", 401)

    if user_role != "administrateur":
        raise _error_response(
            "AUTH_003", "Permissions insuffisantes — rôle administrateur requis", 403
        )

    return user_id


# ---------------------------------------------------------------------------
# POST /upload
# ---------------------------------------------------------------------------


@router.post("/upload", status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    categorie: str = Form(...),
    date_publication: str | None = Form(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Upload a document to the knowledge base.

    Accepts multipart/form-data with:
    - file: the document file (PDF, DOCX, TXT, Excel)
    - categorie: document category string
    - date_publication: optional date in YYYY-MM-DD format
    """
    admin_id_str = _require_admin(request)
    admin_id = uuid.UUID(admin_id_str)

    # Parse optional date
    pub_date: date | None = None
    if date_publication:
        try:
            pub_date = date.fromisoformat(date_publication)
        except ValueError:
            raise _error_response(
                "KB_005",
                "Format de date invalide. Utilisez YYYY-MM-DD.",
                400,
            )

    # Read file content
    file_content = await file.read()
    filename = file.filename or "unknown"

    svc = KnowledgeBaseService()

    try:
        doc = await svc.upload_document(
            db,
            file_content=file_content,
            filename=filename,
            categorie=categorie,
            date_publication=pub_date,
            admin_id=admin_id,
        )
        await db.commit()
    except KnowledgeBaseError as exc:
        status = 400 if exc.code in ("KB_001", "KB_002", "KB_004") else 500
        raise _error_response(exc.code, exc.message, status)

    return {
        "id": str(doc.id),
        "nom_fichier": doc.nom_fichier,
        "format": doc.format,
        "taille_octets": doc.taille_octets,
        "categorie": doc.categorie,
        "date_publication": (
            doc.date_publication.isoformat() if doc.date_publication else None
        ),
        "cree_le": doc.cree_le.isoformat(),
    }
