"""Clinical data service — business logic for lab results and clinical observations.

Follows the same pattern as PatientService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom errors.
"""

from datetime import datetime, timezone
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.enums import CategorieObservation, StatutAnalyse, TypeAnalyse
from app.db.models import ObservationClinique, ResultatAnalyse
from app.patients.repository import get_patient_by_id
from app.patients.service import PatientError, _check_write_lock

PAT_001_NOT_FOUND = "PAT_001"
PAT_002_VALIDATION = "PAT_002"


class ClinicalService:
    """Business logic for clinical data (lab results, observations).

    Every public method receives an ``AsyncSession`` so the caller controls
    the database transaction boundary (same pattern as PatientService).
    """

    # ------------------------------------------------------------------
    # Résultats d'analyses
    # ------------------------------------------------------------------

    async def add_resultat_analyse(
        self,
        db: AsyncSession,
        *,
        patient_id: uuid.UUID,
        type_analyse: str,
        description: str,
        resultats: dict,
        date_realisation,
        enregistre_par: uuid.UUID | None = None,
        user_role: str | None = None,
    ) -> ResultatAnalyse:
        """Add a lab/imaging/microbiology result to a patient record.

        Validates type_analyse, checks patient existence and write lock,
        then persists a new ResultatAnalyse with statut='en_attente'.
        """
        # Validate type_analyse
        valid_types = {t.value for t in TypeAnalyse}
        if type_analyse not in valid_types:
            raise PatientError(
                PAT_002_VALIDATION,
                f"Type d'analyse invalide : {type_analyse}. "
                f"Valeurs acceptées : {', '.join(sorted(valid_types))}",
            )

        # Validate patient exists
        patient = await get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        # Check write lock
        _check_write_lock(patient, user_role)

        resultat = ResultatAnalyse(
            patient_id=patient_id,
            type_analyse=type_analyse,
            description=description,
            resultats=resultats,
            statut=StatutAnalyse.en_attente.value,
            date_realisation=date_realisation,
            enregistre_par=enregistre_par,
        )
        db.add(resultat)
        await db.flush()
        return resultat

    # ------------------------------------------------------------------
    # Observations cliniques
    # ------------------------------------------------------------------

    async def add_observation_clinique(
        self,
        db: AsyncSession,
        *,
        patient_id: uuid.UUID,
        categorie: str,
        contenu: str,
        utilisateur_id: uuid.UUID | None = None,
        user_role: str | None = None,
    ) -> ObservationClinique:
        """Add a clinical observation to a patient record.

        Validates categorie, checks patient existence and write lock,
        then persists a new ObservationClinique with horodatage=now().
        """
        # Validate categorie
        valid_categories = {c.value for c in CategorieObservation}
        if categorie not in valid_categories:
            raise PatientError(
                PAT_002_VALIDATION,
                f"Catégorie d'observation invalide : {categorie}. "
                f"Valeurs acceptées : {', '.join(sorted(valid_categories))}",
            )

        # Validate patient exists
        patient = await get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientError(PAT_001_NOT_FOUND, "Patient introuvable")

        # Check write lock
        _check_write_lock(patient, user_role)

        observation = ObservationClinique(
            patient_id=patient_id,
            categorie=categorie,
            contenu=contenu,
            utilisateur_id=utilisateur_id,
            horodatage=datetime.now(timezone.utc),
        )
        db.add(observation)
        await db.flush()
        return observation
