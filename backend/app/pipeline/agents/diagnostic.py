"""Agent_Diagnostic — generates differential diagnostics with confidence scores.

Filters diagnostics: only those with Score_Confiance >= 0.3 are retained.
Calls RAG + LLM.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.pipeline.types import AgentContext, AgentResult, LLMClientInterface, StubLLMClient
from app.rag.service import RAGFragment

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = 0.3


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


def _build_diagnostic_prompt(context: AgentContext, fragments: list[RAGFragment]) -> str:
    fragments_text = "\n".join(
        f"- [{f.document_name}] {f.content[:200]}" for f in fragments
    )
    triage_info = ""
    if context.triage_result:
        triage_info = (
            f"Résultat du triage : {context.triage_result.get('niveau_gravite', 'inconnu')} — "
            f"{context.triage_result.get('justification', '')}\n\n"
        )
    return (
        "Tu es un agent de diagnostic médical spécialisé en maladies tropicales au Togo.\n"
        "Génère une liste de diagnostics différentiels avec un score de confiance [0.0, 1.0].\n\n"
        f"{triage_info}"
        f"Symptômes : {', '.join(context.symptoms)}\n"
        f"Signes vitaux : {json.dumps(context.vital_signs)}\n"
        f"Antécédents : {', '.join(context.medical_history)}\n\n"
        f"Contexte documentaire :\n{fragments_text}\n\n"
        'Réponds en JSON : {{"diagnostics": [{{"nom": "...", "score_confiance": 0.0, "justification": "..."}}]}}'
    )


class AgentDiagnostic:
    """Generates differential diagnostics with confidence scores, filtering >= 0.3."""

    def __init__(self, llm_client: LLMClientInterface | None = None) -> None:
        self._llm = llm_client or StubLLMClient()

    async def process(
        self,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
        timeout: float = 10.0,
    ) -> AgentResult:
        prompt = _build_diagnostic_prompt(context, rag_fragments)
        raw = await self._llm.complete(prompt)

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Agent_Diagnostic: invalid JSON from LLM, using empty list")
            parsed = {"diagnostics": []}

        diagnostics_raw = parsed.get("diagnostics", [])
        sources = _fragments_to_sources(rag_fragments)

        # Filter by confidence threshold
        retained: list[dict[str, Any]] = []
        for diag in diagnostics_raw:
            score = float(diag.get("score_confiance", 0.0))
            # Clamp to [0.0, 1.0]
            score = max(0.0, min(1.0, score))
            if score >= CONFIDENCE_THRESHOLD:
                retained.append(
                    {
                        "nom": diag.get("nom", "Inconnu"),
                        "score_confiance": score,
                        "justification": diag.get("justification", ""),
                        "sources_documentaires": sources,
                    }
                )

        # Sort by confidence descending
        retained.sort(key=lambda d: d["score_confiance"], reverse=True)

        return AgentResult(
            data={"diagnostics": retained},
            sources=sources,
        )
