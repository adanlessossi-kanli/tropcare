"""Agent_Triage — classifies patient severity into 3 levels.

Uses RAG context enrichment + LLM for classification.
Returns triage result with justification and documentary sources.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.db.enums import NiveauGravite
from app.pipeline.types import AgentContext, AgentResult, LLMClientInterface, StubLLMClient
from app.rag.service import RAGFragment

logger = logging.getLogger(__name__)

VALID_LEVELS = {e.value for e in NiveauGravite}


def _fragments_to_sources(fragments: list[RAGFragment]) -> list[dict[str, Any]]:
    """Convert RAG fragments to serialisable source dicts."""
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


def _build_triage_prompt(context: AgentContext, fragments: list[RAGFragment]) -> str:
    """Build the LLM prompt for triage classification."""
    fragments_text = "\n".join(
        f"- [{f.document_name}] {f.content[:200]}" for f in fragments
    )
    return (
        "Tu es un agent de triage médical spécialisé en maladies tropicales au Togo.\n"
        "Classifie la gravité du cas patient en un des trois niveaux : "
        "urgence_critique, urgence_moderee, consultation_standard.\n\n"
        f"Symptômes : {', '.join(context.symptoms)}\n"
        f"Signes vitaux : {json.dumps(context.vital_signs)}\n"
        f"Antécédents : {', '.join(context.medical_history)}\n\n"
        f"Contexte documentaire :\n{fragments_text}\n\n"
        'Réponds en JSON : {{"niveau_gravite": "...", "justification": "..."}}'
    )


class AgentTriage:
    """Classifies severity into urgence_critique / urgence_moderee / consultation_standard."""

    def __init__(self, llm_client: LLMClientInterface | None = None) -> None:
        self._llm = llm_client or StubLLMClient()

    async def process(
        self,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
        timeout: float = 10.0,
    ) -> AgentResult:
        prompt = _build_triage_prompt(context, rag_fragments)
        raw = await self._llm.complete(prompt)

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Agent_Triage: invalid JSON from LLM, using default")
            parsed = {
                "niveau_gravite": NiveauGravite.consultation_standard.value,
                "justification": "Classification par défaut (réponse LLM invalide).",
            }

        niveau = parsed.get("niveau_gravite", NiveauGravite.consultation_standard.value)
        if niveau not in VALID_LEVELS:
            niveau = NiveauGravite.consultation_standard.value

        sources = _fragments_to_sources(rag_fragments)

        return AgentResult(
            data={
                "niveau_gravite": niveau,
                "justification": parsed.get("justification", ""),
                "sources_documentaires": sources,
            },
            sources=sources,
        )
