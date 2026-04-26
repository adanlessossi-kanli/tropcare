"""Property-based tests for patient management (Tasks 5.3.1–5.3.8).

Uses Hypothesis with an in-memory SQLite async database for isolation.
Each test validates a specific property of the patient management system.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timezone

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.enums import (
    CategorieObservation,
    StatutAnalyse,
    StatutPriseEnCharge,
    TypeAnalyse,
)
from app.db.models import Base, PatientVersion
from app.patients.clinical_service import ClinicalService
from app.patients.service import PatientError, PatientService

# ---------------------------------------------------------------------------
# Async DB fixture helpers (same pattern as test_auth_properties.py)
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
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'")),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip())

sexe_st = st.sampled_from(["M", "F"])

motif_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz ")),
    min_size=3,
    max_size=50,
).filter(lambda s: s.strip())

date_naissance_st = st.dates(
    min_value=date(1920, 1, 1),
    max_value=date(2024, 1, 1),
)

phone_st = st.from_regex(r"\+228[0-9]{8}", fullmatch=True)


# ---------------------------------------------------------------------------
# 5.3.1 — Property 1: Création de patient avec identifiant unique et état initial
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
)
def test_property_1_patient_creation_unique_id_initial_state(
    nom, prenom, date_naissance, sexe, motif
):
    """Feature: tropcare, Property 1: Création de patient avec identifiant unique et état initial

    **Validates: Requirements 1.1, 1.6**

    Creating a patient must return a record with a non-None UUID id,
    statut_prise_en_charge == 'en_attente', date_admission set, version == 1.
    Multiple patients must have unique IDs.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        async with factory() as session:
            p = await svc.create_patient(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=date_naissance,
                sexe=sexe,
                motif_consultation=motif,
            )
            await session.commit()

        assert p.id is not None, "Patient must have a non-None UUID id"
        assert isinstance(p.id, uuid.UUID), "Patient id must be a UUID"
        assert p.statut_prise_en_charge == StatutPriseEnCharge.en_attente.value
        assert p.date_admission is not None, "date_admission must be set"
        assert p.version == 1, "Initial version must be 1"

        # Create a second patient and verify unique IDs
        async with factory() as session:
            p2 = await svc.create_patient(
                session,
                nom="Autre",
                prenom="Patient",
                date_naissance=date(2000, 1, 1),
                sexe="M",
                motif_consultation="test",
            )
            await session.commit()

        assert p.id != p2.id, "Two patients must have different IDs"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.2 — Property 2: Rejet des données patient incomplètes
# ---------------------------------------------------------------------------

