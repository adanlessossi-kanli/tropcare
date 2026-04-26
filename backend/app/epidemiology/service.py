"""Epidemiology service — business logic layer.

Follows the same pattern as PatientService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom errors.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import AlerteEpidemio, CategorieEpidemio, ClassificationEpidemio
from app.epidemiology import repository as repo

# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

EPI_001_CATEGORY_NOT_FOUND = "EPI_001"
EPI_002_CATEGORY_INACTIVE = "EPI_002"
EPI_003_DUPLICATE_CATEGORY = "EPI_003"
EPI_004_ALREADY_ACTIVE = "EPI_004"
EPI_005_ALREADY_INACTIVE = "EPI_005"


class EpidemiologyError(Exception):
    """Raised when an epidemiology operation fails."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _current_iso_week_bounds() -> tuple[datetime, datetime, str]:
    """Return (start, end, period_string) for the current ISO week.

    Period string format: "YYYY-WNN" (e.g. "2026-W17").
    """
    now = datetime.now(timezone.utc)
    iso = now.isocalendar()
    # Monday of the current ISO week
    from datetime import timedelta

    monday = datetime(now.year, now.month, now.day, tzinfo=timezone.utc) - timedelta(
        days=now.weekday()
    )
    monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)
    next_monday = monday + timedelta(days=7)
    period_str = f"{iso.year}-W{iso.week:02d}"
    return monday, next_monday, period_str


