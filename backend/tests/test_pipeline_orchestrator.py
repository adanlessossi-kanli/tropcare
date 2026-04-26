"""Unit tests for the pipeline orchestrator and agents (Task 10.2)."""

from __future__ import annotations

import asyncio
import json
import uuid

import pytest

from app.db.enums import EtapePipeline, NiveauGravite
from app.pipeline.anonymizer import AnonymizedPatientData
from app.pipeline.agents.triage import AgentTriage
from app.pipeline.agents.diagnostic import AgentDiagnostic, CONFIDENCE_THRESHOLD
from app.pipeline.agents.therapeutic import AgentTherapeutic
from app.pipeline.orchestrator import (
    AgentTimeoutError,
    ClinicalRecommendation,
    PipelineOrchestrator,
    PipelineTimeoutError,
    RAGSearchInterface,
)
from app.pipeline.types import AgentContext, AgentResult, StubLLMClient
from app.rag.service import RAGFragment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _anon_patient() -> AnonymizedPatientData:
    return AnonymizedPatientData(
        id=f"ID_{uuid.uuid4()}",
        nom="PATIENT_abc12345",
        prenom="PATIENT_def67890",
        symptomes=["fièvre", "céphalées", "frissons"],
        signes_vitaux={"temperature": 39.5, "tension_systolique": 110},
        antecedents=["paludisme 2023"],
    )


def _sample_context() -> AgentContext:
    return AgentContext(
        patient_data=_anon_patient(),
        symptoms=["fièvre", "céphalées", "frissons"],
        vital_signs={"temperature": 39.5},
        medical_history=["paludisme 2023"],
    )


def _sample_fragment() -> RAGFragment:
    return RAGFragment(
        document_id="doc-1",
        chunk_id="doc-1_chunk_0",
        content="Le paludisme est une maladie parasitaire transmise par les moustiques.",
        score=0.85,
        source="OMS",
        date_publication="2024-01-15",
        categorie="directives",
        document_name="Guide OMS Paludisme 2024",
    )


class CustomLLMClient:
    """LLM client that returns configurable responses."""

    def __init__(self, response: str) -> None:
        self._response = response

    async def complete(self, prompt: str) -> str:
        return self._response


class SlowLLMClient:
    """LLM client that takes too long to respond."""

    def __init__(self, delay: float = 15.0) -> None:
        self._delay = delay

    async def complete(self, prompt: str) -> str:
        await asyncio.sleep(self._delay)
        return '{"result": "too late"}'


class MockRAGService(RAGSearchInterface):
    """RAG service that returns predefined fragments."""

    def __init__(self, fragments: list[RAGFragment] | None = None) -> None:
        self._fragments = fragments or [_sample_fragment()]

    async def search(self, query: str) -> list[RAGFragment]:
        return self._fragments