_required_fields = ["nom", "prenom", "date_naissance", "sexe", "motif_consultation"]


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    missing_field=st.sampled_from(_required_fields),
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
)
def test_property_2_reject_incomplete_patient_data(
    missing_field, nom, prenom, date_naissance, sexe, motif
):
    """Feature: tropcare, Property 2: Rejet des données patient incomplètes

    **Validates: Requirements 1.4**

    Creating a patient with at least one required field missing must raise
    PatientError with code PAT_002.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        kwargs = {
            "nom": nom,
            "prenom": prenom,
            "date_naissance": date_naissance,
            "sexe": sexe,
            "motif_consultation": motif,
        }
        # Set the missing field to empty/None
        if missing_field == "date_naissance":
            kwargs[missing_field] = None
        else:
            kwargs[missing_field] = ""

        async with factory() as session:
            try:
                await svc.create_patient(session, **kwargs)
                await session.commit()
                assert False, f"Should have raised PatientError for missing {missing_field}"
            except PatientError as e:
                assert e.code == "PAT_002", f"Expected PAT_002, got {e.code}"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.3 — Property 3: Détection de doublons par correspondance multi-critères
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
    phone=phone_st,
)
def test_property_3_duplicate_detection_multi_criteria(
    nom, prenom, date_naissance, sexe, motif, phone
):
    """Feature: tropcare, Property 3: Détection de doublons par correspondance multi-critères

    **Validates: Requirements 1.5**

    A patient matching on >=2 criteria (nom+prenom, date_naissance, telephone)
    must be detected as a duplicate. Matching on only 1 criterion must not.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        # Create the original patient
        async with factory() as session:
            original = await svc.create_patient(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=date_naissance,
                sexe=sexe,
                motif_consultation=motif,
                telephone=phone,
            )
            await session.commit()
            original_id = original.id

        # Search with 2 matching criteria: nom+prenom AND date_naissance
        async with factory() as session:
            dupes = await svc.find_duplicates(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=date_naissance,
                telephone=None,
            )
            dupe_ids = [d.id for d in dupes]
            assert original_id in dupe_ids, (
                "Patient matching on nom+prenom AND date_naissance should be a duplicate"
            )

        # Search with only 1 matching criterion: same nom+prenom but different dob and no phone
        different_dob = date(1900, 1, 1) if date_naissance != date(1900, 1, 1) else date(1900, 1, 2)
        async with factory() as session:
            dupes = await svc.find_duplicates(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=different_dob,
                telephone=None,
            )
            dupe_ids = [d.id for d in dupes]
            assert original_id not in dupe_ids, (
                "Patient matching on only 1 criterion (nom+prenom) should NOT be a duplicate"
            )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.4 — Property 4: Historique des versions après modification
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
    new_phone=phone_st,
)
def test_property_4_version_history_after_update(
    nom, prenom, date_naissance, sexe, motif, new_phone
):
    """Feature: tropcare, Property 4: Historique des versions après modification

    **Validates: Requirements 1.3**

    After updating a patient, a PatientVersion snapshot must be created with
    the PREVIOUS state, and the patient version must be incremented.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        # Create patient
        async with factory() as session:
            patient = await svc.create_patient(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=date_naissance,
                sexe=sexe,
                motif_consultation=motif,
            )
            await session.commit()
            patient_id = patient.id
            original_nom = patient.nom
            original_version = patient.version

        assert original_version == 1

        # Update patient
        async with factory() as session:
            updated = await svc.update_patient(
                session,
                patient_id,
                updates={"telephone": new_phone},
            )
            await session.commit()

        assert updated.version == original_version + 1, "Version must be incremented"

        # Check version snapshot
        async with factory() as session:
            result = await session.execute(
                select(PatientVersion).where(PatientVersion.patient_id == patient_id)
            )
            versions = result.scalars().all()

        assert len(versions) == 1, f"Expected 1 version snapshot, got {len(versions)}"
        snapshot = versions[0]
        assert snapshot.numero_version == original_version
        assert snapshot.donnees_snapshot["nom"] == original_nom
        assert snapshot.donnees_snapshot["version"] == original_version

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.5 — Property 5: Recherche patient retourne les correspondances correctes
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
    phone=phone_st,
)
def test_property_5_patient_search_returns_correct_matches(
    nom, prenom, date_naissance, sexe, motif, phone
):
    """Feature: tropcare, Property 5: Recherche patient retourne les correspondances correctes

    **Validates: Requirements 1.2**

    Searching by name, phone, or UUID must return the correct patients.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        # Create patient
        async with factory() as session:
            patient = await svc.create_patient(
                session,
                nom=nom,
                prenom=prenom,
                date_naissance=date_naissance,
                sexe=sexe,
                motif_consultation=motif,
                telephone=phone,
            )
            await session.commit()
            patient_id = patient.id

        # Search by name
        async with factory() as session:
            results = await svc.search_patients(session, nom)
            result_ids = [r.id for r in results]
            assert patient_id in result_ids, f"Search by nom '{nom}' should find the patient"

        # Search by phone
        async with factory() as session:
            results = await svc.search_patients(session, phone)
            result_ids = [r.id for r in results]
            assert patient_id in result_ids, f"Search by phone '{phone}' should find the patient"

        # Search by UUID
        async with factory() as session:
            results = await svc.search_patients(session, str(patient_id))
            result_ids = [r.id for r in results]
            assert patient_id in result_ids, "Search by UUID should find the patient"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.6 — Property 6: Transitions de statut patient avec métadonnées
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
)
def test_property_6_status_transitions_with_metadata(
    nom, prenom, date_naissance, sexe, motif
):
    """Feature: tropcare, Property 6: Transitions de statut patient avec métadonnées

    **Validates: Requirements 1.10, 1.11, 1.12**

    Valid status transitions must succeed and set the appropriate metadata:
    - en_attente -> en_cours_traitement
    - enregistrer_sortie -> date_sortie and motif_sortie set
    - enregistrer_transfert -> etablissement_destination, date_sortie, motif_sortie set
    - enregistrer_deces -> date_deces set, verrouille_ecriture=True
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        # --- Test sortie (sorti_guerison) ---
        async with factory() as session:
            p1 = await svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            p1_id = p1.id

        # Transition to en_cours_traitement
        async with factory() as session:
            p1 = await svc.transition_status(
                session, p1_id, StatutPriseEnCharge.en_cours_traitement.value
            )
            await session.commit()
        assert p1.statut_prise_en_charge == StatutPriseEnCharge.en_cours_traitement.value

        # Enregistrer sortie
        async with factory() as session:
            p1 = await svc.enregistrer_sortie(
                session, p1_id,
                statut=StatutPriseEnCharge.sorti_guerison.value,
                motif_sortie="Guérison complète",
            )
            await session.commit()
        assert p1.statut_prise_en_charge == StatutPriseEnCharge.sorti_guerison.value
        assert p1.date_sortie is not None, "date_sortie must be set after sortie"
        assert p1.motif_sortie == "Guérison complète"

        # --- Test transfert ---
        async with factory() as session:
            p2 = await svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            p2_id = p2.id

        async with factory() as session:
            await svc.transition_status(
                session, p2_id, StatutPriseEnCharge.en_cours_traitement.value
            )
            await session.commit()

        async with factory() as session:
            p2 = await svc.enregistrer_transfert(
                session, p2_id,
                etablissement_destination="CHU Lomé",
                motif_sortie="Transfert spécialiste",
            )
            await session.commit()
        assert p2.statut_prise_en_charge == StatutPriseEnCharge.transfere.value
        assert p2.etablissement_destination == "CHU Lomé"
        assert p2.date_sortie is not None, "date_sortie must be set after transfert"
        assert p2.motif_sortie == "Transfert spécialiste"

        # --- Test décès ---
        async with factory() as session:
            p3 = await svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            p3_id = p3.id

        async with factory() as session:
            await svc.transition_status(
                session, p3_id, StatutPriseEnCharge.en_cours_traitement.value
            )
            await session.commit()

        deces_dt = datetime.now(timezone.utc)
        async with factory() as session:
            p3 = await svc.enregistrer_deces(
                session, p3_id, date_deces=deces_dt,
            )
            await session.commit()
        assert p3.statut_prise_en_charge == StatutPriseEnCharge.decede.value
        assert p3.date_deces is not None, "date_deces must be set"
        assert p3.verrouille_ecriture is True, "verrouille_ecriture must be True after deces"

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.7 — Property 7: Ajout de données cliniques au dossier patient
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
    type_analyse=st.sampled_from([t.value for t in TypeAnalyse]),
    categorie_obs=st.sampled_from([c.value for c in CategorieObservation]),
    contenu=st.text(min_size=5, max_size=100, alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz "))).filter(lambda s: s.strip()),
)
def test_property_7_clinical_data_addition(
    nom, prenom, date_naissance, sexe, motif, type_analyse, categorie_obs, contenu
):
    """Feature: tropcare, Property 7: Ajout de données cliniques au dossier patient

    **Validates: Requirements 1.7, 1.8**

    Adding a ResultatAnalyse must persist with correct type and statut='en_attente'.
    Adding an ObservationClinique must persist with correct categorie, contenu, and horodatage.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        patient_svc = PatientService()
        clinical_svc = ClinicalService()

        # Create patient
        async with factory() as session:
            patient = await patient_svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            patient_id = patient.id

        # Add resultat analyse
        async with factory() as session:
            resultat = await clinical_svc.add_resultat_analyse(
                session,
                patient_id=patient_id,
                type_analyse=type_analyse,
                description="Test analyse",
                resultats={"valeur": 42},
                date_realisation=date_naissance,
            )
            await session.commit()

        assert resultat.id is not None
        assert resultat.patient_id == patient_id
        assert resultat.type_analyse == type_analyse
        assert resultat.statut == StatutAnalyse.en_attente.value

        # Add observation clinique
        async with factory() as session:
            observation = await clinical_svc.add_observation_clinique(
                session,
                patient_id=patient_id,
                categorie=categorie_obs,
                contenu=contenu,
            )
            await session.commit()

        assert observation.id is not None
        assert observation.patient_id == patient_id
        assert observation.categorie == categorie_obs
        assert observation.contenu == contenu
        assert observation.horodatage is not None

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 5.3.8 — Property 39: Rejet des transitions de statut patient invalides
# ---------------------------------------------------------------------------

