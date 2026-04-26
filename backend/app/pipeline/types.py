"""Shared types for the pipeline orchestrator and agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from app.rag.service import RAGFragment


# ---------------------------------------------------------------------------
# Agent context & result
# ---------------------------------------------------------------------------


@dataclass
class AgentContext:
    """Data passed to each agent in the pipeline."""

    patient_data: Any  # AnonymizedPatientData
    symptoms: list[str]
    vital_signs: dict[str, float]
    medical_history: list[str]
    # Accumulated results from previous agents
    triage_result: dict[str, Any] | None = None
    diagnostic_result: list[dict[str, Any]] | None = None


@dataclass
class AgentResult:
    """Result returned by each agent."""

    data: dict[str, Any] = field(default_factory=dict)
    sources: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# LLM client protocol + stub
# ---------------------------------------------------------------------------


class LLMClientInterface(Protocol):
    """Protocol for LLM API calls."""

    async def complete(self, prompt: str) -> str: ...


class StubLLMClient:
    """Stub LLM client returning reasonable defaults for testing."""

    async def complete(self, prompt: str) -> str:
        """Return a stub JSON response based on prompt content."""
        prompt_lower = prompt.lower()
        if "triage" in prompt_lower:
            return (
                '{"niveau_gravite": "urgence_moderee", '
                '"justification": "Symptômes nécessitant une évaluation rapide."}'
            )
        if "diagnostic" in prompt_lower:
            return (
                '{"diagnostics": ['
                '{"nom": "Paludisme", "score_confiance": 0.75, '
                '"justification": "Symptômes compatibles avec le paludisme."},'
                '{"nom": "Fièvre typhoïde", "score_confiance": 0.45, '
                '"justification": "Fièvre prolongée évocatrice."}'
                "]}"
            )
        if "thérapeutique" in prompt_lower or "therapeutique" in prompt_lower:
            return (
                '{"plans_traitement": ['
                '{"diagnostic": "Paludisme", '
                '"medicaments": [{"nom": "Artéméther-Luméfantrine", "disponible_came": true}], '
                '"posologie": "4 comprimés 2x/jour pendant 3 jours", '
                '"duree": "3 jours"}'
                "]}"
            )
        return '{"result": "ok"}'


# ---------------------------------------------------------------------------
# Agent protocol
# ---------------------------------------------------------------------------


class AgentInterface(Protocol):
    """Protocol that all pipeline agents must implement."""

    async def process(
        self,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
        timeout: float = 10.0,
    ) -> AgentResult: ...
