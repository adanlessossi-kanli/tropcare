"""Unit tests for the patient data anonymizer (Task 10.1)."""

from __future__ import annotations

import uuid

from app.pipeline.anonymizer import (
    AnonymizedPatientData,
    PatientAnonymizer,
    PatientData,
    _short_hash,
)


def _sample_patient(**overrides) -> PatientData:
    defaults = dict(
        id=str(uuid.uuid4()),
        nom="Koffi",
        prenom="Ama",
        telephone="+22890123456",
        adresse="12 Rue de Lomé, Lomé",
        symptomes=["fièvre", "céphalées"],
        signes_vitaux={"temperature": 39.2, "tension": "12/8"},
        resultats_analyses=[{"type": "biologie", "valeur": 42}],
        antecedents=["paludisme 2023"],
    )
    defaults.update(overrides)
    return PatientData(**defaults)


class TestShortHash:
    def test_deterministic(self):
        assert _short_hash("hello") == _short_hash("hello")

    def test_length(self):
        assert len(_short_hash("anything")) == 8

    def test_different_inputs_differ(self):
        assert _short_hash("a") != _short_hash("b")


class TestAnonymize:
    def test_nom_replaced(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert result.nom.startswith("PATIENT_")
        assert "Koffi" not in result.nom

    def test_prenom_replaced(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert result.prenom.startswith("PATIENT_")
        assert "Ama" not in result.prenom

    def test_telephone_replaced(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert result.telephone == "TEL_XXXXX"

    def test_adresse_replaced(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert result.adresse == "ADDR_XXXXX"

    def test_id_replaced(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert result.id.startswith("ID_")
        # The UUID part should be valid
        uuid_part = result.id[3:]
        uuid.UUID(uuid_part)  # raises if invalid

    def test_clinical_data_preserved(self):
        patient = _sample_patient()
        anon = PatientAnonymizer()
        result = anon.anonymize(patient)

        assert result.symptomes == patient.symptomes
        assert result.signes_vitaux == patient.signes_vitaux
        assert result.resultats_analyses == patient.resultats_analyses
        assert result.antecedents == patient.antecedents

    def test_none_telephone_stays_none(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient(telephone=None))
        assert result.telephone is None

    def test_none_adresse_stays_none(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient(adresse=None))
        assert result.adresse is None

    def test_returns_anonymized_type(self):
        anon = PatientAnonymizer()
        result = anon.anonymize(_sample_patient())
        assert isinstance(result, AnonymizedPatientData)


class TestDeanonymizeMapping:
    def test_mapping_contains_original_values(self):
        patient = _sample_patient()
        anon = PatientAnonymizer()
        anonymized = anon.anonymize(patient)
        mapping = anon.deanonymize_mapping(anonymized)

        assert mapping[anonymized.id] == patient.id
        assert mapping[anonymized.nom] == patient.nom
        assert mapping["TEL_XXXXX"] == patient.telephone
        assert mapping["ADDR_XXXXX"] == patient.adresse

    def test_mapping_without_optional_fields(self):
        patient = _sample_patient(telephone=None, adresse=None)
        anon = PatientAnonymizer()
        anonymized = anon.anonymize(patient)
        mapping = anon.deanonymize_mapping(anonymized)

        assert "TEL_XXXXX" not in mapping
        assert "ADDR_XXXXX" not in mapping

    def test_mapping_is_independent_copy(self):
        anon = PatientAnonymizer()
        anonymized = anon.anonymize(_sample_patient())
        m1 = anon.deanonymize_mapping(anonymized)
        m2 = anon.deanonymize_mapping(anonymized)
        assert m1 == m2
        assert m1 is not m2
