"""Unit tests for the audit service and repository (Task 7.1).

Uses an in-memory SQLite async database for isolation.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.audit.service import AuditService
from app.db.enums import TypeAction
from app.db.models import Base, JournalAudit, Patient, Utilisateur

# ---------------------------------------------------------------------------
# Async DB fixture helpers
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


def _auto_uuid_and_timestamps(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if hasattr(target, "id") and target.id is None:
        target.id = uuid.uuid4()
    if hasattr(target, "cree_le") and target.cree_le is None:
        target.cree_le = now
    if hasattr(target, "modifie_le") and target.modifie_le is None:
        target.modifie_le = now
    if hasattr(target, "horodatage") and target.horodatage is None:
        target.horodatage = now


for _cls in Base.__subclasses__():
    event.listen(_cls, "before_insert", _auto_uuid_and_timestamps)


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


async def _create_user(session: AsyncSession, email: str = "test@test.com") -> Utilisateur:
    user = Utilisateur(
        nom="TestNom",
        prenom="TestPrenom",
        email=email,
        mot_de_passe_hash="fakehash",
        role="medecin",
        actif=True,
        verrouille=False,
        tentatives_echouees=0,
        changement_mdp_requis=False,
    )
    session.add(user)
    await session.flush()
    return user


async def _create_patient(session: AsyncSession) -> Patient:
    patient = Patient(
        nom="PatientNom",
        prenom="PatientPrenom",
        date_naissance=date(1990, 1, 1),
        sexe="M",
        motif_consultation="test",
        date_admission=datetime.now(timezone.utc),
        statut_prise_en_charge="en_attente",
    )
    session.add(patient)
    await session.flush()
    return patient


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

service = AuditService()


@pytest.mark.asyncio
async def test_log_action_creates_entry():
    """log_action should persist a JournalAudit entry with all fields."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        entry = await service.log_action(
            session,
            utilisateur_id=user.id,
            type_action=TypeAction.creation,
            entite_type="patient",
            entite_id=patient.id,
            details={"champ": "nom", "ancienne_valeur": None, "nouvelle_valeur": "Test"},
            correlation_id="corr-123",
        )
        await session.commit()

        assert entry.id is not None
        assert entry.utilisateur_id == user.id
        assert entry.type_action == "creation"
        assert entry.entite_type == "patient"
        assert entry.entite_id == patient.id
        assert entry.details["champ"] == "nom"
        assert entry.correlation_id == "corr-123"
        assert entry.horodatage is not None


@pytest.mark.asyncio
async def test_log_read():
    """log_read should create a 'lecture' audit entry."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        entry = await service.log_read(
            session,
            utilisateur_id=user.id,
            entite_type="patient",
            entite_id=patient.id,
            correlation_id="corr-read",
        )
        await session.commit()

        assert entry.type_action == "lecture"
        assert entry.correlation_id == "corr-read"


@pytest.mark.asyncio
async def test_log_write():
    """log_write should create a write audit entry with details."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        entry = await service.log_write(
            session,
            utilisateur_id=user.id,
            type_action=TypeAction.modification,
            entite_type="patient",
            entite_id=patient.id,
            details={"champ": "telephone"},
            correlation_id="corr-write",
        )
        await session.commit()

        assert entry.type_action == "modification"
        assert entry.details["champ"] == "telephone"


