"""Patient repository — async CRUD operations via SQLAlchemy."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Patient, PatientVersion


async def create_patient(db: AsyncSession, patient: Patient) -> Patient:
    """Persist a new Patient row and return it."""
    db.add(patient)
    await db.flush()
    return patient


async def get_patient_by_id(
    db: AsyncSession, patient_id: uuid.UUID
) -> Patient | None:
    """Return a Patient by primary key, or None."""
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    return result.scalar_one_or_none()


async def update_patient(db: AsyncSession, patient: Patient) -> Patient:
    """Flush pending changes on an already-tracked Patient instance."""
    patient.modifie_le = datetime.now(timezone.utc)
    await db.flush()
    return patient


async def search_patients(
    db: AsyncSession,
    terme: str,
) -> list[Patient]:
    """Search patients by nom, identifiant (UUID) or téléphone."""
    filters = []
    terme_lower = terme.strip().lower()

    # Try UUID match
    try:
        parsed_uuid = uuid.UUID(terme.strip())
        filters.append(Patient.id == parsed_uuid)
    except ValueError:
        pass

    # Name match (case-insensitive)
    filters.append(func.lower(Patient.nom).contains(terme_lower))
    filters.append(func.lower(Patient.prenom).contains(terme_lower))

    # Phone match
    filters.append(Patient.telephone.contains(terme.strip()))

    result = await db.execute(select(Patient).where(or_(*filters)))
    return list(result.scalars().all())


async def create_patient_version(
    db: AsyncSession,
    patient_id: uuid.UUID,
    numero_version: int,
    donnees_snapshot: dict,
    modifie_par: uuid.UUID | None = None,
) -> PatientVersion:
    """Create a JSONB snapshot of the patient state."""
    version = PatientVersion(
        patient_id=patient_id,
        numero_version=numero_version,
        donnees_snapshot=donnees_snapshot,
        modifie_par=modifie_par,
        modifie_le=datetime.now(timezone.utc),
    )
    db.add(version)
    await db.flush()
    return version


async def get_patient_versions(
    db: AsyncSession, patient_id: uuid.UUID
) -> list[PatientVersion]:
    """Return all version snapshots for a patient, ordered by version number."""
    result = await db.execute(
        select(PatientVersion)
        .where(PatientVersion.patient_id == patient_id)
        .order_by(PatientVersion.numero_version.asc())
    )
    return list(result.scalars().all())


async def find_potential_duplicates(
    db: AsyncSession,
    nom: str,
    prenom: str,
    date_naissance,
    telephone: str | None,
) -> list[Patient]:
    """Find patients matching on ≥2 of: (nom+prénom case-insensitive), date_naissance, téléphone.

    Criteria:
      C1 = nom AND prénom match (case-insensitive)
      C2 = date_naissance match
      C3 = téléphone match (non-null)

    A patient is a duplicate if it matches on at least 2 of these 3 criteria.
    """
    result = await db.execute(select(Patient))
    all_patients = list(result.scalars().all())

    duplicates: list[Patient] = []
    nom_lower = nom.strip().lower()
    prenom_lower = prenom.strip().lower()

    for p in all_patients:
        score = 0
        # C1: nom + prénom case-insensitive
        if p.nom.strip().lower() == nom_lower and p.prenom.strip().lower() == prenom_lower:
            score += 1
        # C2: date_naissance
        if p.date_naissance == date_naissance:
            score += 1
        # C3: téléphone (both must be non-null)
        if telephone and p.telephone and p.telephone.strip() == telephone.strip():
            score += 1

        if score >= 2:
            duplicates.append(p)

    return duplicates
