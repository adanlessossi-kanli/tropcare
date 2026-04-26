"""Patient service — business logic layer.

Follows the same pattern as AuthService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom errors.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.enums import Role, StatutPriseEnCharge
from app.db.models import Patient
from app.patients import repository as repo

# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

PAT_001_NOT_FOUND = "PAT_001"
PAT_002_VALIDATION = "PAT_002"
PAT_003_WRITE_LOCKED = "PAT_003"
PAT_004_INVALID_TRANSITION = "PAT_004"
PAT_005_DUPLICATE = "PAT_005"


class PatientError(Exception):
    """Raised when a patient operation fails."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# ---------------------------------------------------------------------------
# Status transition state machine
# ---------------------------------------------------------------------------

VALID_TRANSITIONS: dict[str, set[str]] = {
    StatutPriseEnCharge.en_attente.value: {
        StatutPriseEnCharge.en_cours_traitement.value,
    },
    StatutPriseEnCharge.en_cours_traitement.value: {
        StatutPriseEnCharge.sorti_guerison.value,
        StatutPriseEnCharge.sorti_contre_avis.value,
        StatutPriseEnCharge.transfere.value,
        StatutPriseEnCharge.decede.value,
    },
}

REQUIRED_FIELDS = ("nom", "prenom", "date_naissance", "sexe", "motif_consultation")


def _patient_snapshot(patient: Patient) -> dict[str, Any]:
    """Build a JSONB-serialisable snapshot of the current patient state."""
    return {
        "id": str(patient.id),
        "nom": patient.nom,
        "prenom": patient.prenom,
        "date_naissance": patient.date_naissance.isoformat(),
        "sexe": patient.sexe,
        "telephone": patient.telephone,
        "adresse": patient.adresse,
        "motif_consultation": patient.motif_consultation,
        "date_admission": patient.date_admission.isoformat() if patient.date_admission else None,
        "statut_prise_en_charge": patient.statut_prise_en_charge,
        "etablissement_destination": patient.etablissement_destination,
        "motif_sortie": patient.motif_sortie,
        "date_sortie": patient.date_sortie.isoformat() if patient.date_sortie else None,
        "date_deces": patient.date_deces.isoformat() if patient.date_deces else None,
        "verrouille_ecriture": patient.verrouille_ecriture,
        "version": patient.version,
    }


def _validate_status_transition(current: str, target: str) -> None:
    """Raise PatientError if the transition is not allowed."""
    allowed = VALID_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise PatientError(
            PAT_004_INVALID_TRANSITION,
            f"Transition de statut invalide : {current} → {target}",
        )


def _check_write_lock(patient: Patient, user_role: str | None = None) -> None:
    """Raise PatientError if the patient record is write-locked and user is not admin."""
    if patient.verrouille_ecriture and user_role != Role.administrateur.value:
        raise PatientError(
            PAT_003_WRITE_LOCKED,
            "Le dossier patient est verrouillé en écriture",
        )


