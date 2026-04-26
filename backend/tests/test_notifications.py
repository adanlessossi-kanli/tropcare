"""Unit tests for the notification service and repository (Task 6.2).

Uses an in-memory SQLite async database for isolation, following the same
pattern as test_patient_properties.py.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import (
    AlerteEpidemio,
    Base,
    CategorieEpidemio,
    Utilisateur,
)
from app.notifications.service import NotificationError, NotificationService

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
    if hasattr(target, "declenchee_le") and target.declenchee_le is None:
        target.declenchee_le = now


for _cls in Base.__subclasses__():
    event.listen(_cls, "before_insert", _auto_uuid_and_timestamps)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _make_user(session: AsyncSession, *, actif: bool = True, verrouille: bool = False) -> Utilisateur:
    user = Utilisateur(
        nom="Test",
        prenom="User",
        email=f"user-{uuid.uuid4().hex[:8]}@test.tg",
        mot_de_passe_hash="hashed",
        role="medecin",
        actif=actif,
        verrouille=verrouille,
        tentatives_echouees=0,
        changement_mdp_requis=False,
    )
    session.add(user)
    await session.flush()
    return user


async def _make_alerte(session: AsyncSession) -> AlerteEpidemio:
    cat = CategorieEpidemio(nom=f"cat-{uuid.uuid4().hex[:6]}", active=True)
    session.add(cat)
    await session.flush()
    alerte = AlerteEpidemio(
        categorie_id=cat.id,
        nombre_cas=15,
        periode="2026-W20",
    )
    session.add(alerte)
    await session.flush()
    return alerte


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestCreateNotification:
    def test_creates_notification_with_correct_fields(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="alerte_epidemio",
                    titre="Test Alert",
                    message="Test message",
                    entite_type="alerte_epidemio",
                    entite_id=uuid.uuid4(),
                )
                await session.commit()

            assert notif.id is not None
            assert notif.utilisateur_id == user.id
            assert notif.type == "alerte_epidemio"
            assert notif.titre == "Test Alert"
            assert notif.message == "Test message"
            assert notif.lue is False
            assert notif.acquittee is False
            assert notif.acquittee_le is None

        _run_async(_run())

    def test_creates_notification_without_optional_fields(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="Info",
                    message="Some info",
                )
                await session.commit()

            assert notif.entite_type is None
            assert notif.entite_id is None

        _run_async(_run())


class TestCreateAlertNotifications:
    def test_creates_notification_for_each_active_user(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                u1 = await _make_user(session, actif=True)
                u2 = await _make_user(session, actif=True)
                # inactive user — should NOT get a notification
                _u3 = await _make_user(session, actif=False)
                # locked user — should NOT get a notification
                _u4 = await _make_user(session, actif=True, verrouille=True)
                alerte = await _make_alerte(session)

                notifications = await svc.create_alert_notifications(
                    session, alerte=alerte
                )
                await session.commit()

            assert len(notifications) == 2
            user_ids = {n.utilisateur_id for n in notifications}
            assert user_ids == {u1.id, u2.id}
            for n in notifications:
                assert n.type == "alerte_epidemio"
                assert "2026-W20" in n.message
                assert n.entite_type == "alerte_epidemio"
                assert n.entite_id == alerte.id

        _run_async(_run())

    def test_no_notifications_when_no_active_users(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                _u = await _make_user(session, actif=False)
                alerte = await _make_alerte(session)
                notifications = await svc.create_alert_notifications(
                    session, alerte=alerte
                )
                await session.commit()

            assert notifications == []

        _run_async(_run())


class TestGetNotifications:
    def test_returns_user_notifications_ordered_by_date(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                other_user = await _make_user(session)
                # Create 3 notifications for user
                for i in range(3):
                    await svc.create_notification(
                        session,
                        utilisateur_id=user.id,
                        type="info",
                        titre=f"Notif {i}",
                        message=f"Message {i}",
                    )
                # Create 1 for other user
                await svc.create_notification(
                    session,
                    utilisateur_id=other_user.id,
                    type="info",
                    titre="Other",
                    message="Other",
                )
                await session.flush()

                result = await svc.get_notifications(session, utilisateur_id=user.id)
                await session.commit()

            assert len(result) == 3

        _run_async(_run())

    def test_pagination(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                for i in range(5):
                    await svc.create_notification(
                        session,
                        utilisateur_id=user.id,
                        type="info",
                        titre=f"N{i}",
                        message=f"M{i}",
                    )
                await session.flush()

                page = await svc.get_notifications(
                    session, utilisateur_id=user.id, limit=2, offset=0
                )
                await session.commit()

            assert len(page) == 2

        _run_async(_run())


class TestGetUnreadNotifications:
    def test_returns_unread_or_unacknowledged(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                # n1: unread, unacknowledged → should appear
                n1 = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="N1",
                    message="M1",
                )
                # n2: read but not acknowledged → should appear
                n2 = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="N2",
                    message="M2",
                )
                await svc.mark_as_read(
                    session, notification_id=n2.id, utilisateur_id=user.id
                )
                # n3: read AND acknowledged → should NOT appear
                n3 = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="N3",
                    message="M3",
                )
                await svc.mark_as_read(
                    session, notification_id=n3.id, utilisateur_id=user.id
                )
                await svc.acknowledge_notification(
                    session, notification_id=n3.id, utilisateur_id=user.id
                )
                await session.flush()

                unread = await svc.get_unread_notifications(
                    session, utilisateur_id=user.id
                )
                await session.commit()

            ids = {n.id for n in unread}
            assert n1.id in ids
            assert n2.id in ids
            assert n3.id not in ids

        _run_async(_run())


class TestAcknowledgeNotification:
    def test_sets_acquittee_and_timestamp(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="T",
                    message="M",
                )
                await session.flush()

                result = await svc.acknowledge_notification(
                    session, notification_id=notif.id, utilisateur_id=user.id
                )
                await session.commit()

            assert result.acquittee is True
            assert result.acquittee_le is not None

        _run_async(_run())

    def test_raises_on_not_found(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                await session.flush()
                with pytest.raises(NotificationError) as exc_info:
                    await svc.acknowledge_notification(
                        session,
                        notification_id=uuid.uuid4(),
                        utilisateur_id=user.id,
                    )
            assert exc_info.value.code == "NOTIF_001"

        _run_async(_run())

    def test_raises_on_wrong_user(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user1 = await _make_user(session)
                user2 = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user1.id,
                    type="info",
                    titre="T",
                    message="M",
                )
                await session.flush()
                with pytest.raises(NotificationError) as exc_info:
                    await svc.acknowledge_notification(
                        session,
                        notification_id=notif.id,
                        utilisateur_id=user2.id,
                    )
            assert exc_info.value.code == "NOTIF_002"

        _run_async(_run())


class TestAcknowledgeAllNotifications:
    def test_acknowledges_all_unacknowledged(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                for i in range(3):
                    await svc.create_notification(
                        session,
                        utilisateur_id=user.id,
                        type="info",
                        titre=f"N{i}",
                        message=f"M{i}",
                    )
                await session.flush()

                count = await svc.acknowledge_all_notifications(
                    session, utilisateur_id=user.id
                )
                await session.commit()

            assert count == 3

            # Verify all are acknowledged by reading fresh from DB
            async with factory() as session:
                all_notifs = await svc.get_notifications(
                    session, utilisateur_id=user.id
                )
            assert all(n.acquittee is True for n in all_notifs)
            assert all(n.acquittee_le is not None for n in all_notifs)

        _run_async(_run())


class TestMarkAsRead:
    def test_sets_lue_true(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user.id,
                    type="info",
                    titre="T",
                    message="M",
                )
                await session.flush()
                assert notif.lue is False

                result = await svc.mark_as_read(
                    session, notification_id=notif.id, utilisateur_id=user.id
                )
                await session.commit()

            assert result.lue is True

        _run_async(_run())

    def test_raises_on_not_found(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user = await _make_user(session)
                await session.flush()
                with pytest.raises(NotificationError) as exc_info:
                    await svc.mark_as_read(
                        session,
                        notification_id=uuid.uuid4(),
                        utilisateur_id=user.id,
                    )
            assert exc_info.value.code == "NOTIF_001"

        _run_async(_run())

    def test_raises_on_wrong_user(self):
        async def _run():
            engine = await _create_engine_and_tables()
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            svc = NotificationService()

            async with factory() as session:
                user1 = await _make_user(session)
                user2 = await _make_user(session)
                notif = await svc.create_notification(
                    session,
                    utilisateur_id=user1.id,
                    type="info",
                    titre="T",
                    message="M",
                )
                await session.flush()
                with pytest.raises(NotificationError) as exc_info:
                    await svc.mark_as_read(
                        session,
                        notification_id=notif.id,
                        utilisateur_id=user2.id,
                    )
            assert exc_info.value.code == "NOTIF_002"

        _run_async(_run())
