"""Service de données RAM (Résistance Antimicrobienne).

Implements Exigences 5.1, 5.2, 5.3, 5.4, 5.5:
- Query resistance rates by (pathogène, antibiotique) pair
- Flag when rate > Seuil_Résistance (default 30%, configurable [10%, 50%])
- Suggest alternative antibiotics (lowest resistance rate for same pathogen)
- Import/update tabular data (data logic only; authorization at API layer)
- Return the date of last update

Also implements RAMDataProviderInterface from app.pipeline.agents.therapeutic.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DonneesRAM

DEFAULT_SEUIL_RESISTANCE = 0.30
MIN_SEUIL = 0.10
MAX_SEUIL = 0.50


class RAMService:
    """Service for antimicrobial resistance data management."""

    async def get_resistance_rate(
        self, session: AsyncSession, pathogene: str, antibiotique: str
    ) -> float | None:
        """Return resistance rate for a pathogen/antibiotic pair, or None if unknown.

        Exigence 5.1: interroger la base de données structurée des Données_RAM.
        """
        stmt = select(DonneesRAM.taux_resistance).where(
            func.lower(DonneesRAM.pathogene) == pathogene.lower(),
            func.lower(DonneesRAM.antibiotique) == antibiotique.lower(),
        )
        result = await session.execute(stmt)
        row = result.scalar_one_or_none()
        return row

    async def check_resistance(
        self,
        session: AsyncSession,
        pathogene: str,
        antibiotique: str,
        seuil: float = DEFAULT_SEUIL_RESISTANCE,
    ) -> dict[str, Any]:
        """Check resistance and flag if above threshold.

        Exigence 5.2: signaler si taux > Seuil_Résistance et proposer alternative.

        Returns dict with keys:
          - taux_resistance: float | None
          - depasse_seuil: bool
          - alternative: str | None
        """
        seuil = max(MIN_SEUIL, min(MAX_SEUIL, seuil))

        rate = await self.get_resistance_rate(session, pathogene, antibiotique)

        exceeds = rate is not None and rate > seuil
        alternative = None
        if exceeds:
            alternative = await self.suggest_alternative(session, pathogene, antibiotique)

        return {
            "taux_resistance": rate,
            "depasse_seuil": exceeds,
            "alternative": alternative,
        }

    async def suggest_alternative(
        self, session: AsyncSession, pathogene: str, antibiotique: str
    ) -> str | None:
        """Suggest the antibiotic with the lowest resistance rate for the same pathogen.

        Exigence 5.2: proposer une alternative.
        Excludes the current antibiotic from candidates.
        """
        stmt = (
            select(DonneesRAM.antibiotique)
            .where(
                func.lower(DonneesRAM.pathogene) == pathogene.lower(),
                func.lower(DonneesRAM.antibiotique) != antibiotique.lower(),
            )
            .order_by(DonneesRAM.taux_resistance.asc())
            .limit(1)
        )
        result = await session.execute(stmt)
        row = result.scalar_one_or_none()
        return row

    async def get_latest_update_date(self, session: AsyncSession) -> str | None:
        """Return ISO date string of the latest RAM data update.

        Exigence 5.4: inclure la date de dernière mise à jour.
        """
        stmt = select(func.max(DonneesRAM.date_mise_a_jour))
        result = await session.execute(stmt)
        latest: date | None = result.scalar_one_or_none()
        if latest is None:
            return None
        return latest.isoformat()

    async def import_data(
        self,
        session: AsyncSession,
        entries: list[dict[str, Any]],
        user_id: uuid.UUID,
    ) -> int:
        """Import/upsert RAM tabular data.

        Exigence 5.5: importer et mettre à jour les données tabulaires.
        Each entry must have keys: pathogene, antibiotique, taux_resistance.
        Upserts by (pathogene, antibiotique) pair (case-insensitive match).

        Returns the number of upserted records.
        """
        count = 0
        today = date.today()

        for entry in entries:
            pathogene = entry["pathogene"]
            antibiotique = entry["antibiotique"]
            taux = entry["taux_resistance"]

            # Look for existing record (case-insensitive)
            stmt = select(DonneesRAM).where(
                func.lower(DonneesRAM.pathogene) == pathogene.lower(),
                func.lower(DonneesRAM.antibiotique) == antibiotique.lower(),
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing is not None:
                existing.taux_resistance = taux
                existing.date_mise_a_jour = today
                existing.mis_a_jour_par = user_id
            else:
                record = DonneesRAM(
                    id=uuid.uuid4(),
                    pathogene=pathogene,
                    antibiotique=antibiotique,
                    taux_resistance=taux,
                    date_mise_a_jour=today,
                    mis_a_jour_par=user_id,
                )
                session.add(record)

            count += 1

        await session.flush()
        return count

    async def get_all(
        self,
        session: AsyncSession,
        pathogene: str | None = None,
        antibiotique: str | None = None,
    ) -> list[DonneesRAM]:
        """Return RAM data entries, optionally filtered by pathogene and/or antibiotique.

        Exigence 5.1, 5.3: consultation des données RAM.
        """
        stmt = select(DonneesRAM)
        if pathogene is not None:
            stmt = stmt.where(func.lower(DonneesRAM.pathogene) == pathogene.lower())
        if antibiotique is not None:
            stmt = stmt.where(
                func.lower(DonneesRAM.antibiotique) == antibiotique.lower()
            )
        stmt = stmt.order_by(DonneesRAM.pathogene, DonneesRAM.antibiotique)
        result = await session.execute(stmt)
        return list(result.scalars().all())


class RAMDataProvider:
    """Adapter implementing RAMDataProviderInterface for the therapeutic agent.

    Wraps RAMService with a session factory so the pipeline can call it
    without managing sessions directly.
    """

    def __init__(
        self,
        session_factory,
        ram_service: RAMService | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._svc = ram_service or RAMService()

    async def get_resistance_rate(
        self, pathogene: str, antibiotique: str
    ) -> float | None:
        async with self._session_factory() as session:
            return await self._svc.get_resistance_rate(session, pathogene, antibiotique)

    async def get_latest_update_date(self) -> str | None:
        async with self._session_factory() as session:
            return await self._svc.get_latest_update_date(session)

    async def suggest_alternative(
        self, pathogene: str, antibiotique: str
    ) -> str | None:
        async with self._session_factory() as session:
            return await self._svc.suggest_alternative(session, pathogene, antibiotique)
