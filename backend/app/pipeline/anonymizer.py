"""Patient data anonymizer for the LLM pipeline.

Anonymizes personally identifiable information (PII) before sending data
to external LLM services, while fully preserving clinical data needed for
medical reasoning.

Implements the AnonymizerInterface protocol from the design document.

Anonymization rules (Exigence 11.4):
    - nom/prénom  → PATIENT_<short_hash>
    - téléphone   → TEL_XXXXX
    - adresse     → ADDR_XXXXX
    - identifiant → ID_<temporary_uuid>
    - Clinical data (symptômes, signes vitaux, résultats d'analyses,
      antécédents) is preserved without modification.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class PatientData:
    """Raw patient data entering the pipeline."""

    id: str
    nom: str
    prenom: str
    telephone: str | None = None
    adresse: str | None = None
    symptomes: list[str] = field(default_factory=list)
    signes_vitaux: dict[str, Any] = field(default_factory=dict)
    resultats_analyses: list[dict[str, Any]] = field(default_factory=list)
    antecedents: list[str] = field(default_factory=list)


@dataclass
class AnonymizedPatientData:
    """Patient data with PII replaced by opaque tokens."""

    id: str  # ID_<temporary_uuid>
    nom: str  # PATIENT_<short_hash>
    prenom: str  # PATIENT_<short_hash>
    telephone: str | None = None  # TEL_XXXXX or None
    adresse: str | None = None  # ADDR_XXXXX or None
    symptomes: list[str] = field(default_factory=list)
    signes_vitaux: dict[str, Any] = field(default_factory=dict)
    resultats_analyses: list[dict[str, Any]] = field(default_factory=list)
    antecedents: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_HASH_LENGTH = 8  # characters kept from the hex digest


def _short_hash(value: str) -> str:
    """Return a deterministic short hash (first 8 hex chars of SHA-256)."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:_HASH_LENGTH]


# ---------------------------------------------------------------------------
# Anonymizer
# ---------------------------------------------------------------------------


class PatientAnonymizer:
    """Anonymize / de-anonymize patient data for the LLM pipeline."""

    def anonymize(self, patient_data: PatientData) -> AnonymizedPatientData:
        """Replace PII with opaque tokens; preserve clinical data intact."""
        temp_uuid = str(uuid.uuid4())
        nom_hash = _short_hash(f"nom:{patient_data.nom}")
        prenom_hash = _short_hash(f"prenom:{patient_data.prenom}")

        anonymized_nom = f"PATIENT_{nom_hash}"
        anonymized_prenom = f"PATIENT_{prenom_hash}"
        anonymized_id = f"ID_{temp_uuid}"
        anonymized_tel = "TEL_XXXXX" if patient_data.telephone else None
        anonymized_addr = "ADDR_XXXXX" if patient_data.adresse else None

        anonymized = AnonymizedPatientData(
            id=anonymized_id,
            nom=anonymized_nom,
            prenom=anonymized_prenom,
            telephone=anonymized_tel,
            adresse=anonymized_addr,
            symptomes=list(patient_data.symptomes),
            signes_vitaux=dict(patient_data.signes_vitaux),
            resultats_analyses=list(patient_data.resultats_analyses),
            antecedents=list(patient_data.antecedents),
        )

        # Store the mapping internally so deanonymize_mapping can return it.
        self._last_mapping: dict[str, str] = {
            anonymized_id: patient_data.id,
            anonymized_nom: patient_data.nom,
            anonymized_prenom: patient_data.prenom,
        }
        if patient_data.telephone:
            self._last_mapping["TEL_XXXXX"] = patient_data.telephone
        if patient_data.adresse:
            self._last_mapping["ADDR_XXXXX"] = patient_data.adresse

        return anonymized

    def deanonymize_mapping(
        self, anonymized: AnonymizedPatientData
    ) -> dict[str, str]:
        """Return a mapping from anonymized tokens → original values.

        Must be called after :meth:`anonymize` on the same instance.
        """
        return dict(self._last_mapping)
