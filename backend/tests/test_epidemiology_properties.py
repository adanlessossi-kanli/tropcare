"""Property-based tests for epidemiology and notifications (Tasks 6.3.1–6.3.4).

Uses Hypothesis with an in-memory SQLite async database for isolation.
Each test validates a specific property of the epidemiology/notification system.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone

from hypothesis import given, settings, HealthCheck, assume
from hypothesis import strategies as st
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import (
    Base,
    Patient,
    SeuilConfiguration,
    Utilisateur,
)
from app.epidemiology.service import EpidemiologyError, EpidemiologyService
from app.notifications.service import NotificationService

# ---------------------------------------------------------------------------
# Async DB fixture helpers (same pattern as test_patient_properties.py)
# ---------------------------------------------------------------------------

_metadata_patched = False


def _patch_metadata_for_sqlite():
    """Remove PostgreSQL-specific server_defaults from the metadata (once)."""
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


async def _create_engine_and_tables():
    """Create an in-memory SQLite async engine and all tables."""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


def _auto_uuid_and_timestamps(mapper, connection, target):
    """Provide Python-side defaults for UUID PKs and timestamps."""
    now = datetime.now(timezone.utc)
    if hasattr(target, "id") and target.id is None:
        target.id = uuid.uuid4()
    if hasattr(target, "cree_le") and target.cree_le is None:
        target.cree_le = now
    if hasattr(target, "modifie_le") and target.modifie_le is None:
        target.modifie_le = now
    if hasattr(target, "horodatage") and target.horodatage is None:
        target.horodatage = now
    if hasattr(target, "declenchee_le") and target.declenchee_le is None:
        target.declenchee_le = now


# Register the listener for all mapped classes
for _cls in Base.__subclasses__():
    event.listen(_cls, "before_insert", _auto_uuid_and_timestamps)


def _run_async(coro):
    """Run an async coroutine in a new event loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

name_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")),
    min_size=1,
    max_size=20,
).filter(lambda s: s.strip())

category_name_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz_")),
    min_size=3,
    max_size=25,
).filter(lambda s: s.strip() and len(s.strip()) >= 3)

email_st = st.from_regex(r"user[a-z0-9]{4,8}@test\.com", fullmatch=True)

