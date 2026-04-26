"""Agent_Thérapeutique — generates CAME treatment plans with RAM resistance checks.

Checks antimicrobial resistance via RAM data (queries the database for resistance rates).
Flags antibiotics with resistance rate > Seuil_Résistance (default 30%) and suggests alternatives.
Calls RAG + LLM.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

from app.pipeline.types import AgentContext, AgentResult, LLMClientInterface, StubLLMClient
from app.rag.service import RAGFragment

logger = logging.getLogger(__name__)

DEFAULT_SEUIL_RESISTANCE = 0.30


# ---------------------------------------------------------------------------
# RAM data provider protocol (for dependency injection)
# ---------------------------------------------------------------------------


class RAMDataProviderInterface(Protocol):
    """Protocol for querying antimicrobial resistance data."""

    async def get_resistance_rate(
        self, pathogene: str, antibiotique: str
    ) -> float | None:
        """Return resistance rate for a pathogen/antibiotic pair, or None if unknown."""
        ...

    async def get_latest_update_date(self) -> str | None:
        """Return ISO date string of the latest RAM data update."""
        ...

    async def suggest_alternative(
        self, pathogene: str, antibiotique: str
    ) -> str | None:
        """Suggest an alternative antibiotic with lower resistance."""
        ...


class StubRAMDataProvider:
    """Stub RAM data provider for testing — returns no resistance data."""

    async def get_resistance_rate(
        self, pathogene: str, antibiotique: str
    ) -> float | None:
        return None

    async def get_latest_update_date(self) -> str | None:
        return None

    async def suggest_alternative(
        self, pathogene: str, antibiotique: str
    ) -> str | None:
        return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fragments_to_sources(fragments: list[RAGFragment]) -> list[dict[str, Any]]:
    return [
        {
            "document_id": f.document_id,
            "document_name": f.document_name,
            "categorie": f.categorie,
            "date_publication": f.date_publication,
            "score_similarite": f.score,
            "extrait": f.content[:300],
        }
        for f in fragments
    ]


def _build_therapeutic_prompt(
    context: AgentContext,
    fragments: list[RAGFragment],
    diagnostics: list[dict[str, Any]],
) -> str:
    fragments_text = "\n".join(
        f"- [{f.document_name}] {f.content[:200]}" for f in fragments
    )
    diag_text = "\n".join(
        f"- {d.get('nom', '?')} (confiance: {d.get('score_confiance', 0)})"
        for d in diagnostics
    )
    return (
        "Tu es un agent thérapeutique spécialisé en maladies tropicales au Togo.\n"
        "Propose un plan de traitement CAME pour chaque diagnostic retenu.\n\n"
        f"Diagnostics retenus :\n{diag_text}\n\n"
        f"Symptômes : {', '.join(context.symptoms)}\n"
        f"Signes vitaux : {json.dumps(context.vital_signs)}\n"
        f"Antécédents : {', '.join(context.medical_history)}\n\n"
        f"Contexte documentaire :\n{fragments_text}\n\n"
        "Réponds en JSON : "
        '{{"plans_traitement": [{{"diagnostic": "...", '
        '"medicaments": [{{"nom": "...", "disponible_came": true}}], '
        '"posologie": "...", "duree": "..."}}]}}'
    )


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------


class AgentTherapeutic:
    """Generates CAME treatment plans with antimicrobial resistance checks."""

    def __init__(
        self,
        llm_client: LLMClientInterface | None = None,
        ram_provider: RAMDataProviderInterface | None = None,
        seuil_resistance: float = DEFAULT_SEUIL_RESISTANCE,
    ) -> None:
        self._llm = llm_client or StubLLMClient()
        self._ram = ram_provider or StubRAMDataProvider()
        self._seuil_resistance = seuil_resistance

    async def process(
        self,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
        timeout: float = 10.0,
    ) -> AgentResult:
        diagnostics = context.diagnostic_result or []
        prompt = _build_therapeutic_prompt(context, rag_fragments, diagnostics)
        raw = await self._llm.complete(prompt)

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Agent_Thérapeutique: invalid JSON from LLM, using empty plans")
            parsed = {"plans_traitement": []}

        plans_raw = parsed.get("plans_traitement", [])
        sources = _fragments_to_sources(rag_fragments)

        # Check RAM resistance for each medication in each plan
        plans: list[dict[str, Any]] = []
        for plan in plans_raw:
            alertes_resistance: list[dict[str, Any]] = []
            medicaments = plan.get("medicaments", [])
            diagnostic_name = plan.get("diagnostic", "Inconnu")

            # Find matching diagnostic to get pathogen info
            next(
                (d for d in diagnostics if d.get("nom") == diagnostic_name),
                None,
            )
            pathogene = diagnostic_name  # Use diagnostic name as pathogen proxy

            for med in medicaments:
                med_name = med.get("nom", "")
                rate = await self._ram.get_resistance_rate(pathogene, med_name)
                if rate is not None and rate > self._seuil_resistance:
                    alternative = await self._ram.suggest_alternative(pathogene, med_name)
                    alertes_resistance.append(
                        {
                            "antibiotique": med_name,
                            "pathogene": pathogene,
                            "taux_resistance": rate,
                            "seuil_resistance": self._seuil_resistance,
                            "alternative_suggeree": alternative or "Consulter un spécialiste",
                        }
                    )
                    logger.info(
                        "RAM alert: %s vs %s — resistance %.1f%% > seuil %.1f%%",
                        med_name,
                        pathogene,
                        rate * 100,
                        self._seuil_resistance * 100,
                    )

            plans.append(
                {
                    "diagnostic": diagnostic_name,
                    "medicaments": medicaments,
                    "posologie": plan.get("posologie", ""),
                    "duree": plan.get("duree", ""),
                    "alertes_resistance": alertes_resistance,
                    "sources_documentaires": sources,
                }
            )

        date_ram = await self._ram.get_latest_update_date()

        return AgentResult(
            data={
                "plans_traitement": plans,
                "date_ram": date_ram,
            },
            sources=sources,
        )