class MockRAMProvider:
    """RAM provider with configurable resistance data."""

    def __init__(
        self,
        rates: dict[tuple[str, str], float] | None = None,
        alternatives: dict[tuple[str, str], str] | None = None,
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


# ===========================================================================
# Agent_Triage tests
# ===========================================================================


class TestAgentTriage:
    @pytest.mark.asyncio
    async def test_returns_valid_severity_level(self):
        agent = AgentTriage(llm_client=StubLLMClient())
        result = await agent.process(_sample_context(), [_sample_fragment()])
        assert result.data["niveau_gravite"] in {e.value for e in NiveauGravite}

    @pytest.mark.asyncio
    async def test_includes_justification(self):
        agent = AgentTriage(llm_client=StubLLMClient())
        result = await agent.process(_sample_context(), [_sample_fragment()])
        assert "justification" in result.data
        assert len(result.data["justification"]) > 0

    @pytest.mark.asyncio
    async def test_includes_sources(self):
        agent = AgentTriage(llm_client=StubLLMClient())
        result = await agent.process(_sample_context(), [_sample_fragment()])
        assert "sources_documentaires" in result.data
        assert len(result.sources) > 0

    @pytest.mark.asyncio
    async def test_invalid_json_falls_back_to_default(self):
        agent = AgentTriage(llm_client=CustomLLMClient("not json"))
        result = await agent.process(_sample_context(), [])
        assert result.data["niveau_gravite"] == NiveauGravite.consultation_standard.value

    @pytest.mark.asyncio
    async def test_invalid_level_falls_back_to_default(self):
        resp = '{"niveau_gravite": "invalid_level", "justification": "test"}'
        agent = AgentTriage(llm_client=CustomLLMClient(resp))
        result = await agent.process(_sample_context(), [])
        assert result.data["niveau_gravite"] == NiveauGravite.consultation_standard.value

    @pytest.mark.asyncio
    async def test_custom_llm_response(self):
        resp = json.dumps({
            "niveau_gravite": "urgence_critique",
            "justification": "Signes de gravité détectés",
        })
        agent = AgentTriage(llm_client=CustomLLMClient(resp))
        result = await agent.process(_sample_context(), [])
        assert result.data["niveau_gravite"] == "urgence_critique"

    @pytest.mark.asyncio
    async def test_empty_fragments(self):
        agent = AgentTriage(llm_client=StubLLMClient())
        result = await agent.process(_sample_context(), [])
        assert result.data["niveau_gravite"] in {e.value for e in NiveauGravite}
        assert result.data["sources_documentaires"] == []


# ===========================================================================
# Agent_Diagnostic tests
# ===========================================================================


class TestAgentDiagnostic:
    @pytest.mark.asyncio
    async def test_filters_low_confidence(self):
        resp = json.dumps({
            "diagnostics": [
                {"nom": "A", "score_confiance": 0.8, "justification": "high"},
                {"nom": "B", "score_confiance": 0.1, "justification": "low"},
                {"nom": "C", "score_confiance": 0.3, "justification": "threshold"},
            ]
        })
        agent = AgentDiagnostic(llm_client=CustomLLMClient(resp))
        result = await agent.process(_sample_context(), [_sample_fragment()])
        diags = result.data["diagnostics"]
        assert len(diags) == 2
        assert all(d["score_confiance"] >= CONFIDENCE_THRESHOLD for d in diags)

    @pytest.mark.asyncio
    async def test_sorted_by_confidence_descending(self):
        resp = json.dumps({
            "diagnostics": [
                {"nom": "Low", "score_confiance": 0.4, "justification": ""},
                {"nom": "High", "score_confiance": 0.9, "justification": ""},
                {"nom": "Mid", "score_confiance": 0.6, "justification": ""},
            ]
        })
        agent = AgentDiagnostic(llm_client=CustomLLMClient(resp))
        result = await agent.process(_sample_context(), [])
        diags = result.data["diagnostics"]
        scores = [d["score_confiance"] for d in diags]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_clamps_scores_to_valid_range(self):
        resp = json.dumps({
            "diagnostics": [
                {"nom": "Over", "score_confiance": 1.5, "justification": ""},
                {"nom": "Under", "score_confiance": -0.5, "justification": ""},
            ]
        })
        agent = AgentDiagnostic(llm_client=CustomLLMClient(resp))
        result = await agent.process(_sample_context(), [])
        diags = result.data["diagnostics"]
        # Only the clamped-to-1.0 one should pass threshold
        assert len(diags) == 1
        assert diags[0]["score_confiance"] == 1.0

    @pytest.mark.asyncio
    async def test_invalid_json_returns_empty(self):
        agent = AgentDiagnostic(llm_client=CustomLLMClient("bad json"))
        result = await agent.process(_sample_context(), [])
        assert result.data["diagnostics"] == []

    @pytest.mark.asyncio
    async def test_includes_sources_per_diagnostic(self):
        agent = AgentDiagnostic(llm_client=StubLLMClient())
        result = await agent.process(_sample_context(), [_sample_fragment()])
        for diag in result.data["diagnostics"]:
            assert "sources_documentaires" in diag

    @pytest.mark.asyncio
    async def test_uses_triage_context(self):
        ctx = _sample_context()
        ctx.triage_result = {"niveau_gravite": "urgence_critique", "justification": "test"}
        agent = AgentDiagnostic(llm_client=StubLLMClient())
        result = await agent.process(ctx, [])
        # Should still work with triage context set
        assert "diagnostics" in result.data


# ===========================================================================
# Agent_Thérapeutique tests
# ===========================================================================


class TestAgentTherapeutic:
    @pytest.mark.asyncio
    async def test_returns_treatment_plans(self):
        agent = AgentTherapeutic(llm_client=StubLLMClient())
        ctx = _sample_context()
        ctx.diagnostic_result = [
            {"nom": "Paludisme", "score_confiance": 0.8, "justification": "test"}
        ]
        result = await agent.process(ctx, [_sample_fragment()])
        assert "plans_traitement" in result.data

    @pytest.mark.asyncio
    async def test_ram_resistance_alert(self):
        """When resistance rate > threshold, an alert should be generated."""
        llm_resp = json.dumps({
            "plans_traitement": [
                {
                    "diagnostic": "Paludisme",
                    "medicaments": [{"nom": "Chloroquine", "disponible_came": True}],
                    "posologie": "1x/jour",
                    "duree": "5 jours",
                }
            ]
        })
        ram = MockRAMProvider(
            rates={("Paludisme", "Chloroquine"): 0.55},
            alternatives={("Paludisme", "Chloroquine"): "Artéméther-Luméfantrine"},
        )
        agent = AgentTherapeutic(
            llm_client=CustomLLMClient(llm_resp),
            ram_provider=ram,
            seuil_resistance=0.30,
        )
        ctx = _sample_context()
        ctx.diagnostic_result = [{"nom": "Paludisme", "score_confiance": 0.8}]
        result = await agent.process(ctx, [])
        plans = result.data["plans_traitement"]
        assert len(plans) == 1
        alerts = plans[0]["alertes_resistance"]
        assert len(alerts) == 1
        assert alerts[0]["antibiotique"] == "Chloroquine"
        assert alerts[0]["taux_resistance"] == 0.55
        assert alerts[0]["alternative_suggeree"] == "Artéméther-Luméfantrine"

    @pytest.mark.asyncio
    async def test_no_alert_when_below_threshold(self):
        llm_resp = json.dumps({
            "plans_traitement": [
                {
                    "diagnostic": "Paludisme",
                    "medicaments": [{"nom": "ACT", "disponible_came": True}],
                    "posologie": "2x/jour",
                    "duree": "3 jours",
                }
            ]
        })
        ram = MockRAMProvider(rates={("Paludisme", "ACT"): 0.10})
        agent = AgentTherapeutic(
            llm_client=CustomLLMClient(llm_resp),
            ram_provider=ram,
            seuil_resistance=0.30,
        )
        ctx = _sample_context()
        ctx.diagnostic_result = [{"nom": "Paludisme", "score_confiance": 0.8}]
        result = await agent.process(ctx, [])
        plans = result.data["plans_traitement"]
        assert plans[0]["alertes_resistance"] == []

    @pytest.mark.asyncio
    async def test_includes_date_ram(self):
        ram = MockRAMProvider(update_date="2024-06-15")
        agent = AgentTherapeutic(llm_client=StubLLMClient(), ram_provider=ram)
        ctx = _sample_context()
        ctx.diagnostic_result = []
        result = await agent.process(ctx, [])
        assert result.data["date_ram"] == "2024-06-15"

    @pytest.mark.asyncio
    async def test_invalid_json_returns_empty_plans(self):
        agent = AgentTherapeutic(llm_client=CustomLLMClient("not json"))
        ctx = _sample_context()
        ctx.diagnostic_result = []
        result = await agent.process(ctx, [])
        assert result.data["plans_traitement"] == []


# ===========================================================================
# Orchestrator tests
# ===========================================================================


class TestPipelineOrchestrator:
    @pytest.mark.asyncio
    async def test_full_pipeline_returns_recommendation(self):
        orch = PipelineOrchestrator(rag_service=MockRAGService())
        patient = _anon_patient()
        result = await orch.run_pipeline(
            patient_data=patient,
            symptoms=["fièvre", "céphalées"],
            vital_signs={"temperature": 39.5},
            medical_history=["paludisme 2023"],
        )
        assert isinstance(result, ClinicalRecommendation)
        assert result.consultation_id  # non-empty UUID string
        assert result.resultat_triage is not None
        assert isinstance(result.diagnostics_differentiels, list)
        assert isinstance(result.plan_traitement, list)
        assert result.statut == "en_attente"

    @pytest.mark.asyncio
    async def test_progress_events_emitted(self):
        events: list[tuple[EtapePipeline, str | None]] = []

        async def track_progress(stage: EtapePipeline, msg: str | None = None):
            events.append((stage, msg))

        orch = PipelineOrchestrator(rag_service=MockRAGService())
        await orch.run_pipeline(
            patient_data=_anon_patient(),
            symptoms=["fièvre"],
            vital_signs={},
            medical_history=[],
            on_progress=track_progress,
        )
        stages = [e[0] for e in events]
        assert EtapePipeline.triage in stages
        assert EtapePipeline.diagnostic in stages
        assert EtapePipeline.therapeutique in stages
        assert EtapePipeline.termine in stages

    @pytest.mark.asyncio
    async def test_sequential_order(self):
        """Verify stages execute in order: triage → diagnostic → thérapeutique → terminé."""
        events: list[EtapePipeline] = []

        async def track(stage: EtapePipeline, msg: str | None = None):
            events.append(stage)

        orch = PipelineOrchestrator(rag_service=MockRAGService())
        await orch.run_pipeline(
            patient_data=_anon_patient(),
            symptoms=["fièvre"],
            vital_signs={},
            medical_history=[],
            on_progress=track,
        )
        expected_order = [
            EtapePipeline.triage,
            EtapePipeline.diagnostic,
            EtapePipeline.therapeutique,
            EtapePipeline.termine,
        ]
        assert events == expected_order

    @pytest.mark.asyncio
    async def test_agent_timeout_raises(self):
        slow_llm = SlowLLMClient(delay=15.0)
        orch = PipelineOrchestrator(
            agent_triage=AgentTriage(llm_client=slow_llm),
            rag_service=MockRAGService(),
            agent_timeout=0.1,
            global_timeout=5.0,
        )
        with pytest.raises(AgentTimeoutError):
            await orch.run_pipeline(
                patient_data=_anon_patient(),
                symptoms=["fièvre"],
                vital_signs={},
                medical_history=[],
            )

    @pytest.mark.asyncio
    async def test_global_timeout_raises(self):
        """A slow agent that just barely fits individual timeout but exceeds global."""

        class SlowishLLM:
            async def complete(self, prompt: str) -> str:
                await asyncio.sleep(0.3)
                if "triage" in prompt.lower():
                    return '{"niveau_gravite": "consultation_standard", "justification": "ok"}'
                if "diagnostic" in prompt.lower():
                    return '{"diagnostics": [{"nom": "X", "score_confiance": 0.5, "justification": ""}]}'
                return '{"plans_traitement": []}'

        orch = PipelineOrchestrator(
            agent_triage=AgentTriage(llm_client=SlowishLLM()),
            agent_diagnostic=AgentDiagnostic(llm_client=SlowishLLM()),
            agent_therapeutic=AgentTherapeutic(llm_client=SlowishLLM()),
            rag_service=MockRAGService(),
            agent_timeout=5.0,
            global_timeout=0.5,
        )
        with pytest.raises(PipelineTimeoutError):
            await orch.run_pipeline(
                patient_data=_anon_patient(),
                symptoms=["fièvre"],
                vital_signs={},
                medical_history=[],
            )

    @pytest.mark.asyncio
    async def test_error_event_on_timeout(self):
        events: list[tuple[EtapePipeline, str | None]] = []

        async def track(stage: EtapePipeline, msg: str | None = None):
            events.append((stage, msg))

        slow_llm = SlowLLMClient(delay=15.0)
        orch = PipelineOrchestrator(
            agent_triage=AgentTriage(llm_client=slow_llm),
            rag_service=MockRAGService(),
            agent_timeout=0.1,
            global_timeout=5.0,
        )
        with pytest.raises(AgentTimeoutError):
            await orch.run_pipeline(
                patient_data=_anon_patient(),
                symptoms=["fièvre"],
                vital_signs={},
                medical_history=[],
                on_progress=track,
            )
        # Triage event should have been emitted before the timeout
        stages = [e[0] for e in events]
        assert EtapePipeline.triage in stages

    @pytest.mark.asyncio
    async def test_sources_accumulated(self):
        orch = PipelineOrchestrator(rag_service=MockRAGService())
        result = await orch.run_pipeline(
            patient_data=_anon_patient(),
            symptoms=["fièvre"],
            vital_signs={},
            medical_history=[],
        )
        # Sources should be accumulated from all stages
        assert isinstance(result.sources_documentaires, list)

    @pytest.mark.asyncio
    async def test_empty_rag_results(self):
        orch = PipelineOrchestrator(rag_service=MockRAGService(fragments=[]))
        result = await orch.run_pipeline(
            patient_data=_anon_patient(),
            symptoms=["fièvre"],
            vital_signs={},
            medical_history=[],
        )
        assert isinstance(result, ClinicalRecommendation)

    @pytest.mark.asyncio
    async def test_custom_agents_injected(self):
        """Verify dependency injection works for all agents."""

        class FakeAgent:
            async def process(self, context, rag_fragments, timeout=10.0):
                return AgentResult(
                    data={"custom": True},
                    sources=[],
                )

        orch = PipelineOrchestrator(
            agent_triage=FakeAgent(),
            agent_diagnostic=FakeAgent(),
            agent_therapeutic=FakeAgent(),
            rag_service=MockRAGService(),
        )
        result = await orch.run_pipeline(
            patient_data=_anon_patient(),
            symptoms=["fièvre"],
            vital_signs={},
            medical_history=[],
        )
        assert isinstance(result, ClinicalRecommendation)
