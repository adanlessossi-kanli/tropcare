"""Unit tests for the RAM (Résistance Antimicrobienne) data service.

Uses an in-memory SQLite async database for isolation, following the same
pattern as test_patient_properties.py.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import Base, DonneesRAM
from app.ram.service import RAMService, RAMDataProvider

# ---------------------------------------------------------------------------
# Async DB fixture helpers (same pattern as test_patient_properties.py)
# ---------------------------------------------------------------------------

_metadata_patched = False


def _patch_metadata_for_sqlite():
    global _metadata_patched
    if _metadata_patched:
        return
    _metadata_patched = True
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if column.server_default is not None:
                default_text = str(column.server_default.arg)
                if "gen_random_uuid()" in default_text or "now()" in default_text:
                    column.server_default = None


_patch_metadata_for_sqlite()


def _auto_uuid(mapper, connection, target):
    if hasattr(target, "id") and target.id is None:
        target.id = uuid.uuid4()


for _cls in Base.__subclasses__():
    event.listen(_cls, "before_insert", _auto_uuid)


async def _create_engine_and_tables():
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

USER_ID = uuid.uuid4()


async def _seed_data(factory) -> None:
    """Insert sample RAM data for tests."""
    async with factory() as session:
        records = [
            DonneesRAM(
                id=uuid.uuid4(),
                pathogene="Salmonella typhi",
                antibiotique="Ciprofloxacine",
                taux_resistance=0.45,
                date_mise_a_jour=date(2024, 6, 1),
                mis_a_jour_par=USER_ID,
            ),
            DonneesRAM(
                id=uuid.uuid4(),
                pathogene="Salmonella typhi",
                antibiotique="Amoxicilline",
                taux_resistance=0.15,
                date_mise_a_jour=date(2024, 6, 1),
                mis_a_jour_par=USER_ID,
            ),
            DonneesRAM(
                id=uuid.uuid4(),
                pathogene="Salmonella typhi",
                antibiotique="Ceftriaxone",
                taux_resistance=0.05,
                date_mise_a_jour=date(2024, 7, 15),
                mis_a_jour_par=USER_ID,
            ),
            DonneesRAM(
                id=uuid.uuid4(),
                pathogene="Plasmodium falciparum",
                antibiotique="Chloroquine",
                taux_resistance=0.80,
                date_mise_a_jour=date(2024, 5, 20),
                mis_a_jour_par=USER_ID,
            ),
        ]
        session.add_all(records)
        await session.commit()


# ---------------------------------------------------------------------------
# Tests: get_resistance_rate
# ---------------------------------------------------------------------------


def test_get_resistance_rate_existing():
    """get_resistance_rate returns the correct rate for a known pair."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            rate = await svc.get_resistance_rate(session, "Salmonella typhi", "Ciprofloxacine")
        assert rate == pytest.approx(0.45)

        await engine.dispose()

    _run_async(_run())


def test_get_resistance_rate_case_insensitive():
    """get_resistance_rate is case-insensitive."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            rate = await svc.get_resistance_rate(session, "salmonella typhi", "ciprofloxacine")
        assert rate == pytest.approx(0.45)

        await engine.dispose()

    _run_async(_run())


def test_get_resistance_rate_unknown_pair():
    """get_resistance_rate returns None for an unknown pair."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            rate = await svc.get_resistance_rate(session, "Unknown", "Unknown")
        assert rate is None

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: check_resistance
# ---------------------------------------------------------------------------


def test_check_resistance_exceeds_threshold():
    """check_resistance flags when rate > seuil and suggests alternative."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            result = await svc.check_resistance(
                session, "Salmonella typhi", "Ciprofloxacine", seuil=0.30
            )

        assert result["taux_resistance"] == pytest.approx(0.45)
        assert result["depasse_seuil"] is True
        # Alternative should be Ceftriaxone (lowest rate: 0.05)
        assert result["alternative"] == "Ceftriaxone"

        await engine.dispose()

    _run_async(_run())


def test_check_resistance_below_threshold():
    """check_resistance does not flag when rate <= seuil."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            result = await svc.check_resistance(
                session, "Salmonella typhi", "Ceftriaxone", seuil=0.30
            )

        assert result["taux_resistance"] == pytest.approx(0.05)
        assert result["depasse_seuil"] is False
        assert result["alternative"] is None

        await engine.dispose()

    _run_async(_run())


def test_check_resistance_unknown_pair():
    """check_resistance returns None rate and no flag for unknown pair."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = RAMService()

        async with factory() as session:
            result = await svc.check_resistance(session, "Unknown", "Unknown")

        assert result["taux_resistance"] is None
        assert result["depasse_seuil"] is False
        assert result["alternative"] is None

        await engine.dispose()

    _run_async(_run())


def test_check_resistance_seuil_clamped():
    """check_resistance clamps seuil to [10%, 50%]."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        # seuil=0.01 should be clamped to 0.10
        async with factory() as session:
            result = await svc.check_resistance(
                session, "Salmonella typhi", "Amoxicilline", seuil=0.01
            )
        # 0.15 > 0.10 (clamped), so should exceed
        assert result["depasse_seuil"] is True

        # seuil=0.99 should be clamped to 0.50
        async with factory() as session:
            result = await svc.check_resistance(
                session, "Salmonella typhi", "Ciprofloxacine", seuil=0.99
            )
        # 0.45 <= 0.50 (clamped), so should NOT exceed
        assert result["depasse_seuil"] is False

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: suggest_alternative
# ---------------------------------------------------------------------------