class EpidemiologyService:
    """Business logic for epidemiological classification, alerts and categories.

    Every public method receives an ``AsyncSession`` so the caller controls
    the database transaction boundary (same pattern as PatientService).
    """

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------

    async def classify_case(
        self,
        db: AsyncSession,
        *,
        patient_id: uuid.UUID,
        categorie_id: uuid.UUID,
        diagnostique_par: uuid.UUID | None = None,
    ) -> tuple[ClassificationEpidemio, AlerteEpidemio | None]:
        """Classify a patient case by epidemiological category.

        After creating the classification, checks if the alert threshold
        has been reached for this category in the current ISO week.

        Returns (classification, alert_or_none).
        """
        categorie = await repo.get_categorie_by_id(db, categorie_id)
        if categorie is None:
            raise EpidemiologyError(
                EPI_001_CATEGORY_NOT_FOUND,
                "Catégorie épidémiologique introuvable",
            )
        if not categorie.active:
            raise EpidemiologyError(
                EPI_002_CATEGORY_INACTIVE,
                "La catégorie épidémiologique est désactivée",
            )

        classification = await repo.create_classification(
            db,
            patient_id=patient_id,
            categorie_id=categorie_id,
            diagnostique_par=diagnostique_par,
        )

        alert = await self.check_and_trigger_alert(db, categorie_id=categorie_id)
        return classification, alert

    # ------------------------------------------------------------------
    # Aggregated statistics
    # ------------------------------------------------------------------

    async def get_aggregated_stats(
        self,
        db: AsyncSession,
        *,
        categorie_id: uuid.UUID | None = None,
        period_start: datetime,
        period_end: datetime,
    ) -> list[dict]:
        """Return aggregated case counts by category for a given period.

        Each entry contains: categorie, nombre_cas, periode.
        """
        categories = await repo.list_categories(db, active_only=False)
        if categorie_id is not None:
            categories = [c for c in categories if c.id == categorie_id]

        # Build ISO week period string from period_start
        iso = period_start.isocalendar()
        periode_str = f"{iso.year}-W{iso.week:02d}"

        stats: list[dict] = []
        for cat in categories:
            count = await repo.count_classifications_by_category_and_period(
                db,
                categorie_id=cat.id,
                period_start=period_start,
                period_end=period_end,
            )
            stats.append(
                {
                    "categorie": cat,
                    "nombre_cas": count,
                    "periode": periode_str,
                }
            )
        return stats

    # ------------------------------------------------------------------
    # Category management
    # ------------------------------------------------------------------

    async def add_category(
        self, db: AsyncSession, *, nom: str
    ) -> CategorieEpidemio:
        """Add a new epidemiological category."""
        # Check for duplicate name
        existing = await repo.list_categories(db)
        for cat in existing:
            if cat.nom.strip().lower() == nom.strip().lower():
                raise EpidemiologyError(
                    EPI_003_DUPLICATE_CATEGORY,
                    f"Une catégorie avec le nom '{nom}' existe déjà",
                )
        return await repo.create_categorie(db, nom=nom.strip())

    async def update_category(
        self,
        db: AsyncSession,
        *,
        categorie_id: uuid.UUID,
        nom: str,
    ) -> CategorieEpidemio:
        """Modify an existing category name."""
        categorie = await repo.get_categorie_by_id(db, categorie_id)
        if categorie is None:
            raise EpidemiologyError(
                EPI_001_CATEGORY_NOT_FOUND,
                "Catégorie épidémiologique introuvable",
            )
        # Check for duplicate name (excluding self)
        existing = await repo.list_categories(db)
        for cat in existing:
            if cat.id != categorie_id and cat.nom.strip().lower() == nom.strip().lower():
                raise EpidemiologyError(
                    EPI_003_DUPLICATE_CATEGORY,
                    f"Une catégorie avec le nom '{nom}' existe déjà",
                )
        categorie.nom = nom.strip()
        return await repo.update_categorie(db, categorie)

    async def deactivate_category(
        self,
        db: AsyncSession,
        *,
        categorie_id: uuid.UUID,
    ) -> CategorieEpidemio:
        """Deactivate an epidemiological category."""
        categorie = await repo.get_categorie_by_id(db, categorie_id)
        if categorie is None:
            raise EpidemiologyError(
                EPI_001_CATEGORY_NOT_FOUND,
                "Catégorie épidémiologique introuvable",
            )
        if not categorie.active:
            raise EpidemiologyError(
                EPI_005_ALREADY_INACTIVE,
                "La catégorie est déjà désactivée",
            )
        categorie.active = False
        return await repo.update_categorie(db, categorie)

    async def reactivate_category(
        self,
        db: AsyncSession,
        *,
        categorie_id: uuid.UUID,
    ) -> CategorieEpidemio:
        """Reactivate an epidemiological category."""
        categorie = await repo.get_categorie_by_id(db, categorie_id)
        if categorie is None:
            raise EpidemiologyError(
                EPI_001_CATEGORY_NOT_FOUND,
                "Catégorie épidémiologique introuvable",
            )
        if categorie.active:
            raise EpidemiologyError(
                EPI_004_ALREADY_ACTIVE,
                "La catégorie est déjà active",
            )
        categorie.active = True
        return await repo.update_categorie(db, categorie)

    async def get_categories(
        self, db: AsyncSession, active_only: bool = False
    ) -> list[CategorieEpidemio]:
        """List all epidemiological categories."""
        return await repo.list_categories(db, active_only=active_only)

    # ------------------------------------------------------------------
    # Alert threshold check
    # ------------------------------------------------------------------

    async def check_and_trigger_alert(
        self,
        db: AsyncSession,
        *,
        categorie_id: uuid.UUID,
    ) -> AlerteEpidemio | None:
        """Check if the case count for a category in the current ISO week
        exceeds the alert threshold. If so, create an AlerteEpidemio record.

        Steps:
        1. Count classifications for the category in the current ISO week
        2. Get threshold from SeuilConfiguration (fall back to config default)
        3. If count >= threshold, create an alert
        4. Return the alert if created, None otherwise
        """
        monday, next_monday, period_str = _current_iso_week_bounds()

        count = await repo.count_classifications_by_category_and_period(
            db,
            categorie_id=categorie_id,
            period_start=monday,
            period_end=next_monday,
        )

        # Get threshold from DB, fall back to config default
        seuil_config = await repo.get_seuil_by_cle(
            db, "Seuil_Alerte_Épidémiologique"
        )
        if seuil_config is not None:
            threshold = int(seuil_config.valeur)
        else:
            settings = get_settings()
            threshold = settings.SEUIL_ALERTE_EPIDEMIO

        if count >= threshold:
            alert = await repo.create_alerte(
                db,
                categorie_id=categorie_id,
                nombre_cas=count,
                periode=period_str,
            )
            return alert

        return None

    # ------------------------------------------------------------------
    # Alerts
    # ------------------------------------------------------------------

    async def get_alerts(
        self,
        db: AsyncSession,
        non_lues: bool | None = None,
    ) -> list[AlerteEpidemio]:
        """List alerts, optionally filtered by unread status."""
        return await repo.list_alertes(db, non_lues=non_lues)
