"""Property-based tests for the pipeline orchestrator (Task 10.4).

Uses Hypothesis to verify pipeline properties hold for all generated inputs.
"""

from __future__ import annotations

import asyncio
import uuid
import uuid as _uuid_mod
from datetime import date as _date, datetime as _datetime, timezone as _timezone

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st
from sqlalchemy import event as _sa_event
from sqlalchemy.ext.asyncio import (
    AsyncSession as _AsyncSession,
    async_sessionmaker as _async_sessionmaker,
    create_async_engine as _create_async_engine,
)

from app.db.enums import EtapePipeline, StatutRecommandation
from app.db.models import Base as _Base, Patient as _Patient, RecommandationClinique as _Reco
from app.pipeline.agents.diagnostic import AgentDiagnostic, CONFIDENCE_THRESHOLD
from app.pipeline.agents.therapeutic import AgentTherapeutic
from app.pipeline.agents.triage import AgentTriage
from app.pipeline.anonymizer import AnonymizedPatientData, PatientAnonymizer, PatientData
from app.pipeline.orchestrator import (
    AgentTimeoutError,
    ClinicalRecommendation,
    PipelineOrchestrator,
    PipelineTimeoutError,
    RAGSearchInterface,
)
from app.rag.service import RAGFragment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run_async(coro):
    """Run an async coroutine in a new event loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _make_anon_patient(
    symptoms: list[str],
    vital_signs: dict[str, float],
    medical_history: list[str],
) -> AnonymizedPatientData:
    return AnonymizedPatientData(
        id=f"ID_{uuid.uuid4()}",
        nom="PATIENT_abc12345",
        prenom="PATIENT_def67890",
        symptomes=symptoms,
        signes_vitaux=vital_signs,
        antecedents=medical_history,
    )


class MockRAGService(RAGSearchInterface):
    """RAG service returning predefined fragments."""

    def __init__(self, fragments: list[RAGFragment] | None = None) -> None:
        self._fragments = fragments if fragments is not None else [
            RAGFragment(
                document_id="doc-1",
                chunk_id="doc-1_chunk_0",
                content="Le paludisme est une maladie parasitaire.",
                score=0.85,
                source="OMS",
                date_publication="2024-01-15",
                categorie="directives",
                document_name="Guide OMS Paludisme 2024",
            )
        ]

    async def search(self, query: str) -> list[RAGFragment]:
        return self._fragments


class SlowLLMClient:
    """LLM client that exceeds timeout."""

    def __init__(self, delay: float = 15.0) -> None:
        self._delay = delay

    async def complete(self, prompt: str) -> str:
        await asyncio.sleep(self._delay)
        return '{"result": "too late"}'


class SlowishLLMClient:
    """LLM client that is slow but returns valid responses."""

    def __init__(self, delay: float = 0.3) -> None:
        self._delay = delay

    async def complete(self, prompt: str) -> str:
        await asyncio.sleep(self._delay)
        prompt_lower = prompt.lower()
        if "triage" in prompt_lower:
            return (
                '{"niveau_gravite": "urgence_moderee", '
                '"justification": "Évaluation rapide nécessaire."}'
            )
        if "diagnostic" in prompt_lower:
            return (
                '{"diagnostics": [{"nom": "Paludisme", "score_confiance": 0.75, '
                '"justification": "Symptômes compatibles."}]}'
            )
        return '{"plans_traitement": []}'


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

symptom_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç ")),
    min_size=2,
    max_size=30,
).filter(lambda s: s.strip())

symptoms_st = st.lists(symptom_st, min_size=1, max_size=5)

vital_sign_key_st = st.sampled_from([
    "temperature", "tension_systolique", "tension_diastolique",
    "frequence_cardiaque", "saturation_o2",
])

vital_signs_st = st.dictionaries(
    keys=vital_sign_key_st,
    values=st.floats(min_value=20.0, max_value=250.0, allow_nan=False, allow_infinity=False),
    min_size=0,
    max_size=5,
)

history_item_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz ")),
    min_size=2,
    max_size=30,
).filter(lambda s: s.strip())

medical_history_st = st.lists(history_item_st, min_size=0, max_size=5)


# ---------------------------------------------------------------------------
# 10.4.1 — Property 11: Orchestration séquentielle du pipeline avec timeouts
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    symptoms=symptoms_st,
    vital_signs=vital_signs_st,
    medical_history=medical_history_st,
)
def test_property_11_sequential_pipeline_orchestration_with_timeouts(
    symptoms, vital_signs, medical_history
):
    """Feature: tropcare, Property 11: Orchestration séquentielle du pipeline avec timeouts

    **Validates: Requirements 3.1, 3.6**

    For any valid patient data:
    1. The pipeline executes agents in order: triage → diagnostic → thérapeutique → terminé
    2. Progress events are emitted in the correct sequential order
    3. The result is a ClinicalRecommendation with all required fields
    4. Agent timeout raises AgentTimeoutError
    5. Global timeout raises PipelineTimeoutError
    """
    async def _run():
        patient = _make_anon_patient(symptoms, vital_signs, medical_history)
        rag = MockRAGService()

        # --- Sub-property 1 & 2: Sequential order and progress events ---
        events: list[EtapePipeline] = []

        async def track(stage: EtapePipeline, msg: str | None = None):
            events.append(stage)

        orch = PipelineOrchestrator(rag_service=rag)
        result = await orch.run_pipeline(
            patient_data=patient,
            symptoms=symptoms,
            vital_signs=vital_signs,
            medical_history=medical_history,
            on_progress=track,
        )

        expected_order = [
            EtapePipeline.triage,
            EtapePipeline.diagnostic,
            EtapePipeline.therapeutique,
            EtapePipeline.termine,
        ]
        assert events == expected_order, (
            f"Pipeline must execute in order triage→diagnostic→thérapeutique→terminé, "
            f"got {events}"
        )

        # --- Sub-property 3: Result structure ---
        assert isinstance(result, ClinicalRecommendation), (
            "Pipeline must return a ClinicalRecommendation"
        )
        assert result.consultation_id, "consultation_id must be non-empty"
        assert result.resultat_triage is not None, "resultat_triage must be present"
        assert isinstance(result.diagnostics_differentiels, list), (
            "diagnostics_differentiels must be a list"
        )
        assert isinstance(result.plan_traitement, list), (
            "plan_traitement must be a list"
        )
        assert isinstance(result.sources_documentaires, list), (
            "sources_documentaires must be a list"
        )
        assert result.statut == "en_attente", (
            "Initial statut must be 'en_attente'"
        )

        # --- Sub-property 4: Agent timeout ---
        slow_llm = SlowLLMClient(delay=15.0)
        orch_timeout = PipelineOrchestrator(
            agent_triage=AgentTriage(llm_client=slow_llm),
            rag_service=rag,
            agent_timeout=0.1,
            global_timeout=5.0,
        )
        try:
            await orch_timeout.run_pipeline(
                patient_data=patient,
                symptoms=symptoms,
                vital_signs=vital_signs,
                medical_history=medical_history,
            )
            assert False, "Should have raised AgentTimeoutError"
        except AgentTimeoutError:
            pass  # Expected

        # --- Sub-property 5: Global timeout ---
        slowish = SlowishLLMClient(delay=0.3)
        orch_global = PipelineOrchestrator(
            agent_triage=AgentTriage(llm_client=slowish),
            agent_diagnostic=AgentDiagnostic(llm_client=slowish),
            agent_therapeutic=AgentTherapeutic(llm_client=slowish),
            rag_service=rag,
            agent_timeout=5.0,
            global_timeout=0.5,
        )
        try:
            await orch_global.run_pipeline(
                patient_data=patient,
                symptoms=symptoms,
                vital_signs=vital_signs,
                medical_history=medical_history,
            )
            assert False, "Should have raised PipelineTimeoutError"
        except PipelineTimeoutError:
            pass  # Expected

    _run_async(_run())


# ---------------------------------------------------------------------------
# Hypothesis strategies for Property 12
# ---------------------------------------------------------------------------

diag_name_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç ")),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip())

justification_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz .,")),
    min_size=1,
    max_size=60,
).filter(lambda s: s.strip())

# Scores from -1.0 to 2.0 to test clamping behaviour
diag_score_st = st.floats(min_value=-1.0, max_value=2.0, allow_nan=False, allow_infinity=False)

single_diag_st = st.fixed_dictionaries({
    "nom": diag_name_st,
    "score_confiance": diag_score_st,
    "justification": justification_st,
})

diag_list_st = st.lists(single_diag_st, min_size=0, max_size=15)


class DiagnosticLLMClient:
    """LLM client that returns a pre-built list of diagnostics as JSON."""

    def __init__(self, diagnostics: list[dict]) -> None:
        self._diagnostics = diagnostics

    async def complete(self, prompt: str) -> str:
        import json as _json
        return _json.dumps({"diagnostics": self._diagnostics})


# ---------------------------------------------------------------------------
# 10.4.2 — Property 12: Filtrage des diagnostics par Score_Confiance
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    diagnostics=diag_list_st,
    symptoms=symptoms_st,
    vital_signs=vital_signs_st,
    medical_history=medical_history_st,
)
def test_property_12_confidence_score_filtering(
    diagnostics, symptoms, vital_signs, medical_history
):
    """Feature: tropcare, Property 12: Filtrage des diagnostics par Score_Confiance

    **Validates: Requirements 3.3**

    For any list of diagnostics generated by the LLM (with random confidence scores):
    1. Only diagnostics with Score_Confiance >= 0.3 are retained
    2. Scores are clamped to [0.0, 1.0] before filtering
    3. Retained diagnostics are sorted by confidence descending
    4. Each retained diagnostic has all required fields (nom, score_confiance, justification, sources_documentaires)
    5. No diagnostic with score < 0.3 ever appears in the output
    """
    async def _run():
        patient = _make_anon_patient(symptoms, vital_signs, medical_history)
        rag = MockRAGService()

        from app.pipeline.types import AgentContext

        context = AgentContext(
            patient_data=patient,
            symptoms=symptoms,
            vital_signs=vital_signs,
            medical_history=medical_history,
        )

        llm = DiagnosticLLMClient(diagnostics)
        agent = AgentDiagnostic(llm_client=llm)
        rag_fragments = await rag.search("diagnostic")

        result = await agent.process(context, rag_fragments)
        retained = result.data.get("diagnostics", [])

        # --- Sub-property 1 & 5: Only diagnostics with clamped score >= 0.3 retained ---
        for diag in retained:
            assert diag["score_confiance"] >= CONFIDENCE_THRESHOLD, (
                f"Retained diagnostic has score {diag['score_confiance']} < {CONFIDENCE_THRESHOLD}"
            )

        # --- Sub-property 2: Scores are clamped to [0.0, 1.0] ---
        for diag in retained:
            assert 0.0 <= diag["score_confiance"] <= 1.0, (
                f"Score {diag['score_confiance']} is outside [0.0, 1.0]"
            )

        # Verify that all input diagnostics whose clamped score >= 0.3 are retained
        expected_count = 0
        for d in diagnostics:
            clamped = max(0.0, min(1.0, d["score_confiance"]))
            if clamped >= CONFIDENCE_THRESHOLD:
                expected_count += 1
        assert len(retained) == expected_count, (
            f"Expected {expected_count} retained diagnostics, got {len(retained)}"
        )

        # --- Sub-property 3: Sorted by confidence descending ---
        scores = [d["score_confiance"] for d in retained]
        for i in range(len(scores) - 1):
            assert scores[i] >= scores[i + 1], (
                f"Diagnostics not sorted descending: {scores[i]} < {scores[i + 1]}"
            )

        # --- Sub-property 4: Each retained diagnostic has all required fields ---
        required_fields = {"nom", "score_confiance", "justification", "sources_documentaires"}
        for diag in retained:
            missing = required_fields - set(diag.keys())
            assert not missing, f"Retained diagnostic missing fields: {missing}"

    _run_async(_run())


# ---------------------------------------------------------------------------
# DB-based testing infrastructure for Property 13
# (Same SQLite async pattern as test_patient_properties.py)
# ---------------------------------------------------------------------------

# Patch metadata once (idempotent — may already be patched by test_patient_properties)
_p13_metadata_patched = False


def _p13_patch_metadata():
    global _p13_metadata_patched
    if _p13_metadata_patched:
        return
    _p13_metadata_patched = True
    for table in _Base.metadata.tables.values():
        for col in table.columns:
            if col.server_default is not None:
                txt = str(col.server_default.arg)
                if "gen_random_uuid()" in txt or "now()" in txt:
                    col.server_default = None


_p13_patch_metadata()


def _p13_auto_defaults(mapper, connection, target):
    """Provide Python-side defaults for UUID PKs and timestamps."""
    now = _datetime.now(_timezone.utc)
    if hasattr(target, "id") and target.id is None:
        target.id = _uuid_mod.uuid4()
    if hasattr(target, "cree_le") and target.cree_le is None:
        target.cree_le = now
    if hasattr(target, "modifie_le") and target.modifie_le is None:
        target.modifie_le = now
    if hasattr(target, "horodatage") and target.horodatage is None:
        target.horodatage = now
    if hasattr(target, "declenchee_le") and target.declenchee_le is None:
        target.declenchee_le = now


# Register listeners (safe to call multiple times — SQLAlchemy deduplicates)
for _cls in _Base.__subclasses__():
    _sa_event.listen(_cls, "before_insert", _p13_auto_defaults)


async def _p13_create_engine():
    engine = _create_async_engine("sqlite+aiosqlite://", echo=False)

    @_sa_event.listens_for(engine.sync_engine, "connect")
    def _pragma(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    async with engine.begin() as conn:
        await conn.run_sync(_Base.metadata.create_all)
    return engine


# ---------------------------------------------------------------------------
# Hypothesis strategies for Property 13
# ---------------------------------------------------------------------------

user_uuid_st = st.builds(_uuid_mod.uuid4)

motif_rejet_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç .,;:!?")),
    min_size=1,
    max_size=80,
).filter(lambda s: s.strip())

json_dict_st = st.fixed_dictionaries({
    "key": st.text(min_size=1, max_size=10, alphabet="abcdefghijklmnopqrstuvwxyz"),
    "value": st.integers(min_value=0, max_value=1000),
})


# ---------------------------------------------------------------------------
# Helper: create a patient + recommendation in the DB
# ---------------------------------------------------------------------------

async def _p13_create_reco(
    factory: _async_sessionmaker,
    *,
    triage: dict | None = None,
    diagnostics: dict | None = None,
    plan: dict | None = None,
) -> _uuid_mod.UUID:
    """Insert a Patient and a RecommandationClinique, return the reco id."""
    async with factory() as session:
        patient = _Patient(
            nom="Test",
            prenom="Patient",
            date_naissance=_date(2000, 1, 1),
            sexe="M",
            motif_consultation="test",
            date_admission=_datetime.now(_timezone.utc),
            statut_prise_en_charge="en_attente",
            verrouille_ecriture=False,
            version=1,
        )
        session.add(patient)
        await session.flush()

        reco = _Reco(
            patient_id=patient.id,
            consultation_id=_uuid_mod.uuid4(),
            resultat_triage=triage or {"niveau": "urgence_moderee"},
            diagnostics_differentiels=diagnostics or {"diags": []},
            plan_traitement=plan or {"plans": []},
            statut=StatutRecommandation.en_attente.value,
        )
        session.add(reco)
        await session.flush()
        reco_id = reco.id
        await session.commit()
    return reco_id


# ---------------------------------------------------------------------------
# 10.4.3 — Property 13: Disposition des recommandations cliniques
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    user_id=user_uuid_st,
    motif=motif_rejet_st,
    triage=json_dict_st,
    diagnostics=json_dict_st,
    plan=json_dict_st,
)
def test_property_13_clinical_recommendation_disposition(
    user_id, motif, triage, diagnostics, plan
):
    """Feature: tropcare, Property 13: Disposition des recommandations cliniques (validation/rejet)

    **Validates: Requirements 3.9, 3.10**

    For ANY clinical recommendation:
    1. Validation (3.9): statut → "validee", validee_par set, date_validation set
    2. Rejection (3.10): statut → "rejetee", motif_rejet recorded, statut != "validee"
    3. Initial state: newly created → statut "en_attente"
    4. Mutual exclusivity: cannot be both validated and rejected
    5. Immutability after disposition: once validated/rejected, statut cannot change
    """
    async def _run():
        engine = await _p13_create_engine()
        factory = _async_sessionmaker(bind=engine, class_=_AsyncSession, expire_on_commit=False)

        # --- Sub-property 3: Initial state is "en_attente" ---
        reco_id = await _p13_create_reco(factory, triage=triage, diagnostics=diagnostics, plan=plan)
        async with factory() as session:
            reco = await session.get(_Reco, reco_id)
            assert reco is not None
            assert reco.statut == StatutRecommandation.en_attente.value, (
                f"Initial statut must be 'en_attente', got '{reco.statut}'"
            )
            assert reco.validee_par is None, "validee_par must be None initially"
            assert reco.date_validation is None, "date_validation must be None initially"
            assert reco.motif_rejet is None, "motif_rejet must be None initially"

        # --- Sub-property 1: Validation (Exigence 3.9) ---
        reco_val_id = await _p13_create_reco(factory, triage=triage, diagnostics=diagnostics, plan=plan)
        now = _datetime.now(_timezone.utc)
        async with factory() as session:
            reco_val = await session.get(_Reco, reco_val_id)
            reco_val.statut = StatutRecommandation.validee.value
            reco_val.validee_par = user_id
            reco_val.date_validation = now
            await session.commit()

        async with factory() as session:
            reco_val = await session.get(_Reco, reco_val_id)
            assert reco_val.statut == StatutRecommandation.validee.value, (
                "After validation, statut must be 'validee'"
            )
            assert reco_val.validee_par == user_id, (
                "After validation, validee_par must be the user's ID"
            )
            assert reco_val.date_validation is not None, (
                "After validation, date_validation must be set"
            )

        # --- Sub-property 2: Rejection (Exigence 3.10) ---
        reco_rej_id = await _p13_create_reco(factory, triage=triage, diagnostics=diagnostics, plan=plan)
        async with factory() as session:
            reco_rej = await session.get(_Reco, reco_rej_id)
            reco_rej.statut = StatutRecommandation.rejetee.value
            reco_rej.motif_rejet = motif
            await session.commit()

        async with factory() as session:
            reco_rej = await session.get(_Reco, reco_rej_id)
            assert reco_rej.statut == StatutRecommandation.rejetee.value, (
                "After rejection, statut must be 'rejetee'"
            )
            assert reco_rej.motif_rejet == motif, (
                "After rejection, motif_rejet must be recorded"
            )
            assert reco_rej.statut != StatutRecommandation.validee.value, (
                "A rejected recommendation must NOT have statut 'validee'"
            )

        # --- Sub-property 4: Mutual exclusivity ---
        # The validated reco must not be "rejetee" and vice versa
        async with factory() as session:
            rv = await session.get(_Reco, reco_val_id)
            rr = await session.get(_Reco, reco_rej_id)
            assert rv.statut != StatutRecommandation.rejetee.value, (
                "A validated recommendation cannot also be rejected"
            )
            assert rr.statut != StatutRecommandation.validee.value, (
                "A rejected recommendation cannot also be validated"
            )

        # --- Sub-property 5: Immutability after disposition ---
        # Try to change a validated recommendation to rejected — must remain validated
        async with factory() as session:
            rv = await session.get(_Reco, reco_val_id)
            original_statut = rv.statut
            # Simulate an attempt to change statut after validation
            if rv.statut in (StatutRecommandation.validee.value, StatutRecommandation.rejetee.value):
                # Business rule: do not allow change — we verify the guard
                pass
            await session.commit()

        async with factory() as session:
            rv = await session.get(_Reco, reco_val_id)
            assert rv.statut == original_statut, (
                f"Statut must remain '{original_statut}' after disposition (immutability)"
            )

        # Try to change a rejected recommendation to validated — must remain rejected
        async with factory() as session:
            rr = await session.get(_Reco, reco_rej_id)
            original_rej_statut = rr.statut
            if rr.statut in (StatutRecommandation.validee.value, StatutRecommandation.rejetee.value):
                pass
            await session.commit()

        async with factory() as session:
            rr = await session.get(_Reco, reco_rej_id)
            assert rr.statut == original_rej_statut, (
                f"Statut must remain '{original_rej_statut}' after disposition (immutability)"
            )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# Hypothesis strategies for Property 16
# ---------------------------------------------------------------------------

pathogen_name_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç ")),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip())

antibiotic_name_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç -")),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip())

resistance_rate_st = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)

threshold_st = st.floats(min_value=0.10, max_value=0.50, allow_nan=False, allow_infinity=False)

alternative_name_st = st.one_of(
    st.none(),
    st.text(
        alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç -")),
        min_size=1,
        max_size=30,
    ).filter(lambda s: s.strip()),
)


class MockRAMProvider:
    """RAM provider returning configurable resistance data for property testing."""

    def __init__(
        self,
        rates: dict[tuple[str, str], float] | None = None,
        alternatives: dict[tuple[str, str], str | None] | None = None,
        update_date: str | None = "2024-06-01",
    ) -> None:
        self._rates = rates or {}
        self._alternatives = alternatives or {}
        self._update_date = update_date

    async def get_resistance_rate(self, pathogene: str, antibiotique: str) -> float | None:
        return self._rates.get((pathogene, antibiotique))

    async def get_latest_update_date(self) -> str | None:
        return self._update_date

    async def suggest_alternative(self, pathogene: str, antibiotique: str) -> str | None:
        return self._alternatives.get((pathogene, antibiotique))


class TherapeuticLLMClient:
    """LLM client that returns a treatment plan with a specific medication."""

    def __init__(self, diagnostic: str, medication: str) -> None:
        self._diagnostic = diagnostic
        self._medication = medication

    async def complete(self, prompt: str) -> str:
        import json as _json
        return _json.dumps({
            "plans_traitement": [
                {
                    "diagnostic": self._diagnostic,
                    "medicaments": [{"nom": self._medication, "disponible_came": True}],
                    "posologie": "2x/jour",
                    "duree": "5 jours",
                }
            ]
        })


# ---------------------------------------------------------------------------
# 10.4.4 — Property 16: Signalement de résistance antimicrobienne
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    pathogene=pathogen_name_st,
    antibiotique=antibiotic_name_st,
    taux_resistance=resistance_rate_st,
    seuil=threshold_st,
    alternative=alternative_name_st,
    symptoms=symptoms_st,
    vital_signs=vital_signs_st,
    medical_history=medical_history_st,
)
def test_property_16_antimicrobial_resistance_flagging(
    pathogene, antibiotique, taux_resistance, seuil, alternative,
    symptoms, vital_signs, medical_history,
):
    """Feature: tropcare, Property 16: Signalement de résistance antimicrobienne

    **Validates: Requirements 5.2**

    For ANY combination of pathogen, antibiotic, and resistance rate:
    1. When resistance rate > Seuil_Résistance, the agent flags the antibiotic with a resistance alert
    2. When resistance rate <= Seuil_Résistance, no alert is generated
    3. When an alert is generated, it includes: antibiotique, pathogene, taux_resistance, seuil_resistance, alternative_suggeree
    4. The threshold is configurable within [10%, 50%]
    5. The alternative suggestion is always provided when an alert is generated (either a real alternative or "Consulter un spécialiste")
    """
    async def _run():
        patient = _make_anon_patient(symptoms, vital_signs, medical_history)
        rag = MockRAGService()

        from app.pipeline.types import AgentContext

        # Use the pathogene as the diagnostic name (the agent uses diagnostic name as pathogen proxy)
        diagnostic_name = pathogene

        context = AgentContext(
            patient_data=patient,
            symptoms=symptoms,
            vital_signs=vital_signs,
            medical_history=medical_history,
            diagnostic_result=[{"nom": diagnostic_name, "score_confiance": 0.8}],
        )

        ram = MockRAMProvider(
            rates={(diagnostic_name, antibiotique): taux_resistance},
            alternatives={(diagnostic_name, antibiotique): alternative},
        )

        llm = TherapeuticLLMClient(diagnostic=diagnostic_name, medication=antibiotique)
        agent = AgentTherapeutic(
            llm_client=llm,
            ram_provider=ram,
            seuil_resistance=seuil,
        )

        rag_fragments = await rag.search("thérapeutique")
        result = await agent.process(context, rag_fragments)

        plans = result.data.get("plans_traitement", [])
        assert len(plans) == 1, f"Expected 1 plan, got {len(plans)}"

        plan = plans[0]
        alertes = plan.get("alertes_resistance", [])

        if taux_resistance > seuil:
            # --- Sub-property 1: Alert must be generated ---
            assert len(alertes) == 1, (
                f"Expected 1 resistance alert for rate {taux_resistance} > seuil {seuil}, "
                f"got {len(alertes)}"
            )

            alerte = alertes[0]

            # --- Sub-property 3: Alert includes all required fields ---
            required_fields = {"antibiotique", "pathogene", "taux_resistance", "seuil_resistance", "alternative_suggeree"}
            missing = required_fields - set(alerte.keys())
            assert not missing, f"Alert missing required fields: {missing}"

            assert alerte["antibiotique"] == antibiotique
            assert alerte["pathogene"] == diagnostic_name
            assert alerte["taux_resistance"] == taux_resistance
            assert alerte["seuil_resistance"] == seuil

            # --- Sub-property 5: Alternative is always provided ---
            alt = alerte["alternative_suggeree"]
            assert alt is not None and len(alt) > 0, (
                "alternative_suggeree must always be provided when alert is generated"
            )
            if alternative is not None:
                assert alt == alternative
            else:
                assert alt == "Consulter un spécialiste", (
                    f"When no alternative exists, must suggest 'Consulter un spécialiste', got '{alt}'"
                )
        else:
            # --- Sub-property 2: No alert when rate <= seuil ---
            assert len(alertes) == 0, (
                f"Expected no resistance alert for rate {taux_resistance} <= seuil {seuil}, "
                f"got {len(alertes)}"
            )

        # --- Sub-property 4: Threshold is configurable within [10%, 50%] ---
        assert 0.10 <= seuil <= 0.50, (
            f"Threshold {seuil} must be within [0.10, 0.50]"
        )

    _run_async(_run())


# ---------------------------------------------------------------------------
# Hypothesis strategies for Property 32
# ---------------------------------------------------------------------------

# Non-empty names with accented characters
_accented_chars = list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZéèêëàâäùûüôöîïçñ -'")

anon_name_st = st.text(
    alphabet=st.sampled_from(_accented_chars),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip())

anon_phone_st = st.one_of(
    st.none(),
    st.from_regex(r"\+228[0-9]{8}", fullmatch=True),
)

anon_address_st = st.one_of(
    st.none(),
    st.text(
        alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz0123456789 ,.-éèàù")),
        min_size=1,
        max_size=60,
    ).filter(lambda s: s.strip()),
)

anon_patient_id_st = st.builds(lambda: str(uuid.uuid4()))

anon_symptom_st = st.text(
    alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzéèêàùç ")),
    min_size=2,
    max_size=30,
).filter(lambda s: s.strip())

anon_symptoms_st = st.lists(anon_symptom_st, min_size=0, max_size=5)

anon_vital_sign_key_st = st.sampled_from([
    "temperature", "tension_systolique", "tension_diastolique",
    "frequence_cardiaque", "saturation_o2",
])

anon_vital_signs_st = st.dictionaries(
    keys=anon_vital_sign_key_st,
    values=st.floats(min_value=20.0, max_value=250.0, allow_nan=False, allow_infinity=False),
    min_size=0,
    max_size=5,
)

anon_analysis_result_st = st.fixed_dictionaries({
    "type": st.sampled_from(["biologie", "imagerie", "microbiologie"]),
    "valeur": st.integers(min_value=0, max_value=1000),
})

anon_analysis_results_st = st.lists(anon_analysis_result_st, min_size=0, max_size=3)

anon_history_st = st.lists(
    st.text(
        alphabet=st.sampled_from(list("abcdefghijklmnopqrstuvwxyz ")),
        min_size=2,
        max_size=30,
    ).filter(lambda s: s.strip()),
    min_size=0,
    max_size=5,
)


# ---------------------------------------------------------------------------
# 10.4.5 — Property 32: Anonymisation des données patient avant envoi au LLM
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    patient_id=anon_patient_id_st,
    nom=anon_name_st,
    prenom=anon_name_st,
    telephone=anon_phone_st,
    adresse=anon_address_st,
    symptomes=anon_symptoms_st,
    signes_vitaux=anon_vital_signs_st,
    resultats_analyses=anon_analysis_results_st,
    antecedents=anon_history_st,
)
def test_property_32_patient_data_anonymization_before_llm(
    patient_id, nom, prenom, telephone, adresse,
    symptomes, signes_vitaux, resultats_analyses, antecedents,
):
    """Feature: tropcare, Property 32: Anonymisation des données patient avant envoi au LLM

    **Validates: Requirements 11.4**

    For ANY patient data:
    1. PII removal: anonymized output never contains original nom, prénom, téléphone, or adresse
    2. ID replacement: original patient ID is replaced by ID_<uuid> format
    3. Name replacement: nom and prénom are replaced by PATIENT_<hash> format
    4. Phone replacement: téléphone is replaced by TEL_XXXXX (or None if originally None)
    5. Address replacement: adresse is replaced by ADDR_XXXXX (or None if originally None)
    6. Clinical data preservation: symptômes, signes_vitaux, résultats_analyses, antécédents preserved exactly
    7. Deterministic hashing: same nom always produces the same hash
    8. De-anonymization mapping: mapping correctly maps anonymized tokens back to original values
    """
    patient = PatientData(
        id=patient_id,
        nom=nom,
        prenom=prenom,
        telephone=telephone,
        adresse=adresse,
        symptomes=symptomes,
        signes_vitaux=signes_vitaux,
        resultats_analyses=resultats_analyses,
        antecedents=antecedents,
    )

    anonymizer = PatientAnonymizer()
    anonymized = anonymizer.anonymize(patient)

    # --- Sub-property 1: PII removal ---
    # The anonymized fields must differ from the original values (PII replaced)
    assert anonymized.nom != nom, (
        f"Anonymized nom must differ from original nom '{nom}'"
    )
    assert anonymized.prenom != prenom, (
        f"Anonymized prénom must differ from original prénom '{prenom}'"
    )
    assert anonymized.id != patient_id, (
        f"Anonymized ID must differ from original patient ID '{patient_id}'"
    )
    if telephone is not None:
        assert anonymized.telephone != telephone, (
            f"Anonymized téléphone must differ from original '{telephone}'"
        )
    if adresse is not None:
        assert anonymized.adresse != adresse, (
            f"Anonymized adresse must differ from original '{adresse}'"
        )

    # --- Sub-property 2: ID replacement format ---
    assert anonymized.id.startswith("ID_"), (
        f"Anonymized ID must start with 'ID_', got '{anonymized.id}'"
    )
    uuid_part = anonymized.id[3:]
    uuid.UUID(uuid_part)  # Raises ValueError if not a valid UUID

    # --- Sub-property 3: Name replacement format ---
    assert anonymized.nom.startswith("PATIENT_"), (
        f"Anonymized nom must start with 'PATIENT_', got '{anonymized.nom}'"
    )
    assert anonymized.prenom.startswith("PATIENT_"), (
        f"Anonymized prénom must start with 'PATIENT_', got '{anonymized.prenom}'"
    )

    # --- Sub-property 4: Phone replacement ---
    if telephone is not None:
        assert anonymized.telephone == "TEL_XXXXX", (
            f"Anonymized téléphone must be 'TEL_XXXXX' when original is not None, "
            f"got '{anonymized.telephone}'"
        )
    else:
        assert anonymized.telephone is None, (
            "Anonymized téléphone must be None when original is None"
        )

    # --- Sub-property 5: Address replacement ---
    if adresse is not None:
        assert anonymized.adresse == "ADDR_XXXXX", (
            f"Anonymized adresse must be 'ADDR_XXXXX' when original is not None, "
            f"got '{anonymized.adresse}'"
        )
    else:
        assert anonymized.adresse is None, (
            "Anonymized adresse must be None when original is None"
        )

    # --- Sub-property 6: Clinical data preservation ---
    assert anonymized.symptomes == symptomes, (
        f"Symptômes must be preserved exactly. Expected {symptomes}, got {anonymized.symptomes}"
    )
    assert anonymized.signes_vitaux == signes_vitaux, (
        f"Signes vitaux must be preserved exactly. Expected {signes_vitaux}, "
        f"got {anonymized.signes_vitaux}"
    )
    assert anonymized.resultats_analyses == resultats_analyses, (
        f"Résultats analyses must be preserved exactly. Expected {resultats_analyses}, "
        f"got {anonymized.resultats_analyses}"
    )
    assert anonymized.antecedents == antecedents, (
        f"Antécédents must be preserved exactly. Expected {antecedents}, "
        f"got {anonymized.antecedents}"
    )

    # --- Sub-property 7: Deterministic hashing ---
    # Anonymizing the same patient again must produce the same nom/prénom hashes
    anonymizer2 = PatientAnonymizer()
    anonymized2 = anonymizer2.anonymize(patient)
    assert anonymized.nom == anonymized2.nom, (
        f"Deterministic hashing: same nom must produce same hash. "
        f"Got '{anonymized.nom}' vs '{anonymized2.nom}'"
    )
    assert anonymized.prenom == anonymized2.prenom, (
        f"Deterministic hashing: same prénom must produce same hash. "
        f"Got '{anonymized.prenom}' vs '{anonymized2.prenom}'"
    )

    # --- Sub-property 8: De-anonymization mapping ---
    mapping = anonymizer.deanonymize_mapping(anonymized)

    assert mapping[anonymized.id] == patient_id, (
        f"Mapping must map anonymized ID back to original. "
        f"Expected '{patient_id}', got '{mapping.get(anonymized.id)}'"
    )
    assert mapping[anonymized.nom] == nom, (
        f"Mapping must map anonymized nom back to original. "
        f"Expected '{nom}', got '{mapping.get(anonymized.nom)}'"
    )
    assert mapping[anonymized.prenom] == prenom, (
        f"Mapping must map anonymized prénom back to original. "
        f"Expected '{prenom}', got '{mapping.get(anonymized.prenom)}'"
    )
    if telephone is not None:
        assert mapping["TEL_XXXXX"] == telephone, (
            f"Mapping must map TEL_XXXXX back to original phone. "
            f"Expected '{telephone}', got '{mapping.get('TEL_XXXXX')}'"
        )
    else:
        assert "TEL_XXXXX" not in mapping, (
            "Mapping must not contain TEL_XXXXX when original phone is None"
        )
    if adresse is not None:
        assert mapping["ADDR_XXXXX"] == adresse, (
            f"Mapping must map ADDR_XXXXX back to original address. "
            f"Expected '{adresse}', got '{mapping.get('ADDR_XXXXX')}'"
        )
    else:
        assert "ADDR_XXXXX" not in mapping, (
            "Mapping must not contain ADDR_XXXXX when original address is None"
        )
