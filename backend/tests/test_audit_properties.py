"""Property-based tests for audit logging (Tasks 7.2.1–7.2.2).

Uses Hypothesis with an in-memory SQLite async database for isolation.
Each test validates a specific property of the audit logging system.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.audit.service import AuditService
from app.db.enums import TypeAction
from app.db.models import Base, JournalAudit

# ---------------------------------------------------------------------------
# Async DB fixture helpers (same pattern as test_epidemiology_properties.py)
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

WRITE_ACTIONS = [TypeAction.creation, TypeAction.modification, TypeAction.suppression]

action_kind_st = st.sampled_from(["write", "read", "pipeline"])

write_type_st = st.sampled_from(WRITE_ACTIONS)

# Strategy for a list of mixed audit actions (1–30 actions)
actions_st = st.lists(action_kind_st, min_size=1, max_size=30)

# UUID strategy
uuid_st = st.uuids()

# Correlation ID strategy
correlation_id_st = st.text(
    alphabet=st.sampled_from(list("abcdef0123456789")),
    min_size=8,
    max_size=32,
)

# ---------------------------------------------------------------------------
# 7.2.1 — Property 30: Complétude de la journalisation d'audit
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    actions=actions_st,
    correlation_id=correlation_id_st,
)
def test_property_30_audit_logging_completeness(actions, correlation_id):
    """Feature: tropcare, Property 30: Complétude de la journalisation d'audit

    **Validates: Requirements 9.1, 9.2, 11.7**

    For any combination of write actions (creation, modification, suppression),
    read actions, and pipeline actions on patient entities:
    1. Each log_write call creates an audit entry with the correct fields
    2. Each log_read call creates an audit entry with type_action="lecture"
    3. Each log_pipeline call creates an audit entry with type_action="pipeline"
    4. All entries have a non-null horodatage
    5. The correlation_id is preserved in every entry
    6. The total number of entries equals the total number of log calls made
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = AuditService()

        user_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        created_entries: list[JournalAudit] = []

        # Execute all actions
        for action_kind in actions:
            async with factory() as session:
                if action_kind == "write":
                    # Pick a random write type deterministically from the action index
                    write_type = WRITE_ACTIONS[len(created_entries) % len(WRITE_ACTIONS)]
                    entry = await svc.log_write(
                        session,
                        utilisateur_id=user_id,
                        type_action=write_type,
                        entite_type="patient",
                        entite_id=patient_id,
                        details={"field": "nom", "old": "A", "new": "B"},
                        correlation_id=correlation_id,
                    )
                elif action_kind == "read":
                    entry = await svc.log_read(
                        session,
                        utilisateur_id=user_id,
                        entite_type="patient",
                        entite_id=patient_id,
                        correlation_id=correlation_id,
                    )
                else:  # pipeline
                    entry = await svc.log_pipeline(
                        session,
                        utilisateur_id=user_id,
                        patient_id=patient_id,
                        result="diagnostic_complete",
                        correlation_id=correlation_id,
                    )
                await session.commit()
                created_entries.append(entry)

        # Verify total count
        assert len(created_entries) == len(actions), (
            f"Expected {len(actions)} entries, got {len(created_entries)}"
        )

        # Retrieve all entries from DB and verify
        async with factory() as session:
            all_entries = await svc.get_audit_logs(
                session, limit=len(actions) + 10
            )

        assert len(all_entries) == len(actions), (
            f"Expected {len(actions)} entries in DB, got {len(all_entries)}"
        )

        for entry in all_entries:
            # 4. All entries have a non-null horodatage
            assert entry.horodatage is not None, "horodatage must not be None"

            # 5. correlation_id is preserved
            assert entry.correlation_id == correlation_id, (
                f"Expected correlation_id '{correlation_id}', got '{entry.correlation_id}'"
            )

            # Verify utilisateur_id
            assert entry.utilisateur_id == user_id, (
                f"Expected utilisateur_id {user_id}, got {entry.utilisateur_id}"
            )

            # Verify entite_type is "patient"
            assert entry.entite_type == "patient", (
                f"Expected entite_type 'patient', got '{entry.entite_type}'"
            )

            # Verify entite_id
            assert entry.entite_id == patient_id, (
                f"Expected entite_id {patient_id}, got {entry.entite_id}"
            )

        # Verify action types match
        expected_types = []
        for i, action_kind in enumerate(actions):
            if action_kind == "write":
                expected_types.append(WRITE_ACTIONS[i % len(WRITE_ACTIONS)].value)
            elif action_kind == "read":
                expected_types.append("lecture")
            else:
                expected_types.append("pipeline")

        # all_entries are ordered by horodatage desc, reverse for chronological
        actual_types = [e.type_action for e in reversed(all_entries)]
        assert actual_types == expected_types, (
            f"Action types mismatch: expected {expected_types}, got {actual_types}"
        )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 7.2.2 — Property 31: Filtrage des journaux d'audit
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    n_users=st.integers(min_value=2, max_value=4),
    n_patients=st.integers(min_value=2, max_value=4),
    n_entries_per_combo=st.integers(min_value=1, max_value=3),
)
def test_property_31_audit_log_filtering(n_users, n_patients, n_entries_per_combo):
    """Feature: tropcare, Property 31: Filtrage des journaux d'audit

    **Validates: Requirements 9.4**

    For any set of audit entries with varying utilisateur_id, entite_id,
    type_action, and horodatage:
    1. Filtering by utilisateur_id returns only entries for that user
    2. Filtering by patient_id returns only entries for that patient
    3. Filtering by type_action returns only entries of that type
    4. Filtering by date range returns only entries within that range
    5. Combining multiple filters returns the intersection
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = AuditService()

        user_ids = [uuid.uuid4() for _ in range(n_users)]
        patient_ids = [uuid.uuid4() for _ in range(n_patients)]
        action_types = [TypeAction.creation, TypeAction.lecture, TypeAction.modification]

        # Create entries with diverse attributes
        # Use naive datetimes since SQLite returns naive datetimes
        all_created: list[dict] = []
        base_time = datetime(2024, 6, 1, 12, 0, 0)

        entry_index = 0
        for uid in user_ids:
            for pid in patient_ids:
                for at in action_types:
                    for _ in range(n_entries_per_combo):
                        ts = base_time + timedelta(hours=entry_index)
                        async with factory() as session:
                            entry = JournalAudit(
                                utilisateur_id=uid,
                                type_action=at.value,
                                entite_type="patient",
                                entite_id=pid,
                                details=None,
                                correlation_id=f"corr-{entry_index}",
                                horodatage=ts,
                            )
                            session.add(entry)
                            await session.flush()
                            all_created.append({
                                "utilisateur_id": uid,
                                "entite_id": pid,
                                "type_action": at.value,
                                "horodatage": ts,
                                "id": entry.id,
                            })
                            await session.commit()
                        entry_index += 1

        total = len(all_created)
        high_limit = total + 10

        # 1. Filter by utilisateur_id
        target_user = user_ids[0]
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session, utilisateur_id=target_user, limit=high_limit
            )
        expected_count = sum(1 for e in all_created if e["utilisateur_id"] == target_user)
        assert len(filtered) == expected_count, (
            f"Filter by user: expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert e.utilisateur_id == target_user

        # 2. Filter by patient_id
        target_patient = patient_ids[0]
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session, patient_id=target_patient, limit=high_limit
            )
        expected_count = sum(1 for e in all_created if e["entite_id"] == target_patient)
        assert len(filtered) == expected_count, (
            f"Filter by patient: expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert e.entite_id == target_patient

        # 3. Filter by type_action
        target_action = "lecture"
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session, type_action=target_action, limit=high_limit
            )
        expected_count = sum(1 for e in all_created if e["type_action"] == target_action)
        assert len(filtered) == expected_count, (
            f"Filter by action: expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert e.type_action == target_action

        # 4. Filter by date range
        # Pick a range that covers roughly the middle third of entries
        range_start = base_time + timedelta(hours=entry_index // 3)
        range_end = base_time + timedelta(hours=2 * entry_index // 3)
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session, date_debut=range_start, date_fin=range_end, limit=high_limit
            )
        expected_count = sum(
            1 for e in all_created
            if range_start <= e["horodatage"] <= range_end
        )
        assert len(filtered) == expected_count, (
            f"Filter by date range: expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert range_start <= e.horodatage <= range_end

        # 5. Combining multiple filters (user + action type)
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session,
                utilisateur_id=target_user,
                type_action=target_action,
                limit=high_limit,
            )
        expected_count = sum(
            1 for e in all_created
            if e["utilisateur_id"] == target_user and e["type_action"] == target_action
        )
        assert len(filtered) == expected_count, (
            f"Combined filter (user+action): expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert e.utilisateur_id == target_user
            assert e.type_action == target_action

        # Combined: user + patient + date range
        async with factory() as session:
            filtered = await svc.get_audit_logs(
                session,
                utilisateur_id=target_user,
                patient_id=target_patient,
                date_debut=range_start,
                date_fin=range_end,
                limit=high_limit,
            )
        expected_count = sum(
            1 for e in all_created
            if e["utilisateur_id"] == target_user
            and e["entite_id"] == target_patient
            and range_start <= e["horodatage"] <= range_end
        )
        assert len(filtered) == expected_count, (
            f"Combined filter (user+patient+date): expected {expected_count}, got {len(filtered)}"
        )
        for e in filtered:
            assert e.utilisateur_id == target_user
            assert e.entite_id == target_patient
            assert range_start <= e.horodatage <= range_end

        await engine.dispose()

    _run_async(_run())
