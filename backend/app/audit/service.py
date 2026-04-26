"""Audit service — business logic for audit logging and retrieval.

Follows the same pattern as EpidemiologyService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom errors.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import repository as repo
from app.db.enums import TypeAction
from app.db.models import JournalAudit

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_RETENTION_YEARS = 5


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class AuditService:
    """Journalisation des actions utilisateur et consultation des journaux."""

    # ------------------------------------------------------------------
    # Core logging
    # ------------------------------------------------------------------

    async def log_action(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID | None = None,
        type_action: TypeAction,
        entite_type: str | None = None,
        entite_id: uuid.UUID | None = None,
        details: dict | None = None,
        correlation_id: str | None = None,
    ) -> JournalAudit:
        """Create an audit log entry (main method)."""
        entry = JournalAudit(
            utilisateur_id=utilisateur_id,
            type_action=type_action.value,
            entite_type=entite_type,
            entite_id=entite_id,
            details=details,
            correlation_id=correlation_id,
            horodatage=datetime.now(timezone.utc),
        )
        return await repo.create_audit_entry(db, entry)

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    async def log_read(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
        entite_type: str,
        entite_id: uuid.UUID,
        correlation_id: str | None = None,
    ) -> JournalAudit:
        """Log a read access on an entity (Exigence 9.2)."""
        return await self.log_action(
            db,
            utilisateur_id=utilisateur_id,
            type_action=TypeAction.lecture,
            entite_type=entite_type,
            entite_id=entite_id,
            correlation_id=correlation_id,
        )

    async def log_write(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
        type_action: TypeAction,
        entite_type: str,
        entite_id: uuid.UUID,
        details: dict | None = None,
        correlation_id: str | None = None,
    ) -> JournalAudit:
        """Log a write action (creation, modification, suppression) — Exigence 9.1."""
        return await self.log_action(
            db,
            utilisateur_id=utilisateur_id,
            type_action=type_action,
            entite_type=entite_type,
            entite_id=entite_id,
            details=details,
            correlation_id=correlation_id,
        )

    async def log_pipeline(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
        patient_id: uuid.UUID,
        result: str,
        correlation_id: str | None = None,
    ) -> JournalAudit:
        """Log a pipeline execution (Exigence 9.3)."""
        return await self.log_action(
            db,
            utilisateur_id=utilisateur_id,
            type_action=TypeAction.pipeline,
            entite_type="patient",
            entite_id=patient_id,
            details={"result": result},
            correlation_id=correlation_id,
        )

    # ------------------------------------------------------------------
    # Retrieval (Exigence 9.4)
    # ------------------------------------------------------------------

    async def get_audit_logs(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID | None = None,
        patient_id: uuid.UUID | None = None,
        type_action: str | None = None,
        date_debut: datetime | None = None,
        date_fin: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[JournalAudit]:
        """Retrieve audit logs with optional filters."""
        return await repo.list_audit_entries(
            db,
            utilisateur_id=utilisateur_id,
            entite_type="patient" if patient_id else None,
            entite_id=patient_id,
            type_action=type_action,
            date_debut=date_debut,
            date_fin=date_fin,
            limit=limit,
            offset=offset,
        )

    async def count_audit_logs(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID | None = None,
        patient_id: uuid.UUID | None = None,
        type_action: str | None = None,
        date_debut: datetime | None = None,
        date_fin: datetime | None = None,
    ) -> int:
        """Count audit logs matching the given filters."""
        return await repo.count_audit_entries(
            db,
            utilisateur_id=utilisateur_id,
            entite_type="patient" if patient_id else None,
            entite_id=patient_id,
            type_action=type_action,
            date_debut=date_debut,
            date_fin=date_fin,
        )

    # ------------------------------------------------------------------
    # Retention cleanup
    # ------------------------------------------------------------------

    async def cleanup_old_entries(
        self,
        db: AsyncSession,
        retention_years: int = DEFAULT_RETENTION_YEARS,
    ) -> int:
        """Delete audit entries older than *retention_years*."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_years * 365)
        return await repo.delete_entries_before(db, cutoff)
