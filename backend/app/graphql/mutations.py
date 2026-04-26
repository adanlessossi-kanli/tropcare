"""GraphQL Mutation resolvers for TropCare."""

import uuid
from datetime import datetime, timezone
from typing import Optional

import strawberry
from strawberry.scalars import JSON
from strawberry.types import Info

from app.db.session import async_session_factory
from app.graphql.context import TropCareContext
from app.graphql.types import (
    CategorieEpidemioType,
    ClassificationEpidemioType,
    ConflitSynchronisationType,
    ConsultationLanceeType,
    CreerPatientInput,
    CreerUtilisateurInput,
    EnregistrerDecesInput,
    EnregistrerSortieInput,
    ImporterRAMInput,
    ModifierPatientInput,
    NotificationType,
    ObservationCliniqueType,
    PatientType,
    RecommandationCliniqueType,
    ResultatAnalyseType,
    SeuilConfigurationType,
    UtilisateurType,
    AjouterObservationInput,
    AjouterResultatAnalyseInput,
    SoumettreConsultationInput,
    Role,
)
from app.graphql import converters as conv


@strawberry.type
class Mutation:
    # ------------------------------------------------------------------
    # Patients
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def creer_patient(self, info: Info[TropCareContext, None], input: CreerPatientInput) -> PatientType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.CREER_PATIENT):
            raise PermissionError("Permissions insuffisantes")

        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            patient = await svc.create_patient(
                db,
                nom=input.nom,
                prenom=input.prenom,
                date_naissance=input.date_naissance,
                sexe=input.sexe,
                motif_consultation=input.motif_consultation,
                telephone=input.telephone,
                adresse=input.adresse,
                cree_par=user_id,
            )
            await db.commit()
            return conv.to_patient(patient)

    @strawberry.mutation
    async def modifier_patient(
        self, info: Info[TropCareContext, None], id: strawberry.ID, input: ModifierPatientInput
    ) -> PatientType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.MODIFIER_PATIENT):
            raise PermissionError("Permissions insuffisantes")

        from app.patients.service import PatientService

        svc = PatientService()
        updates = {}
        if input.nom is not None:
            updates["nom"] = input.nom
        if input.prenom is not None:
            updates["prenom"] = input.prenom
        if input.telephone is not None:
            updates["telephone"] = input.telephone
        if input.adresse is not None:
            updates["adresse"] = input.adresse
        if input.motif_consultation is not None:
            updates["motif_consultation"] = input.motif_consultation

        async with async_session_factory() as db:
            patient = await svc.update_patient(
                db,
                uuid.UUID(id),
                updates,
                user_role=ctx.user_role,
                modifie_par=user_id,
            )
            await db.commit()
            return conv.to_patient(patient)

    @strawberry.mutation
    async def ajouter_resultat_analyse(
        self, info: Info[TropCareContext, None], input: AjouterResultatAnalyseInput
    ) -> ResultatAnalyseType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.patients.clinical_service import ClinicalService

        svc = ClinicalService()
        async with async_session_factory() as db:
            result = await svc.add_resultat_analyse(
                db,
                patient_id=uuid.UUID(input.patient_id),
                type_analyse=input.type_analyse,
                description=input.description,
                resultats=input.resultats,
                date_realisation=input.date_realisation,
                enregistre_par=user_id,
                user_role=ctx.user_role,
            )
            await db.commit()
            return conv.to_resultat_analyse(result)

    @strawberry.mutation
    async def ajouter_observation(
        self, info: Info[TropCareContext, None], input: AjouterObservationInput
    ) -> ObservationCliniqueType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.patients.clinical_service import ClinicalService

        svc = ClinicalService()
        async with async_session_factory() as db:
            obs = await svc.add_observation_clinique(
                db,
                patient_id=uuid.UUID(input.patient_id),
                categorie=input.categorie,
                contenu=input.contenu,
                utilisateur_id=user_id,
                user_role=ctx.user_role,
            )
            await db.commit()
            return conv.to_observation_clinique(obs)

    @strawberry.mutation
    async def enregistrer_sortie(
        self, info: Info[TropCareContext, None], input: EnregistrerSortieInput
    ) -> PatientType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.ENREGISTRER_SORTIE_TRANSFERT):
            raise PermissionError("Permissions insuffisantes")

        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            patient = await svc.enregistrer_sortie(
                db,
                patient_id=uuid.UUID(input.patient_id),
                statut=input.statut,
                motif_sortie=input.motif,
                user_role=ctx.user_role,
                modifie_par=user_id,
            )
            await db.commit()
            return conv.to_patient(patient)

    @strawberry.mutation
    async def enregistrer_transfert(
        self, info: Info[TropCareContext, None], input: EnregistrerSortieInput
    ) -> PatientType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.ENREGISTRER_SORTIE_TRANSFERT):
            raise PermissionError("Permissions insuffisantes")

        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            patient = await svc.enregistrer_transfert(
                db,
                patient_id=uuid.UUID(input.patient_id),
                etablissement_destination=input.etablissement_destination or "",
                motif_sortie=input.motif,
                user_role=ctx.user_role,
                modifie_par=user_id,
            )
            await db.commit()
            return conv.to_patient(patient)

    @strawberry.mutation
    async def enregistrer_deces(
        self, info: Info[TropCareContext, None], input: EnregistrerDecesInput
    ) -> PatientType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.ENREGISTRER_DECES):
            raise PermissionError("Permissions insuffisantes")

        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            patient = await svc.enregistrer_deces(
                db,
                patient_id=uuid.UUID(input.patient_id),
                date_deces=input.date_heure_deces,
                user_role=ctx.user_role,
                modifie_par=user_id,
            )
            await db.commit()
            return conv.to_patient(patient)

    # ------------------------------------------------------------------
    # Épidémiologie
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def classifier_cas_epidemio(
        self, info: Info[TropCareContext, None], patient_id: strawberry.ID, categorie_id: strawberry.ID
    ) -> ClassificationEpidemioType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            classification, _alert = await svc.classify_case(
                db,
                patient_id=uuid.UUID(patient_id),
                categorie_id=uuid.UUID(categorie_id),
                diagnostique_par=user_id,
            )
            await db.commit()
            return conv.to_classification_epidemio(classification)

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def soumettre_consultation(
        self, info: Info[TropCareContext, None], input: SoumettreConsultationInput
    ) -> ConsultationLanceeType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.DECLENCHER_PIPELINE):
            raise PermissionError("Permissions insuffisantes")

        import asyncio

        consultation_id = uuid.uuid4()

        # Launch pipeline asynchronously — the frontend subscribes to progressionPipeline
        asyncio.create_task(
            _run_pipeline_task(
                consultation_id=consultation_id,
                patient_id=uuid.UUID(input.patient_id),
                symptomes=input.symptomes,
                signes_vitaux=input.signes_vitaux,
                antecedents=input.antecedents or [],
                user_id=user_id,
            )
        )

        return ConsultationLanceeType(
            consultation_id=str(consultation_id),
            message="Pipeline de consultation lancé avec succès",
        )

    @strawberry.mutation
    async def valider_recommandation(
        self, info: Info[TropCareContext, None], id: strawberry.ID
    ) -> RecommandationCliniqueType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.VALIDER_REJETER_RECOMMANDATION):
            raise PermissionError("Permissions insuffisantes")

        from sqlalchemy import select
        from app.db.models import RecommandationClinique

        async with async_session_factory() as db:
            result = await db.execute(
                select(RecommandationClinique).where(RecommandationClinique.id == uuid.UUID(id))
            )
            rec = result.scalar_one_or_none()
            if rec is None:
                raise ValueError("Recommandation introuvable")
            rec.statut = "validee"
            rec.validee_par = user_id
            rec.date_validation = datetime.now(timezone.utc)
            await db.commit()
            return conv.to_recommandation(rec)

    @strawberry.mutation
    async def rejeter_recommandation(
        self, info: Info[TropCareContext, None], id: strawberry.ID, motif: str
    ) -> RecommandationCliniqueType:
        ctx = info.context
        ctx.require_auth()
        from app.auth.permissions import has_permission, Permission

        if not has_permission(ctx.user_role, Permission.VALIDER_REJETER_RECOMMANDATION):
            raise PermissionError("Permissions insuffisantes")

        from sqlalchemy import select
        from app.db.models import RecommandationClinique

        async with async_session_factory() as db:
            result = await db.execute(
                select(RecommandationClinique).where(RecommandationClinique.id == uuid.UUID(id))
            )
            rec = result.scalar_one_or_none()
            if rec is None:
                raise ValueError("Recommandation introuvable")
            rec.statut = "rejetee"
            rec.motif_rejet = motif
            rec.date_validation = datetime.now(timezone.utc)
            await db.commit()
            return conv.to_recommandation(rec)

    # ------------------------------------------------------------------
    # Administration — Base de connaissances
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def supprimer_document(self, info: Info[TropCareContext, None], id: strawberry.ID) -> bool:
        ctx = info.context
        ctx.require_role("administrateur")
        from app.knowledge.service import KnowledgeBaseService

        svc = KnowledgeBaseService()
        async with async_session_factory() as db:
            await svc.delete_document(db, document_id=uuid.UUID(id))
            await db.commit()
            return True

    # ------------------------------------------------------------------
    # Administration — Données RAM
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def importer_donnees_ram(
        self, info: Info[TropCareContext, None], donnees: list[ImporterRAMInput]
    ) -> int:
        ctx = info.context
        user_id = ctx.require_role("administrateur")
        from app.ram.service import RAMService

        svc = RAMService()
        entries = [
            {
                "pathogene": d.pathogene,
                "antibiotique": d.antibiotique,
                "taux_resistance": d.taux_resistance,
            }
            for d in donnees
        ]
        async with async_session_factory() as db:
            count = await svc.import_data(db, entries, user_id)
            await db.commit()
            return count

    # ------------------------------------------------------------------
    # Administration — Catégories épidémiologiques
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def ajouter_categorie_epidemio(
        self, info: Info[TropCareContext, None], nom: str
    ) -> CategorieEpidemioType:
        ctx = info.context
        ctx.require_role("administrateur")
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            cat = await svc.add_category(db, nom=nom)
            await db.commit()
            return conv.to_categorie_epidemio(cat)

    @strawberry.mutation
    async def modifier_categorie_epidemio(
        self, info: Info[TropCareContext, None], id: strawberry.ID, nom: str
    ) -> CategorieEpidemioType:
        ctx = info.context
        ctx.require_role("administrateur")
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            cat = await svc.update_category(db, categorie_id=uuid.UUID(id), nom=nom)
            await db.commit()
            return conv.to_categorie_epidemio(cat)

    @strawberry.mutation
    async def desactiver_categorie_epidemio(
        self, info: Info[TropCareContext, None], id: strawberry.ID
    ) -> CategorieEpidemioType:
        ctx = info.context
        ctx.require_role("administrateur")
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            cat = await svc.deactivate_category(db, categorie_id=uuid.UUID(id))
            await db.commit()
            return conv.to_categorie_epidemio(cat)

    @strawberry.mutation
    async def reactiver_categorie_epidemio(
        self, info: Info[TropCareContext, None], id: strawberry.ID
    ) -> CategorieEpidemioType:
        ctx = info.context
        ctx.require_role("administrateur")
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            cat = await svc.reactivate_category(db, categorie_id=uuid.UUID(id))
            await db.commit()
            return conv.to_categorie_epidemio(cat)

    # ------------------------------------------------------------------
    # Administration — Utilisateurs
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def creer_utilisateur(
        self, info: Info[TropCareContext, None], input: CreerUtilisateurInput
    ) -> UtilisateurType:
        ctx = info.context
        ctx.require_role("administrateur")
        from passlib.context import CryptContext
        from app.db.models import Utilisateur

        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

        async with async_session_factory() as db:
            user = Utilisateur(
                nom=input.nom,
                prenom=input.prenom,
                email=input.email,
                mot_de_passe_hash=pwd_context.hash(input.mot_de_passe),
                role=input.role,
                actif=True,
                changement_mdp_requis=True,
            )
            db.add(user)
            await db.flush()
            await db.commit()
            return conv._to_utilisateur(user)

    @strawberry.mutation
    async def modifier_utilisateur(
        self,
        info: Info[TropCareContext, None],
        id: strawberry.ID,
        role: Optional[Role] = None,
        actif: Optional[bool] = None,
    ) -> UtilisateurType:
        ctx = info.context
        ctx.require_role("administrateur")
        from sqlalchemy import select
        from app.db.models import Utilisateur

        async with async_session_factory() as db:
            result = await db.execute(select(Utilisateur).where(Utilisateur.id == uuid.UUID(id)))
            user = result.scalar_one_or_none()
            if user is None:
                raise ValueError("Utilisateur introuvable")
            if role is not None:
                user.role = role
            if actif is not None:
                user.actif = actif
            await db.commit()
            return conv._to_utilisateur(user)

    @strawberry.mutation
    async def reinitialiser_mot_de_passe(
        self, info: Info[TropCareContext, None], utilisateur_id: strawberry.ID
    ) -> bool:
        ctx = info.context
        ctx.require_role("administrateur")
        import secrets
        import string
        from app.auth.service import AuthService

        # Generate a temporary password meeting policy requirements
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        temp_password = "".join(secrets.choice(alphabet) for _ in range(20))

        svc = AuthService()
        async with async_session_factory() as db:
            await svc.admin_reset_password(uuid.UUID(utilisateur_id), temp_password, db)
            await db.commit()
            return True

    @strawberry.mutation
    async def invalider_session(
        self, info: Info[TropCareContext, None], session_id: strawberry.ID
    ) -> bool:
        ctx = info.context
        ctx.require_role("administrateur")
        from sqlalchemy import select
        from app.db.models import Session

        async with async_session_factory() as db:
            result = await db.execute(select(Session).where(Session.id == uuid.UUID(session_id)))
            session_obj = result.scalar_one_or_none()
            if session_obj is None:
                raise ValueError("Session introuvable")
            session_obj.revoquee = True
            await db.commit()
            return True

    # ------------------------------------------------------------------
    # Administration — Seuils
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def modifier_seuil(
        self, info: Info[TropCareContext, None], cle: str, valeur: float
    ) -> SeuilConfigurationType:
        ctx = info.context
        user_id = ctx.require_role("administrateur")
        from sqlalchemy import select
        from app.db.models import SeuilConfiguration

        async with async_session_factory() as db:
            result = await db.execute(
                select(SeuilConfiguration).where(SeuilConfiguration.cle == cle)
            )
            seuil = result.scalar_one_or_none()
            if seuil is None:
                raise ValueError(f"Seuil '{cle}' introuvable")
            if valeur < seuil.valeur_min or valeur > seuil.valeur_max:
                raise ValueError(
                    f"Valeur hors limites [{seuil.valeur_min}, {seuil.valeur_max}]"
                )
            seuil.valeur = valeur
            seuil.modifie_par = user_id
            seuil.modifie_le = datetime.now(timezone.utc)
            await db.commit()
            return conv.to_seuil_configuration(seuil)

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def acquitter_notification(
        self, info: Info[TropCareContext, None], id: strawberry.ID
    ) -> NotificationType:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.notifications.service import NotificationService

        svc = NotificationService()
        async with async_session_factory() as db:
            notif = await svc.acknowledge_notification(
                db, notification_id=uuid.UUID(id), utilisateur_id=user_id
            )
            await db.commit()
            return conv.to_notification(notif)

    @strawberry.mutation
    async def acquitter_toutes_notifications(self, info: Info[TropCareContext, None]) -> bool:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.notifications.service import NotificationService

        svc = NotificationService()
        async with async_session_factory() as db:
            await svc.acknowledge_all_notifications(db, utilisateur_id=user_id)
            await db.commit()
            return True

    # ------------------------------------------------------------------
    # Synchronisation (mode dégradé)
    # ------------------------------------------------------------------

    @strawberry.mutation
    async def synchroniser_operations(
        self, info: Info[TropCareContext, None], operations: list[JSON]
    ) -> list[ConflitSynchronisationType]:
        ctx = info.context
        ctx.require_auth()
        # Placeholder: process offline operations and detect conflicts
        # Full implementation depends on the sync engine (task 16)
        return []