class PatientService:
    """Business logic for patient management.

    Every public method receives an ``AsyncSession`` so the caller controls
    the database transaction boundary (same pattern as AuthService).
    """

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create_patient(
        self,
        db: AsyncSession,
        *,
        nom: str,
        prenom: str,
        date_naissance,
        sexe: str,
        motif_consultation: str,
        telephone: str | None = None,
        adresse: str | None = None,
        cree_par=None,
    ) -> Patient:
        """Create a new patient with validation, initial status and admission date."""
        # Validate required fields
        fields = {
            "nom": nom,
            "prenom": prenom,
            "date_naissance": date_naissance,
            "sexe": sexe,
            "motif_consultation": motif_consultation,
        }
        missing = [k for k, v in fields.items() if not v]
        if missing:
            raise PatientError(
                PAT_002_VALIDATION,
                f"Champs obligatoires manquants : {', '.join(missing)}",
            )

        patient = Patient(
            nom=nom,
            prenom=prenom,
            date_naissance=date_naissance,
            sexe=sexe,
            motif_consultation=motif_consultation,
            telephone=telephone,
            adresse=adresse,
            date_admission=datetime.now(timezone.utc),
            statut_prise_en_charge=StatutPriseEnCharge.en_attente.value,
            verrouille_ecriture=False,
            version=1,
            cree_par=cree_par,
        )
        return await repo.create_patient(db, patient)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def update_patient(
        self,
        db: AsyncSession,
        patient_id,
        updates: dict[str, Any],
        user_role: str | None = None,
        modifie_par=None,
    ) -> Patient:
        """Update a patient record.

        - Checks write lock (rejects if locked unless admin)
        - Saves a JSONB snapshot of current state to PatientVersion
        - Increments version number
        - Applies changes
        """
        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        _check_write_lock(patient, user_role)

        # Save snapshot before changes
        await repo.create_patient_version(
            db,
            patient_id=patient.id,
            numero_version=patient.version,
            donnees_snapshot=_patient_snapshot(patient),
            modifie_par=modifie_par,
        )

        # Apply updates
        for key, value in updates.items():
            if hasattr(patient, key):
                setattr(patient, key, value)

        patient.version += 1
        return await repo.update_patient(db, patient)

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    async def search_patients(
        self, db: AsyncSession, terme: str
    ) -> list[Patient]:
        """Search patients by nom, identifiant (UUID) or téléphone."""
        return await repo.search_patients(db, terme)

    # ------------------------------------------------------------------
    # Duplicates
    # ------------------------------------------------------------------

    async def find_duplicates(
        self,
        db: AsyncSession,
        nom: str,
        prenom: str,
        date_naissance,
        telephone: str | None = None,
    ) -> list[Patient]:
        """Detect potential duplicates matching on ≥2 criteria."""
        return await repo.find_potential_duplicates(
            db, nom, prenom, date_naissance, telephone
        )

    # ------------------------------------------------------------------
    # Status transitions
    # ------------------------------------------------------------------

    async def transition_status(
        self,
        db: AsyncSession,
        patient_id,
        new_status: str,
        user_role: str | None = None,
        modifie_par=None,
    ) -> Patient:
        """Transition patient status according to the state machine."""
        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        _check_write_lock(patient, user_role)
        _validate_status_transition(patient.statut_prise_en_charge, new_status)

        # Snapshot before change
        await repo.create_patient_version(
            db,
            patient_id=patient.id,
            numero_version=patient.version,
            donnees_snapshot=_patient_snapshot(patient),
            modifie_par=modifie_par,
        )

        patient.statut_prise_en_charge = new_status
        patient.version += 1
        return await repo.update_patient(db, patient)

    # ------------------------------------------------------------------
    # Sortie (discharge)
    # ------------------------------------------------------------------

    async def enregistrer_sortie(
        self,
        db: AsyncSession,
        patient_id,
        statut: str,
        motif_sortie: str,
        user_role: str | None = None,
        modifie_par=None,
    ) -> Patient:
        """Record patient discharge (sorti_guerison or sorti_contre_avis)."""
        if statut not in (
            StatutPriseEnCharge.sorti_guerison.value,
            StatutPriseEnCharge.sorti_contre_avis.value,
        ):
            raise PatientError(
                PAT_004_INVALID_TRANSITION,
                f"Statut de sortie invalide : {statut}",
            )

        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        _check_write_lock(patient, user_role)
        _validate_status_transition(patient.statut_prise_en_charge, statut)

        # Snapshot
        await repo.create_patient_version(
            db,
            patient_id=patient.id,
            numero_version=patient.version,
            donnees_snapshot=_patient_snapshot(patient),
            modifie_par=modifie_par,
        )

        patient.statut_prise_en_charge = statut
        patient.date_sortie = datetime.now(timezone.utc)
        patient.motif_sortie = motif_sortie
        patient.version += 1
        return await repo.update_patient(db, patient)

    # ------------------------------------------------------------------
    # Transfert
    # ------------------------------------------------------------------

    async def enregistrer_transfert(
        self,
        db: AsyncSession,
        patient_id,
        etablissement_destination: str,
        motif_sortie: str,
        user_role: str | None = None,
        modifie_par=None,
    ) -> Patient:
        """Record patient transfer to another facility."""
        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        _check_write_lock(patient, user_role)
        _validate_status_transition(
            patient.statut_prise_en_charge,
            StatutPriseEnCharge.transfere.value,
        )

        # Snapshot
        await repo.create_patient_version(
            db,
            patient_id=patient.id,
            numero_version=patient.version,
            donnees_snapshot=_patient_snapshot(patient),
            modifie_par=modifie_par,
        )

        patient.statut_prise_en_charge = StatutPriseEnCharge.transfere.value
        patient.etablissement_destination = etablissement_destination
        patient.date_sortie = datetime.now(timezone.utc)
        patient.motif_sortie = motif_sortie
        patient.version += 1
        return await repo.update_patient(db, patient)

    # ------------------------------------------------------------------
    # Décès
    # ------------------------------------------------------------------

    async def enregistrer_deces(
        self,
        db: AsyncSession,
        patient_id,
        date_deces: datetime,
        user_role: str | None = None,
        modifie_par=None,
    ) -> Patient:
        """Record patient death: update status, set date_deces, lock record."""
        patient = await repo.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        _check_write_lock(patient, user_role)
        _validate_status_transition(
            patient.statut_prise_en_charge,
            StatutPriseEnCharge.decede.value,
        )

        # Snapshot
        await repo.create_patient_version(
            db,
            patient_id=patient.id,
            numero_version=patient.version,
            donnees_snapshot=_patient_snapshot(patient),
            modifie_par=modifie_par,
        )

        patient.statut_prise_en_charge = StatutPriseEnCharge.decede.value
        patient.date_deces = date_deces
        patient.verrouille_ecriture = True
        patient.version += 1
        return await repo.update_patient(db, patient)
