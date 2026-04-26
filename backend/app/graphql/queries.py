"""GraphQL Query resolvers for TropCare."""

import base64
import uuid
from datetime import date, datetime
from typing import Optional

import strawberry
from strawberry.types import Info

from app.db.session import async_session_factory
from app.graphql.context import TropCareContext
from app.graphql.types import (
    AlerteEpidemioType,
    CategorieEpidemioType,
    CreerPatientInput,
    DocumentConnaissancesConnection,
    DocumentConnaissancesEdge,
    DonneesRAMType,
    FiltreAuditInput,
    JournalAuditConnection,
    JournalAuditEdge,
    NotificationType,
    PageInfo,
    PatientConnection,
    PatientEdge,
    PatientType,
    RecommandationCliniqueType,
    SeuilConfigurationType,
    StatistiqueEpidemioType,
    UtilisateurType,
)
from app.graphql import converters as conv


def _encode_cursor(offset: int) -> str:
    return base64.b64encode(f"cursor:{offset}".encode()).decode()


def _decode_cursor(cursor: str) -> int:
    decoded = base64.b64decode(cursor).decode()
    return int(decoded.split(":")[1])


@strawberry.type
class Query:
    # ------------------------------------------------------------------
    # Patients
    # ------------------------------------------------------------------

    @strawberry.field
    async def patient(self, info: Info[TropCareContext, None], id: strawberry.ID) -> Optional[PatientType]:
        ctx = info.context
        ctx.require_auth()
        from app.patients.repository import get_patient_by_id

        async with async_session_factory() as db:
            patient = await get_patient_by_id(db, uuid.UUID(id))
            if patient is None:
                return None
            return conv.to_patient(patient)

    @strawberry.field
    async def rechercher_patients(
        self,
        info: Info[TropCareContext, None],
        terme: str,
        first: Optional[int] = None,
        after: Optional[str] = None,
        last: Optional[int] = None,
        before: Optional[str] = None,
    ) -> PatientConnection:
        ctx = info.context
        ctx.require_auth()
        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            all_patients = await svc.search_patients(db, terme)
            total = len(all_patients)

            # Apply cursor-based pagination
            start = 0
            if after:
                start = _decode_cursor(after) + 1
            limit = first or 20
            end = min(start + limit, total)

            page = all_patients[start:end]
            edges = [
                PatientEdge(node=conv.to_patient(p), cursor=_encode_cursor(start + i))
                for i, p in enumerate(page)
            ]
            return PatientConnection(
                edges=edges,
                page_info=PageInfo(
                    has_next_page=end < total,
                    has_previous_page=start > 0,
                    start_cursor=edges[0].cursor if edges else None,
                    end_cursor=edges[-1].cursor if edges else None,
                ),
                total_count=total,
            )

    @strawberry.field
    async def doublons_potentiels(
        self,
        info: Info[TropCareContext, None],
        input: CreerPatientInput,
    ) -> list[PatientType]:
        ctx = info.context
        ctx.require_auth()
        from app.patients.service import PatientService

        svc = PatientService()
        async with async_session_factory() as db:
            dupes = await svc.find_duplicates(
                db,
                nom=input.nom,
                prenom=input.prenom,
                date_naissance=input.date_naissance,
                telephone=input.telephone,
            )
            return [conv.to_patient(p) for p in dupes]

    # ------------------------------------------------------------------
    # Épidémiologie
    # ------------------------------------------------------------------

    @strawberry.field
    async def statistiques_epidemio(
        self,
        info: Info[TropCareContext, None],
        date_debut: date,
        date_fin: date,
    ) -> list[StatistiqueEpidemioType]:
        ctx = info.context
        ctx.require_auth()
        from app.epidemiology.service import EpidemiologyService
        from datetime import timezone

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            start_dt = datetime.combine(date_debut, datetime.min.time()).replace(tzinfo=timezone.utc)
            end_dt = datetime.combine(date_fin, datetime.max.time()).replace(tzinfo=timezone.utc)
            stats = await svc.get_aggregated_stats(db, period_start=start_dt, period_end=end_dt)
            return [conv.to_statistique_epidemio(s) for s in stats]

    @strawberry.field
    async def categories_epidemio(self, info: Info[TropCareContext, None]) -> list[CategorieEpidemioType]:
        ctx = info.context
        ctx.require_auth()
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            cats = await svc.get_categories(db)
            return [conv.to_categorie_epidemio(c) for c in cats]

    @strawberry.field
    async def alertes_epidemio(
        self,
        info: Info[TropCareContext, None],
        non_lues: Optional[bool] = None,
    ) -> list[AlerteEpidemioType]:
        ctx = info.context
        ctx.require_auth()
        from app.epidemiology.service import EpidemiologyService

        svc = EpidemiologyService()
        async with async_session_factory() as db:
            alerts = await svc.get_alerts(db, non_lues=non_lues)
            return [conv.to_alerte_epidemio(a) for a in alerts]

    # ------------------------------------------------------------------
    # Recommandations
    # ------------------------------------------------------------------

    @strawberry.field
    async def recommandation(
        self, info: Info[TropCareContext, None], id: strawberry.ID
    ) -> Optional[RecommandationCliniqueType]:
        ctx = info.context
        ctx.require_auth()
        from sqlalchemy import select
        from app.db.models import RecommandationClinique

        async with async_session_factory() as db:
            result = await db.execute(
                select(RecommandationClinique).where(RecommandationClinique.id == uuid.UUID(id))
            )
            rec = result.scalar_one_or_none()
            if rec is None:
                return None
            return conv.to_recommandation(rec)

    @strawberry.field
    async def recommandations_patient(
        self, info: Info[TropCareContext, None], patient_id: strawberry.ID
    ) -> list[RecommandationCliniqueType]:
        ctx = info.context
        ctx.require_auth()
        from sqlalchemy import select
        from app.db.models import RecommandationClinique

        async with async_session_factory() as db:
            result = await db.execute(
                select(RecommandationClinique)
                .where(RecommandationClinique.patient_id == uuid.UUID(patient_id))
                .order_by(RecommandationClinique.cree_le.desc())
            )
            recs = result.scalars().all()
            return [conv.to_recommandation(r) for r in recs]

    @strawberry.field
    async def recommandation_par_consultation(
        self, info: Info[TropCareContext, None], consultation_id: strawberry.ID
    ) -> Optional[RecommandationCliniqueType]:
        ctx = info.context
        ctx.require_auth()
        from sqlalchemy import select
        from app.db.models import RecommandationClinique

        async with async_session_factory() as db:
            result = await db.execute(
                select(RecommandationClinique)
                .where(RecommandationClinique.consultation_id == uuid.UUID(consultation_id))
            )
            rec = result.scalar_one_or_none()
            if rec is None:
                return None
            return conv.to_recommandation(rec)

    # ------------------------------------------------------------------
    # Base de connaissances
    # ------------------------------------------------------------------

    @strawberry.field
    async def documents_connaissances(
        self,
        info: Info[TropCareContext, None],
        categorie: Optional[str] = None,
        first: Optional[int] = None,
        after: Optional[str] = None,
        last: Optional[int] = None,
        before: Optional[str] = None,
    ) -> DocumentConnaissancesConnection:
        ctx = info.context
        ctx.require_auth()
        from app.knowledge.service import KnowledgeBaseService

        svc = KnowledgeBaseService()
        limit = first or 20
        offset = 0
        if after:
            offset = _decode_cursor(after) + 1

        async with async_session_factory() as db:
            docs = await svc.list_documents(db, categorie=categorie, limit=limit + 1, offset=offset)
            has_next = len(docs) > limit
            page = docs[:limit]

            # Count total (simple approach)
            all_docs = await svc.list_documents(db, categorie=categorie, limit=10000, offset=0)
            total = len(all_docs)

            edges = [
                DocumentConnaissancesEdge(
                    node=conv.to_document_connaissances(d),
                    cursor=_encode_cursor(offset + i),
                )
                for i, d in enumerate(page)
            ]
            return DocumentConnaissancesConnection(
                edges=edges,
                page_info=PageInfo(
                    has_next_page=has_next,
                    has_previous_page=offset > 0,
                    start_cursor=edges[0].cursor if edges else None,
                    end_cursor=edges[-1].cursor if edges else None,
                ),
                total_count=total,
            )

    # ------------------------------------------------------------------
    # Données RAM
    # ------------------------------------------------------------------

    @strawberry.field
    async def donnees_ram(
        self,
        info: Info[TropCareContext, None],
        pathogene: Optional[str] = None,
        antibiotique: Optional[str] = None,
    ) -> list[DonneesRAMType]:
        ctx = info.context
        ctx.require_auth()
        from app.ram.service import RAMService

        svc = RAMService()
        async with async_session_factory() as db:
            data = await svc.get_all(db, pathogene=pathogene, antibiotique=antibiotique)
            return [conv.to_donnees_ram(d) for d in data]

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    @strawberry.field
    async def notifications_non_lues(self, info: Info[TropCareContext, None]) -> list[NotificationType]:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.notifications.service import NotificationService

        svc = NotificationService()
        async with async_session_factory() as db:
            notifs = await svc.get_unread_notifications(db, utilisateur_id=user_id)
            return [conv.to_notification(n) for n in notifs]

    @strawberry.field
    async def notifications(
        self,
        info: Info[TropCareContext, None],
        first: Optional[int] = None,
        after: Optional[str] = None,
    ) -> list[NotificationType]:
        ctx = info.context
        user_id = ctx.require_auth()
        from app.notifications.service import NotificationService

        svc = NotificationService()
        limit = first or 50
        offset = 0
        if after:
            offset = _decode_cursor(after) + 1

        async with async_session_factory() as db:
            notifs = await svc.get_notifications(db, utilisateur_id=user_id, limit=limit, offset=offset)
            return [conv.to_notification(n) for n in notifs]

    # ------------------------------------------------------------------
    # Administration
    # ------------------------------------------------------------------

    @strawberry.field
    async def utilisateurs(self, info: Info[TropCareContext, None]) -> list[UtilisateurType]:
        ctx = info.context
        ctx.require_role("administrateur")
        from sqlalchemy import select
        from app.db.models import Utilisateur

        async with async_session_factory() as db:
            result = await db.execute(select(Utilisateur).order_by(Utilisateur.nom))
            users = result.scalars().all()
            return [conv._to_utilisateur(u) for u in users]

    @strawberry.field
    async def journaux_audit(
        self,
        info: Info[TropCareContext, None],
        filtre: FiltreAuditInput,
        first: Optional[int] = None,
        after: Optional[str] = None,
        last: Optional[int] = None,
        before: Optional[str] = None,
    ) -> JournalAuditConnection:
        ctx = info.context
        ctx.require_auth()
        role = ctx.user_role

        from app.audit.service import AuditService
        from app.auth.permissions import has_permission, Permission

        # Médecin can only see own patient logs; admin sees all
        if not has_permission(role, Permission.JOURNAUX_AUDIT_TOUS):
            if not has_permission(role, Permission.JOURNAUX_AUDIT_PROPRES):
                raise PermissionError("Permissions insuffisantes")

        svc = AuditService()
        limit = first or 20
        offset = 0
        if after:
            offset = _decode_cursor(after) + 1

        filter_user_id = uuid.UUID(filtre.utilisateur_id) if filtre.utilisateur_id else None
        filter_patient_id = uuid.UUID(filtre.patient_id) if filtre.patient_id else None

        async with async_session_factory() as db:
            logs = await svc.get_audit_logs(
                db,
                utilisateur_id=filter_user_id,
                patient_id=filter_patient_id,
                type_action=filtre.type_action,
                date_debut=filtre.date_debut,
                date_fin=filtre.date_fin,
                limit=limit,
                offset=offset,
            )
            total = await svc.count_audit_logs(
                db,
                utilisateur_id=filter_user_id,
                patient_id=filter_patient_id,
                type_action=filtre.type_action,
                date_debut=filtre.date_debut,
                date_fin=filtre.date_fin,
            )

            edges = [
                JournalAuditEdge(
                    node=conv.to_journal_audit(j),
                    cursor=_encode_cursor(offset + i),
                )
                for i, j in enumerate(logs)
            ]
            has_next = (offset + len(logs)) < total
            return JournalAuditConnection(
                edges=edges,
                page_info=PageInfo(
                    has_next_page=has_next,
                    has_previous_page=offset > 0,
                    start_cursor=edges[0].cursor if edges else None,
                    end_cursor=edges[-1].cursor if edges else None,
                ),
                total_count=total,
            )

    @strawberry.field
    async def seuils_configuration(self, info: Info[TropCareContext, None]) -> list[SeuilConfigurationType]:
        ctx = info.context
        ctx.require_auth()
        from sqlalchemy import select
        from app.db.models import SeuilConfiguration

        async with async_session_factory() as db:
            result = await db.execute(select(SeuilConfiguration).order_by(SeuilConfiguration.cle))
            seuils = result.scalars().all()
            return [conv.to_seuil_configuration(s) for s in seuils]

    # ------------------------------------------------------------------
    # Profil
    # ------------------------------------------------------------------

    @strawberry.field
    async def moi(self, info: Info[TropCareContext, None]) -> UtilisateurType:
        ctx = info.context
        user_id = ctx.require_auth()
        from sqlalchemy import select
        from app.db.models import Utilisateur

        async with async_session_factory() as db:
            result = await db.execute(select(Utilisateur).where(Utilisateur.id == user_id))
            user = result.scalar_one_or_none()
            if user is None:
                raise ValueError("Utilisateur introuvable")
            return conv._to_utilisateur(user)
