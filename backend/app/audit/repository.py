"""Audit repository — async CRUD operations for JournalAudit via SQLAlchemy."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import JournalAudit


async def create_audit_entry(
    db: AsyncSession, entry: JournalAudit
) -> JournalAudit:
    """Persist an audit log entry."""
    db.add(entry)
    await db.flush()
    return entry


async def list_audit_entries(
    db: AsyncSession,
    *,
    utilisateur_id: uuid.UUID | None = None,
    entite_type: str | None = None,
    entite_id: uuid.UUID | None = None,
    type_action: str | None = None,
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[JournalAudit]:
    """Return filtered audit log entries with pagination."""
    stmt = select(JournalAudit)
    stmt = _apply_filters(
        stmt,
        utilisateur_id=utilisateur_id,
        entite_type=entite_type,
        entite_id=entite_id,
        type_action=type_action,
        date_debut=date_debut,
        date_fin=date_fin,
    )
    stmt = stmt.order_by(JournalAudit.horodatage.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def count_audit_entries(
    db: AsyncSession,
    *,
    utilisateur_id: uuid.UUID | None = None,
    entite_type: str | None = None,
    entite_id: uuid.UUID | None = None,
    type_action: str | None = None,
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
) -> int:
    """Count audit log entries matching the given filters."""
    stmt = select(func.count(JournalAudit.id))
    stmt = _apply_filters(
        stmt,
        utilisateur_id=utilisateur_id,
        entite_type=entite_type,
        entite_id=entite_id,
        type_action=type_action,
        date_debut=date_debut,
        date_fin=date_fin,
    )
    result = await db.execute(stmt)
    return result.scalar_one()


async def delete_entries_before(
    db: AsyncSession, cutoff: datetime
) -> int:
    """Delete audit entries older than *cutoff*. Returns the number deleted."""
    result = await db.execute(
        delete(JournalAudit).where(JournalAudit.horodatage < cutoff)
    )
    await db.flush()
    return result.rowcount  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _apply_filters(stmt, *, utilisateur_id, entite_type, entite_id, type_action, date_debut, date_fin):  # noqa: ANN001
    """Apply optional WHERE clauses to a select/count statement."""
    if utilisateur_id is not None:
        stmt = stmt.where(JournalAudit.utilisateur_id == utilisateur_id)
    if entite_type is not None:
        stmt = stmt.where(JournalAudit.entite_type == entite_type)
    if entite_id is not None:
        stmt = stmt.where(JournalAudit.entite_id == entite_id)
    if type_action is not None:
        stmt = stmt.where(JournalAudit.type_action == type_action)
    if date_debut is not None:
        stmt = stmt.where(JournalAudit.horodatage >= date_debut)
    if date_fin is not None:
        stmt = stmt.where(JournalAudit.horodatage <= date_fin)
    return stmt