# ---------------------------------------------------------------------------
# Pipeline background task
# ---------------------------------------------------------------------------


async def _run_pipeline_task(
    *,
    consultation_id: uuid.UUID,
    patient_id: uuid.UUID,
    symptomes: list[str],
    signes_vitaux: dict,
    antecedents: list[str],
    user_id: uuid.UUID,
) -> None:
    """Run the pipeline in the background and store the result.

    Emits progression events via the subscription broadcast channel.
    """
    import logging
    from app.db.session import async_session_factory
    from app.graphql.subscriptions import pipeline_broadcast

    logger = logging.getLogger(__name__)

    async def on_progress(etape: str, message: str | None = None) -> None:
        await pipeline_broadcast(consultation_id, etape, message)

    try:
        from app.pipeline.orchestrator import PipelineOrchestrator

        orchestrator = PipelineOrchestrator()

        # Fetch patient data
        async with async_session_factory() as db:
            from app.patients.repository import get_patient_by_id

            patient = await get_patient_by_id(db, patient_id)
            if patient is None:
                await on_progress("erreur", "Patient introuvable")
                return

            result = await orchestrator.run_pipeline(
                patient_data={
                    "id": str(patient.id),
                    "nom": patient.nom,
                    "prenom": patient.prenom,
                    "date_naissance": str(patient.date_naissance),
                    "sexe": patient.sexe,
                    "telephone": patient.telephone,
                    "adresse": patient.adresse,
                    "motif_consultation": patient.motif_consultation,
                },
                symptoms=symptomes,
                vital_signs=signes_vitaux,
                medical_history=antecedents,
                on_progress=on_progress,
            )

            # Store recommendation
            from app.db.models import RecommandationClinique

            rec = RecommandationClinique(
                patient_id=patient_id,
                consultation_id=consultation_id,
                resultat_triage=result.triage_result if hasattr(result, "triage_result") else None,
                diagnostics_differentiels=result.diagnostics if hasattr(result, "diagnostics") else None,
                plan_traitement=result.treatment_plans if hasattr(result, "treatment_plans") else None,
                sources_documentaires=result.sources if hasattr(result, "sources") else None,
                donnees_ram_utilisees=result.ram_data if hasattr(result, "ram_data") else None,
                date_ram=datetime.now(timezone.utc),
                statut="en_attente",
            )
            db.add(rec)
            await db.commit()

        await on_progress("termine", "Recommandation générée avec succès")

    except Exception as exc:
        logger.exception("Pipeline error for consultation %s", consultation_id)
        await on_progress("erreur", str(exc))
