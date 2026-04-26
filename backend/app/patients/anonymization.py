"""Patient data anonymization service.

Exigence 11.8 — Suppression ou anonymisation des données personnelles d'un
patient sur demande légitime, conformément à la loi togolaise n°2019-014.

Anonymization replaces PII fields (nom, prenom, telephone, adresse) with
non-reversible placeholder values, clears version history snapshots, and
logs the operation in the audit trail.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import AuditService
from app.db.enums import TypeAction
from app.db.models import Patient, PatientVersion
from app.patients import repository as repo

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ANONYMIZED_PREFIX = "ANONYMISE"


def _anon_hash(patient_id: uuid.UUID, field: str) -> str:
    """Produce a short deterministic hash for an anonymized field."""
    digest = hashlib.sha256(f"{patient_id}:{field}".encode()).hexdigest()[:8]
    return f"{ANONYMIZED_PREFIX}_{digest}"


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class AnonymizationService:
    """Anonymize patient personal data on legitimate request."""

    def __init__(self) -> None:
        self._audit = AuditService()

    async def anonymize_patient(
        self,
        db: AsyncSession,
        patient_id: uuid.UUID,
        *,
        requested_by: uuid.UUID,
        reason: str = "",
    ) -> Patient:
        """Anonymize a patient's PII fields and clear version history.

        Steps:
        1. Replace nom, prenom, telephone, adresse with anonymized values.
        2. Delete all ``PatientVersion`` snapshots (they contain PII).
        3. Log the operation in the audit trail.

        Parameters
        ----------
        db:
            Async database session (caller controls commit).
        patient_id:
            UUID of the patient to anonymize.
        requested_by:
            UUID of the user (admin) who authorized the anonymization.
        reason:
            Free-text reason for the anonymization request.

        Returns
        -------
        Patient
            The updated (anonymized) patient record.
        """
        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            from app.patients.service import PatientError, PAT_001_NOT_FOUND

            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        # 1. Replace PII fields with anonymized placeholders
        patient.nom = _anon_hash(patient_id, "nom")
        patient.prenom = _anon_hash(patient_id, "prenom")
        patient.telephone = None
        patient.adresse = None

        patient.modifie_le = datetime.now(timezone.utc)

        # 2. Delete version history snapshots (contain PII)
        await db.execute(
            delete(PatientVersion).where(PatientVersion.patient_id == patient_id)
        )

        # 3. Flush changes
        await db.flush()

        # 4. Audit trail
        await self._audit.log_action(
            db,
            utilisateur_id=requested_by,
            type_action=TypeAction.modification,
            entite_type="patient",
            entite_id=patient_id,
            details={
                "action": "anonymization",
                "reason": reason,
            },
        )

        logger.info(
            "Patient %s anonymized by user %s (reason: %s)",
            patient_id,
            requested_by,
            reason,
        )

        return patient