date_naissance_st = st.dates(
    min_value=date(1920, 1, 1),
    max_value=date(2024, 1, 1),
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _create_patient(session: AsyncSession, suffix: str = "") -> Patient:
    """Create a minimal patient record for testing."""
    patient = Patient(
        nom=f"TestNom{suffix}",
        prenom=f"TestPrenom{suffix}",
        date_naissance=date(1990, 1, 1),
        sexe="M",
        motif_consultation="test consultation",
        date_admission=datetime.now(timezone.utc),
        statut_prise_en_charge="en_attente",
    )
    session.add(patient)
    await session.flush()
    return patient


async def _create_user(session: AsyncSession, email: str) -> Utilisateur:
    """Create a minimal user record for testing."""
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


# ---------------------------------------------------------------------------
# 6.3.1 — Property 8: Agrégation épidémiologique correcte
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    n_classifications=st.integers(min_value=1, max_value=20),
    cat_name=category_name_st,
)
def test_property_8_epidemiological_aggregation(n_classifications, cat_name):
    """Feature: tropcare, Property 8: Agrégation épidémiologique correcte

    **Validates: Requirements 2.2**

    For any set of N classifications created for a category within a time
    period, get_aggregated_stats returns exactly N for that category.
    A different category returns 0.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = EpidemiologyService()

        # Create a category
        async with factory() as session:
            cat = await svc.add_category(session, nom=cat_name)
            await session.commit()
            cat_id = cat.id

        # Create N patients and classify each
        for i in range(n_classifications):
            async with factory() as session:
                patient = await _create_patient(session, suffix=str(i))
                await session.commit()
                patient_id = patient.id

            async with factory() as session:
                await svc.classify_case(
                    session,
                    patient_id=patient_id,
                    categorie_id=cat_id,
                )
                await session.commit()

        # Query aggregated stats for the current week
        now = datetime.now(timezone.utc)
        monday = now - timedelta(days=now.weekday())
        monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)
        next_monday = monday + timedelta(days=7)

        async with factory() as session:
            stats = await svc.get_aggregated_stats(
                session,
                categorie_id=cat_id,
                period_start=monday,
                period_end=next_monday,
            )

        assert len(stats) == 1, f"Expected 1 stat entry, got {len(stats)}"
        assert stats[0]["nombre_cas"] == n_classifications, (
            f"Expected {n_classifications} cases, got {stats[0]['nombre_cas']}"
        )

        # Create a second category and verify it returns 0
        async with factory() as session:
            cat2 = await svc.add_category(session, nom=cat_name + "_other")
            await session.commit()
            cat2_id = cat2.id

        async with factory() as session:
            stats2 = await svc.get_aggregated_stats(
                session,
                categorie_id=cat2_id,
                period_start=monday,
                period_end=next_monday,
            )

        assert len(stats2) == 1
        assert stats2[0]["nombre_cas"] == 0, (
            f"Expected 0 cases for other category, got {stats2[0]['nombre_cas']}"
        )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 6.3.2 — Property 9: Déclenchement d'alerte épidémiologique au seuil
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    threshold=st.integers(min_value=1, max_value=20),
    n_classifications=st.integers(min_value=0, max_value=25),
    cat_name=category_name_st,
)
def test_property_9_alert_trigger_at_threshold(threshold, n_classifications, cat_name):
    """Feature: tropcare, Property 9: Déclenchement d'alerte épidémiologique au seuil

    **Validates: Requirements 2.4**

    An alert is triggered if and only if the number of classifications for
    a category in the current week >= threshold.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = EpidemiologyService()

        # Create category
        async with factory() as session:
            cat = await svc.add_category(session, nom=cat_name)
            await session.commit()
            cat_id = cat.id

        # Create SeuilConfiguration with the given threshold
        async with factory() as session:
            seuil = SeuilConfiguration(
                cle="Seuil_Alerte_Épidémiologique",
                valeur=float(threshold),
                valeur_min=1.0,
                valeur_max=100.0,
            )
            session.add(seuil)
            await session.commit()

        # Create classifications
        last_alert = None
        for i in range(n_classifications):
            async with factory() as session:
                patient = await _create_patient(session, suffix=str(i))
                await session.commit()
                patient_id = patient.id

            async with factory() as session:
                _classification, alert = await svc.classify_case(
                    session,
                    patient_id=patient_id,
                    categorie_id=cat_id,
                )
                await session.commit()
                if alert is not None:
                    last_alert = alert

        # Verify alert behavior
        if n_classifications >= threshold:
            assert last_alert is not None, (
                f"Expected alert with {n_classifications} cases >= threshold {threshold}"
            )
            assert last_alert.nombre_cas >= threshold, (
                f"Alert nombre_cas {last_alert.nombre_cas} should be >= threshold {threshold}"
            )
            assert last_alert.periode is not None, "Alert must have a periode"
            # Verify period format YYYY-WNN
            assert "-W" in last_alert.periode, (
                f"Alert periode '{last_alert.periode}' should contain '-W'"
            )
        else:
            assert last_alert is None, (
                f"No alert expected with {n_classifications} cases < threshold {threshold}"
            )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 6.3.3 — Property 10: Gestion des catégories épidémiologiques
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    cat_name=category_name_st,
    new_name=category_name_st,
)
def test_property_10_category_management(cat_name, new_name):
    """Feature: tropcare, Property 10: Gestion des catégories épidémiologiques

    **Validates: Requirements 2.6**

    Categories can be added, modified, deactivated, and reactivated.
    Deactivated categories cannot be used for classification (EPI_002).
    Duplicate category names are rejected (EPI_003).
    """
    # Ensure names are different so rename is meaningful
    assume(cat_name.strip().lower() != new_name.strip().lower())

    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = EpidemiologyService()

        # 1. Add category — verify it's active
        async with factory() as session:
            cat = await svc.add_category(session, nom=cat_name)
            await session.commit()
            cat_id = cat.id
        assert cat.active is True, "New category must be active"
        assert cat.nom == cat_name.strip()

        # 2. Modify the name — verify the change
        async with factory() as session:
            cat = await svc.update_category(session, categorie_id=cat_id, nom=new_name)
            await session.commit()
        assert cat.nom == new_name.strip()

        # 3. Deactivate — verify it's inactive
        async with factory() as session:
            cat = await svc.deactivate_category(session, categorie_id=cat_id)
            await session.commit()
        assert cat.active is False, "Deactivated category must be inactive"

        # 4. Attempt to classify with inactive category → EPI_002
        async with factory() as session:
            patient = await _create_patient(session)
            await session.commit()
            patient_id = patient.id

        async with factory() as session:
            try:
                await svc.classify_case(
                    session,
                    patient_id=patient_id,
                    categorie_id=cat_id,
                )
                await session.commit()
                assert False, "Should have raised EpidemiologyError for inactive category"
            except EpidemiologyError as e:
                assert e.code == "EPI_002", f"Expected EPI_002, got {e.code}"

        # 5. Reactivate — verify it's active again
        async with factory() as session:
            cat = await svc.reactivate_category(session, categorie_id=cat_id)
            await session.commit()
        assert cat.active is True, "Reactivated category must be active"

        # 6. Duplicate name rejection — EPI_003
        async with factory() as session:
            try:
                await svc.add_category(session, nom=new_name)
                await session.commit()
                assert False, "Should have raised EpidemiologyError for duplicate name"
            except EpidemiologyError as e:
                assert e.code == "EPI_003", f"Expected EPI_003, got {e.code}"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 6.3.4 — Property 41: Persistance des notifications jusqu'à acquittement
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    n_notifications=st.integers(min_value=1, max_value=10),
    k_acknowledge=st.integers(min_value=0, max_value=10),
)
def test_property_41_notification_persistence_until_acknowledgment(
    n_notifications, k_acknowledge
):
    """Feature: tropcare, Property 41: Persistance des notifications jusqu'à acquittement

    **Validates: Requirements 2.5**

    Notifications persist in unread list until explicitly acknowledged.
    After acknowledgment, they no longer appear in unread list.
    """
    # Clamp k to not exceed n
    k_acknowledge = min(k_acknowledge, n_notifications)

    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        notif_svc = NotificationService()

        # Create a user
        unique_email = f"user_{uuid.uuid4().hex[:8]}@test.com"
        async with factory() as session:
            user = await _create_user(session, email=unique_email)
            await session.commit()
            user_id = user.id

        # Create N notifications
        notif_ids: list[uuid.UUID] = []
        for i in range(n_notifications):
            async with factory() as session:
                notif = await notif_svc.create_notification(
                    session,
                    utilisateur_id=user_id,
                    type="alerte_epidemio",
                    titre=f"Alerte test {i}",
                    message=f"Message test {i}",
                )
                await session.commit()
                notif_ids.append(notif.id)

        # Verify all N appear in unread notifications
        async with factory() as session:
            unread = await notif_svc.get_unread_notifications(
                session, utilisateur_id=user_id
            )
        assert len(unread) == n_notifications, (
            f"Expected {n_notifications} unread, got {len(unread)}"
        )

        # Acknowledge K of them (mark as read + acknowledge)
        for i in range(k_acknowledge):
            async with factory() as session:
                await notif_svc.mark_as_read(
                    session,
                    notification_id=notif_ids[i],
                    utilisateur_id=user_id,
                )
                await notif_svc.acknowledge_notification(
                    session,
                    notification_id=notif_ids[i],
                    utilisateur_id=user_id,
                )
                await session.commit()

        # Verify exactly N-K remain in unread list
        expected_remaining = n_notifications - k_acknowledge
        async with factory() as session:
            unread = await notif_svc.get_unread_notifications(
                session, utilisateur_id=user_id
            )
        assert len(unread) == expected_remaining, (
            f"Expected {expected_remaining} unread after acknowledging {k_acknowledge}, "
            f"got {len(unread)}"
        )

        # Acknowledge all remaining (mark as read + acknowledge)
        remaining_ids = notif_ids[k_acknowledge:]
        for nid in remaining_ids:
            async with factory() as session:
                await notif_svc.mark_as_read(
                    session,
                    notification_id=nid,
                    utilisateur_id=user_id,
                )
                await notif_svc.acknowledge_notification(
                    session,
                    notification_id=nid,
                    utilisateur_id=user_id,
                )
                await session.commit()

        # Verify unread list is empty
        async with factory() as session:
            unread = await notif_svc.get_unread_notifications(
                session, utilisateur_id=user_id
            )
        assert len(unread) == 0, (
            f"Expected 0 unread after acknowledging all, got {len(unread)}"
        )

        await engine.dispose()

    _run_async(_run())