def test_suggest_alternative_returns_lowest():
    """suggest_alternative returns the antibiotic with the lowest resistance rate."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            alt = await svc.suggest_alternative(session, "Salmonella typhi", "Ciprofloxacine")
        assert alt == "Ceftriaxone"

        await engine.dispose()

    _run_async(_run())


def test_suggest_alternative_no_alternatives():
    """suggest_alternative returns None when no other antibiotics exist."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        # Plasmodium falciparum only has Chloroquine
        async with factory() as session:
            alt = await svc.suggest_alternative(session, "Plasmodium falciparum", "Chloroquine")
        assert alt is None

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: get_latest_update_date
# ---------------------------------------------------------------------------


def test_get_latest_update_date():
    """get_latest_update_date returns the most recent date across all records."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            latest = await svc.get_latest_update_date(session)
        assert latest == "2024-07-15"

        await engine.dispose()

    _run_async(_run())


def test_get_latest_update_date_empty():
    """get_latest_update_date returns None when no data exists."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = RAMService()

        async with factory() as session:
            latest = await svc.get_latest_update_date(session)
        assert latest is None

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: import_data
# ---------------------------------------------------------------------------


def test_import_data_inserts_new_records():
    """import_data creates new records and returns the count."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = RAMService()

        entries = [
            {"pathogene": "E. coli", "antibiotique": "Ampicilline", "taux_resistance": 0.60},
            {"pathogene": "E. coli", "antibiotique": "Gentamicine", "taux_resistance": 0.10},
        ]

        async with factory() as session:
            count = await svc.import_data(session, entries, USER_ID)
            await session.commit()

        assert count == 2

        async with factory() as session:
            all_data = await svc.get_all(session, pathogene="E. coli")
        assert len(all_data) == 2

        await engine.dispose()

    _run_async(_run())


def test_import_data_upserts_existing():
    """import_data updates existing records matched by (pathogene, antibiotique)."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        entries = [
            {"pathogene": "Salmonella typhi", "antibiotique": "Ciprofloxacine", "taux_resistance": 0.55},
        ]

        async with factory() as session:
            count = await svc.import_data(session, entries, USER_ID)
            await session.commit()

        assert count == 1

        async with factory() as session:
            rate = await svc.get_resistance_rate(session, "Salmonella typhi", "Ciprofloxacine")
        assert rate == pytest.approx(0.55)

        await engine.dispose()

    _run_async(_run())


def test_import_data_upsert_case_insensitive():
    """import_data matches existing records case-insensitively."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        entries = [
            {"pathogene": "salmonella TYPHI", "antibiotique": "CIPROFLOXACINE", "taux_resistance": 0.99},
        ]

        async with factory() as session:
            count = await svc.import_data(session, entries, USER_ID)
            await session.commit()

        assert count == 1

        # Should have updated the existing record, not created a new one
        async with factory() as session:
            all_salmonella = await svc.get_all(session, pathogene="Salmonella typhi")
        cipro_records = [r for r in all_salmonella if r.antibiotique.lower() == "ciprofloxacine"]
        assert len(cipro_records) == 1
        assert cipro_records[0].taux_resistance == pytest.approx(0.99)

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: get_all
# ---------------------------------------------------------------------------


def test_get_all_no_filter():
    """get_all returns all records when no filter is applied."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            all_data = await svc.get_all(session)
        assert len(all_data) == 4

        await engine.dispose()

    _run_async(_run())


def test_get_all_filter_by_pathogene():
    """get_all filters by pathogene."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            data = await svc.get_all(session, pathogene="Salmonella typhi")
        assert len(data) == 3

        await engine.dispose()

    _run_async(_run())


def test_get_all_filter_by_antibiotique():
    """get_all filters by antibiotique."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)
        svc = RAMService()

        async with factory() as session:
            data = await svc.get_all(session, antibiotique="Chloroquine")
        assert len(data) == 1
        assert data[0].pathogene == "Plasmodium falciparum"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Tests: RAMDataProvider (adapter for pipeline)
# ---------------------------------------------------------------------------


def test_ram_data_provider_get_resistance_rate():
    """RAMDataProvider.get_resistance_rate delegates to RAMService."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)

        provider = RAMDataProvider(session_factory=factory)

        rate = await provider.get_resistance_rate("Salmonella typhi", "Ciprofloxacine")
        assert rate == pytest.approx(0.45)

        rate_none = await provider.get_resistance_rate("Unknown", "Unknown")
        assert rate_none is None

        await engine.dispose()

    _run_async(_run())


def test_ram_data_provider_get_latest_update_date():
    """RAMDataProvider.get_latest_update_date delegates to RAMService."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)

        provider = RAMDataProvider(session_factory=factory)

        latest = await provider.get_latest_update_date()
        assert latest == "2024-07-15"

        await engine.dispose()

    _run_async(_run())


def test_ram_data_provider_suggest_alternative():
    """RAMDataProvider.suggest_alternative delegates to RAMService."""
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        await _seed_data(factory)

        provider = RAMDataProvider(session_factory=factory)

        alt = await provider.suggest_alternative("Salmonella typhi", "Ciprofloxacine")
        assert alt == "Ceftriaxone"

        await engine.dispose()

    _run_async(_run())