@pytest.mark.asyncio
async def test_log_pipeline():
    """log_pipeline should create a 'pipeline' audit entry with result."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        entry = await service.log_pipeline(
            session,
            utilisateur_id=user.id,
            patient_id=patient.id,
            result="succes",
            correlation_id="corr-pipe",
        )
        await session.commit()

        assert entry.type_action == "pipeline"
        assert entry.entite_type == "patient"
        assert entry.entite_id == patient.id
        assert entry.details["result"] == "succes"


@pytest.mark.asyncio
async def test_get_audit_logs_filtering():
    """get_audit_logs should filter by utilisateur_id and type_action."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user1 = await _create_user(session, email="user1@test.com")
        user2 = await _create_user(session, email="user2@test.com")
        patient = await _create_patient(session)

        # Create entries for user1
        await service.log_read(session, utilisateur_id=user1.id, entite_type="patient", entite_id=patient.id)
        await service.log_write(
            session, utilisateur_id=user1.id, type_action=TypeAction.creation,
            entite_type="patient", entite_id=patient.id,
        )
        # Create entry for user2
        await service.log_read(session, utilisateur_id=user2.id, entite_type="patient", entite_id=patient.id)
        await session.commit()

        # Filter by user1
        logs_user1 = await service.get_audit_logs(session, utilisateur_id=user1.id)
        assert len(logs_user1) == 2

        # Filter by type_action
        logs_lecture = await service.get_audit_logs(session, type_action="lecture")
        assert len(logs_lecture) == 2  # both users have a lecture entry

        # Filter by user1 + creation
        logs_creation = await service.get_audit_logs(
            session, utilisateur_id=user1.id, type_action="creation"
        )
        assert len(logs_creation) == 1


@pytest.mark.asyncio
async def test_get_audit_logs_date_filtering():
    """get_audit_logs should filter by date range."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        # Create an entry with a specific timestamp
        old_entry = JournalAudit(
            utilisateur_id=user.id,
            type_action="lecture",
            entite_type="patient",
            entite_id=patient.id,
            horodatage=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )
        session.add(old_entry)
        await session.flush()

        recent_entry = await service.log_read(
            session, utilisateur_id=user.id, entite_type="patient", entite_id=patient.id,
        )
        await session.commit()

        # Filter for recent entries only
        logs = await service.get_audit_logs(
            session,
            date_debut=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        assert len(logs) == 1
        assert logs[0].id == recent_entry.id


@pytest.mark.asyncio
async def test_count_audit_logs():
    """count_audit_logs should return the correct count."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        for _ in range(5):
            await service.log_read(
                session, utilisateur_id=user.id, entite_type="patient", entite_id=patient.id,
            )
        await session.commit()

        count = await service.count_audit_logs(session)
        assert count == 5


@pytest.mark.asyncio
async def test_cleanup_old_entries():
    """cleanup_old_entries should delete entries older than retention period."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        patient = await _create_patient(session)

        # Create an old entry (6 years ago)
        old_entry = JournalAudit(
            utilisateur_id=user.id,
            type_action="lecture",
            entite_type="patient",
            entite_id=patient.id,
            horodatage=datetime.now(timezone.utc) - timedelta(days=6 * 365),
        )
        session.add(old_entry)
        await session.flush()

        # Create a recent entry
        await service.log_read(
            session, utilisateur_id=user.id, entite_type="patient", entite_id=patient.id,
        )
        await session.commit()

        # Cleanup with 5-year retention
        deleted = await service.cleanup_old_entries(session, retention_years=5)
        await session.commit()

        assert deleted == 1

        # Only the recent entry should remain
        remaining = await service.count_audit_logs(session)
        assert remaining == 1


@pytest.mark.asyncio
async def test_log_action_without_user():
    """log_action should work with utilisateur_id=None (system actions)."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        entry = await service.log_action(
            session,
            type_action=TypeAction.connexion,
            details={"info": "system event"},
        )
        await session.commit()

        assert entry.utilisateur_id is None
        assert entry.type_action == "connexion"


@pytest.mark.asyncio
async def test_patient_id_filter():
    """get_audit_logs with patient_id should filter by entite_id + entite_type='patient'."""
    engine = await _create_engine_and_tables()
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        user = await _create_user(session)
        p1 = await _create_patient(session)

        # Create a second patient manually
        p2 = Patient(
            nom="Autre", prenom="Patient", date_naissance=date(1985, 5, 5),
            sexe="F", motif_consultation="autre", date_admission=datetime.now(timezone.utc),
            statut_prise_en_charge="en_attente",
        )
        session.add(p2)
        await session.flush()

        await service.log_read(session, utilisateur_id=user.id, entite_type="patient", entite_id=p1.id)
        await service.log_read(session, utilisateur_id=user.id, entite_type="patient", entite_id=p2.id)
        await session.commit()

        logs = await service.get_audit_logs(session, patient_id=p1.id)
        assert len(logs) == 1
        assert logs[0].entite_id == p1.id
