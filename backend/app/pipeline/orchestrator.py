"""Pipeline orchestrator — sequential Agent_Triage → Agent_Diagnostic → Agent_Thérapeutique.

Features:
- Individual timeout of 10s per agent
- Global timeout of 30s for the entire pipeline
- Emission of progression events via a callback
- Logging of timeout incidents
- Assembles the final RecommandationClinique with documentary sources and RAM date
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from app.db.enums import EtapePipeline, StatutRecommandation
from app.pipeline.agents.diagnostic import AgentDiagnostic
from app.pipeline.agents.therapeutic import AgentTherapeutic
from app.pipeline.agents.triage import AgentTriage
from app.pipeline.anonymizer import AnonymizedPatientData
from app.pipeline.types import AgentContext, AgentInterface, AgentResult, LLMClientInterface, StubLLMClient
from app.rag.service import RAGFragment

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# RAG service protocol (for dependency injection)
# ---------------------------------------------------------------------------


class RAGSearchInterface:
    """Protocol-like base for RAG search dependency injection."""

    async def search(self, query: str) -> list[RAGFragment]:
        return []


class SyncRAGSearchAdapter(RAGSearchInterface):
    """Adapter wrapping the synchronous rag.service.search function."""

    def __init__(self, search_fn: Callable[..., list[RAGFragment]]) -> None:
        self._search_fn = search_fn

    async def search(self, query: str) -> list[RAGFragment]:
        return self._search_fn(query)


# ---------------------------------------------------------------------------
# Default progress callback (no-op)
# ---------------------------------------------------------------------------

ProgressCallback = Callable[[EtapePipeline, str | None], Awaitable[None]]


async def _noop_progress(stage: EtapePipeline, message: str | None = None) -> None:
    pass


# ---------------------------------------------------------------------------
# Pipeline result
# ---------------------------------------------------------------------------


class ClinicalRecommendation:
    """Final assembled recommendation from the pipeline."""

    def __init__(
        self,
        consultation_id: str,
        resultat_triage: dict[str, Any],
        diagnostics_differentiels: list[dict[str, Any]],
        plan_traitement: list[dict[str, Any]],
        sources_documentaires: list[dict[str, Any]],
        donnees_ram_utilisees: dict[str, Any] | None,
        date_ram: datetime | None,
        statut: str = StatutRecommandation.en_attente.value,
    ) -> None:
        self.consultation_id = consultation_id
        self.resultat_triage = resultat_triage
        self.diagnostics_differentiels = diagnostics_differentiels
        self.plan_traitement = plan_traitement
        self.sources_documentaires = sources_documentaires
        self.donnees_ram_utilisees = donnees_ram_utilisees
        self.date_ram = date_ram
        self.statut = statut


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

DEFAULT_AGENT_TIMEOUT = 10.0
DEFAULT_GLOBAL_TIMEOUT = 30.0


class PipelineOrchestrator:
    """Orchestrates the sequential pipeline: Triage → Diagnostic → Thérapeutique."""

    def __init__(
        self,
        agent_triage: AgentInterface | None = None,
        agent_diagnostic: AgentInterface | None = None,
        agent_therapeutic: AgentInterface | None = None,
        rag_service: RAGSearchInterface | None = None,
        llm_client: LLMClientInterface | None = None,
        agent_timeout: float = DEFAULT_AGENT_TIMEOUT,
        global_timeout: float = DEFAULT_GLOBAL_TIMEOUT,
    ) -> None:
        llm = llm_client or StubLLMClient()
        self._agent_triage = agent_triage or AgentTriage(llm_client=llm)
        self._agent_diagnostic = agent_diagnostic or AgentDiagnostic(llm_client=llm)
        self._agent_therapeutic = agent_therapeutic or AgentTherapeutic(llm_client=llm)
        self._rag = rag_service or RAGSearchInterface()
        self._agent_timeout = agent_timeout
        self._global_timeout = global_timeout

    async def run_pipeline(
        self,
        patient_data: AnonymizedPatientData,
        symptoms: list[str],
        vital_signs: dict[str, float],
        medical_history: list[str],
        on_progress: ProgressCallback | None = None,
    ) -> ClinicalRecommendation:
        """Run the full pipeline and return a ClinicalRecommendation."""
        progress = on_progress or _noop_progress
        consultation_id = str(uuid.uuid4())
        all_sources: list[dict[str, Any]] = []

        context = AgentContext(
            patient_data=patient_data,
            symptoms=symptoms,
            vital_signs=vital_signs,
            medical_history=medical_history,
        )

        try:
            result = await asyncio.wait_for(
                self._run_stages(context, progress, all_sources),
                timeout=self._global_timeout,
            )
        except asyncio.TimeoutError:
            logger.error(
                "Pipeline global timeout (%.1fs) exceeded for consultation %s",
                self._global_timeout,
                consultation_id,
            )
            await progress(EtapePipeline.erreur, "Délai global du pipeline dépassé")
            raise PipelineTimeoutError(
                f"Le pipeline n'a pas terminé dans le délai de {self._global_timeout}s"
            )

        triage_data, diagnostic_data, therapeutic_data = result

        # Parse date_ram
        date_ram_str = therapeutic_data.data.get("date_ram")
        date_ram: datetime | None = None
        if date_ram_str:
            try:
                date_ram = datetime.fromisoformat(date_ram_str)
            except (ValueError, TypeError):
                date_ram = datetime.now(timezone.utc)

        await progress(EtapePipeline.termine, None)

        return ClinicalRecommendation(
            consultation_id=consultation_id,
            resultat_triage=triage_data.data,
            diagnostics_differentiels=diagnostic_data.data.get("diagnostics", []),
            plan_traitement=therapeutic_data.data.get("plans_traitement", []),
            sources_documentaires=all_sources,
            donnees_ram_utilisees={"alertes": self._extract_ram_alerts(therapeutic_data)},
            date_ram=date_ram,
        )

    async def _run_stages(
        self,
        context: AgentContext,
        progress: ProgressCallback,
        all_sources: list[dict[str, Any]],
    ) -> tuple[AgentResult, AgentResult, AgentResult]:
        """Execute the three stages sequentially."""

        # --- Stage 1: Triage ---
        await progress(EtapePipeline.triage, "Classification de la gravité en cours")
        query_triage = f"triage {' '.join(context.symptoms)}"
        rag_fragments = await self._rag.search(query_triage)
        triage_result = await self._run_agent(
            "Agent_Triage", self._agent_triage, context, rag_fragments
        )
        all_sources.extend(triage_result.sources)
        context.triage_result = triage_result.data

        # --- Stage 2: Diagnostic ---
        await progress(EtapePipeline.diagnostic, "Génération des diagnostics différentiels")
        query_diag = f"diagnostic {' '.join(context.symptoms)} {triage_result.data.get('niveau_gravite', '')}"
        rag_fragments = await self._rag.search(query_diag)
        diagnostic_result = await self._run_agent(
            "Agent_Diagnostic", self._agent_diagnostic, context, rag_fragments
        )
        all_sources.extend(diagnostic_result.sources)
        context.diagnostic_result = diagnostic_result.data.get("diagnostics", [])

        # --- Stage 3: Thérapeutique ---
        await progress(EtapePipeline.therapeutique, "Élaboration du plan de traitement")
        diag_names = " ".join(
            d.get("nom", "") for d in context.diagnostic_result or []
        )
        query_ther = f"traitement {diag_names}"
        rag_fragments = await self._rag.search(query_ther)
        therapeutic_result = await self._run_agent(
            "Agent_Thérapeutique", self._agent_therapeutic, context, rag_fragments
        )
        all_sources.extend(therapeutic_result.sources)

        return triage_result, diagnostic_result, therapeutic_result

    async def _run_agent(
        self,
        name: str,
        agent: AgentInterface,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
    ) -> AgentResult:
        """Run a single agent with individual timeout."""
        try:
            return await asyncio.wait_for(
                agent.process(context, rag_fragments, timeout=self._agent_timeout),
                timeout=self._agent_timeout,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "%s timeout (%.1fs) exceeded — interrupting agent",
                name,
                self._agent_timeout,
            )
            raise AgentTimeoutError(
                f"{name} n'a pas terminé dans le délai de {self._agent_timeout}s"
            )

    @staticmethod
    def _extract_ram_alerts(therapeutic_result: AgentResult) -> list[dict[str, Any]]:
        """Extract all RAM resistance alerts from therapeutic result."""
        alerts: list[dict[str, Any]] = []
        for plan in therapeutic_result.data.get("plans_traitement", []):
            alerts.extend(plan.get("alertes_resistance", []))
        return alerts


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class PipelineError(Exception):
    """Base exception for pipeline errors."""


class PipelineTimeoutError(PipelineError):
    """Raised when the global pipeline timeout is exceeded."""


class AgentTimeoutError(PipelineError):
    """Raised when an individual agent timeout is exceeded."""
