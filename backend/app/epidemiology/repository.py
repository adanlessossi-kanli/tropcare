"""Epidemiology repository — async CRUD operations via SQLAlchemy."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AlerteEpidemio,
    CategorieEpidemio,
    ClassificationEpidemio,
    SeuilConfiguration,
)


# ---------------------------------------------------------------------------
# ClassificationEpidemio
# ---------------------------------------------------------------------------


async def create_classification(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    categorie_id: uuid.UUID,
    diagnostique_par: uuid.UUID | None = None,
) -> ClassificationEpidemio:
    """Create a new epidemiological classification record."""
    classification = ClassificationEpidemio(
        patient_id=patient_id,
        categorie_id=categorie_id,
        diagnostique_par=diagnostique_par,
    )
    db.add(classification)
    await db.flush()
    return classification


async def get_classification_by_id(
    db: AsyncSession, classification_id: uuid.UUID
) -> ClassificationEpidemio | None:
    """Return a classification by primary key, or None."""
    result = await db.execute(
        select(ClassificationEpidemio).where(
            ClassificationEpidemio.id == classification_id
        )
    )
    return result.scalar_one_or_none()


async def list_classifications(
    db: AsyncSession,
    categorie_id: uuid.UUID | None = None,
) -> list[ClassificationEpidemio]:
    """List classifications, optionally filtered by category."""
    stmt = select(ClassificationEpidemio)
    if categorie_id is not None:
        stmt = stmt.where(ClassificationEpidemio.categorie_id == categorie_id)
    stmt = stmt.order_by(ClassificationEpidemio.cree_le.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def count_classifications_by_category_and_period(
    db: AsyncSession,
    categorie_id: uuid.UUID,
    period_start: datetime,
    period_end: datetime,
) -> int:
    """Count classifications for a category within a time period."""
    result = await db.execute(
        select(func.count(ClassificationEpidemio.id)).where(
            ClassificationEpidemio.categorie_id == categorie_id,
            ClassificationEpidemio.cree_le >= period_start,
            ClassificationEpidemio.cree_le < period_end,
        )
    )
    return result.scalar_one()


# ---------------------------------------------------------------------------
# CategorieEpidemio
# ---------------------------------------------------------------------------


async def create_categorie(
    db: AsyncSession, *, nom: str
) -> CategorieEpidemio:
    """Create a new epidemiological category."""
    categorie = CategorieEpidemio(nom=nom)
    db.add(categorie)
    await db.flush()
    return categorie


async def get_categorie_by_id(
    db: AsyncSession, categorie_id: uuid.UUID
) -> CategorieEpidemio | None:
    """Return a category by primary key, or None."""
    result = await db.execute(
        select(CategorieEpidemio).where(CategorieEpidemio.id == categorie_id)
    )
    return result.scalar_one_or_none()


async def list_categories(
    db: AsyncSession, active_only: bool = False
) -> list[CategorieEpidemio]:
    """List all categories, optionally only active ones."""
    stmt = select(CategorieEpidemio)
    if active_only:
        stmt = stmt.where(CategorieEpidemio.active.is_(True))
    stmt = stmt.order_by(CategorieEpidemio.nom)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_categorie(
    db: AsyncSession, categorie: CategorieEpidemio
) -> CategorieEpidemio:
    """Flush pending changes on a tracked CategorieEpidemio instance."""
    categorie.modifie_le = datetime.now(timezone.utc)
    await db.flush()
    return categorie


# ---------------------------------------------------------------------------
# AlerteEpidemio
# ---------------------------------------------------------------------------


async def create_alerte(
    db: AsyncSession,
    *,
    categorie_id: uuid.UUID,
    nombre_cas: int,
    periode: str,
) -> AlerteEpidemio:
    """Create a new epidemiological alert."""
    alerte = AlerteEpidemio(
        categorie_id=categorie_id,
        nombre_cas=nombre_cas,
        periode=periode,
    )
    db.add(alerte)
    await db.flush()
    return alerte


async def get_alerte_by_id(
    db: AsyncSession, alerte_id: uuid.UUID
) -> AlerteEpidemio | None:
    """Return an alert by primary key, or None."""
    result = await db.execute(
        select(AlerteEpidemio).where(AlerteEpidemio.id == alerte_id)
    )
    return result.scalar_one_or_none()


async def list_alertes(
    db: AsyncSession, non_lues: bool | None = None
) -> list[AlerteEpidemio]:
    """List alerts, optionally filtered by read status."""
    stmt = select(AlerteEpidemio)
    if non_lues is True:
        stmt = stmt.where(AlerteEpidemio.lue.is_(False))
    stmt = stmt.order_by(AlerteEpidemio.declenchee_le.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# SeuilConfiguration
# ---------------------------------------------------------------------------


async def get_seuil_by_cle(
    db: AsyncSession, cle: str
) -> SeuilConfiguration | None:
    """Return a threshold configuration by key, or None."""
    result = await db.execute(
        select(SeuilConfiguration).where(SeuilConfiguration.cle == cle)
    )
    return result.scalar_one_or_none()


async def update_seuil(
    db: AsyncSession, seuil: SeuilConfiguration
) -> SeuilConfiguration:
    """Flush pending changes on a tracked SeuilConfiguration instance."""
    seuil.modifie_le = datetime.now(timezone.utc)
    await db.flush()
    return seuil