_terminal_states = [
    StatutPriseEnCharge.sorti_guerison.value,
    StatutPriseEnCharge.sorti_contre_avis.value,
    StatutPriseEnCharge.transfere.value,
    StatutPriseEnCharge.decede.value,
]

_all_states = [s.value for s in StatutPriseEnCharge]


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    nom=name_st,
    prenom=name_st,
    date_naissance=date_naissance_st,
    sexe=sexe_st,
    motif=motif_st,
    terminal_state=st.sampled_from(_terminal_states),
    target_state=st.sampled_from(_all_states),
)
def test_property_39_reject_invalid_status_transitions(
    nom, prenom, date_naissance, sexe, motif, terminal_state, target_state
):
    """Feature: tropcare, Property 39: Rejet des transitions de statut patient invalides

    **Validates: Requirements 1.13**

    From any terminal state (sorti_guerison, sorti_contre_avis, transfere, decede),
    attempting to transition to any other state must raise PatientError with code PAT_004.
    Also, invalid transitions like en_attente -> sorti_guerison must be rejected.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        svc = PatientService()

        # --- Test: terminal state cannot transition ---
        async with factory() as session:
            p = await svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            pid = p.id

        # Move to en_cours_traitement first
        async with factory() as session:
            await svc.transition_status(
                session, pid, StatutPriseEnCharge.en_cours_traitement.value
            )
            await session.commit()

        # Move to the terminal state
        if terminal_state == StatutPriseEnCharge.decede.value:
            async with factory() as session:
                await svc.enregistrer_deces(
                    session, pid, date_deces=datetime.now(timezone.utc)
                )
                await session.commit()
        elif terminal_state == StatutPriseEnCharge.transfere.value:
            async with factory() as session:
                await svc.enregistrer_transfert(
                    session, pid,
                    etablissement_destination="CHU",
                    motif_sortie="Transfert",
                )
                await session.commit()
        else:
            async with factory() as session:
                await svc.enregistrer_sortie(
                    session, pid,
                    statut=terminal_state,
                    motif_sortie="Sortie",
                )
                await session.commit()

        # Now try to transition from terminal state — must fail with PAT_004
        # (or PAT_003 for decede, since the write lock check fires first)
        async with factory() as session:
            try:
                await svc.transition_status(session, pid, target_state)
                await session.commit()
                assert False, (
                    f"Should have raised PatientError for transition "
                    f"{terminal_state} -> {target_state}"
                )
            except PatientError as e:
                valid_codes = {"PAT_004"}
                if terminal_state == StatutPriseEnCharge.decede.value:
                    valid_codes.add("PAT_003")  # write lock fires before transition check
                assert e.code in valid_codes, f"Expected {valid_codes}, got {e.code}"

        # --- Test: en_attente -> sorti_guerison (skipping en_cours_traitement) ---
        async with factory() as session:
            p2 = await svc.create_patient(
                session, nom=nom, prenom=prenom, date_naissance=date_naissance,
                sexe=sexe, motif_consultation=motif,
            )
            await session.commit()
            p2_id = p2.id

        async with factory() as session:
            try:
                await svc.transition_status(
                    session, p2_id, StatutPriseEnCharge.sorti_guerison.value
                )
                await session.commit()
                assert False, "Should have raised PAT_004 for en_attente -> sorti_guerison"
            except PatientError as e:
                assert e.code == "PAT_004", f"Expected PAT_004, got {e.code}"

        await engine.dispose()

    _run_async(_run())
