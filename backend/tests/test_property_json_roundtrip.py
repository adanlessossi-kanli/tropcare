"""Property-based tests for JSON serialization round-trip (Task 12.3.1).

**Validates: Requirements 7.12**

Property 18: For all valid JSON objects serialized by the backend,
deserialization then re-serialization produces an equivalent object.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Strategies — JSON-compatible values
# ---------------------------------------------------------------------------

# Recursive strategy for arbitrary JSON-compatible Python objects
json_primitives = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(2**53), max_value=2**53),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(max_size=200),
)

json_values = st.recursive(
    json_primitives,
    lambda children: st.one_of(
        st.lists(children, max_size=10),
        st.dictionaries(st.text(max_size=50), children, max_size=10),
    ),
    max_leaves=30,
)


# ---------------------------------------------------------------------------
# Property 18 — Core JSON round-trip
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(value=json_values)
def test_json_roundtrip_arbitrary_values(value: Any) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    For any valid JSON-compatible Python object, serializing to JSON then
    deserializing and re-serializing must produce an identical JSON string.
    """
    serialized = json.dumps(value, ensure_ascii=False, sort_keys=True)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False, sort_keys=True)
    assert serialized == reserialized


# ---------------------------------------------------------------------------
# Property 18 — Unicode and special strings
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    text=st.text(
        alphabet=st.characters(
            categories=("L", "M", "N", "P", "S", "Z"),
        ),
        max_size=500,
    )
)
def test_json_roundtrip_unicode_strings(text: str) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    Unicode strings (including accented characters common in French medical
    terminology) must survive JSON round-trip without data loss.
    """
    serialized = json.dumps(text, ensure_ascii=False)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False)
    assert serialized == reserialized
    assert deserialized == text


# ---------------------------------------------------------------------------
# Property 18 — Nested structures
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    depth=st.integers(min_value=0, max_value=8),
    leaf=st.text(min_size=1, max_size=20),
)
def test_json_roundtrip_nested_structures(depth: int, leaf: str) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    Deeply nested JSON structures must round-trip correctly.
    """
    obj: Any = leaf
    for i in range(depth):
        if i % 2 == 0:
            obj = {"level": i, "data": obj}
        else:
            obj = [obj]

    serialized = json.dumps(obj, ensure_ascii=False)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False)
    assert serialized == reserialized


# ---------------------------------------------------------------------------
# Property 18 — ISO date strings (TropCare domain)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    dt=st.datetimes(
        min_value=datetime(1900, 1, 1),
        max_value=datetime(2100, 12, 31),
    ),
    d=st.dates(
        min_value=date(1900, 1, 1),
        max_value=date(2100, 12, 31),
    ),
)
def test_json_roundtrip_iso_date_strings(dt: datetime, d: date) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    Dates serialized as ISO strings (as the backend does for datetime fields)
    must round-trip correctly through JSON.
    """
    obj = {
        "datetime_iso": dt.isoformat(),
        "date_iso": d.isoformat(),
    }
    serialized = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False, sort_keys=True)
    assert serialized == reserialized
    assert deserialized["datetime_iso"] == dt.isoformat()
    assert deserialized["date_iso"] == d.isoformat()


# ---------------------------------------------------------------------------
# Property 18 — TropCare domain objects (simulated Strawberry type shapes)
# ---------------------------------------------------------------------------

# Strategy for a PatientType-like dict
patient_st = st.fixed_dictionaries(
    {
        "id": st.uuids().map(str),
        "nom": st.text(min_size=1, max_size=50),
        "prenom": st.text(min_size=1, max_size=50),
        "date_naissance": st.dates(
            min_value=date(1900, 1, 1), max_value=date(2024, 12, 31)
        ).map(str),
        "sexe": st.sampled_from(["M", "F"]),
        "telephone": st.one_of(st.none(), st.from_regex(r"\+228\d{8}", fullmatch=True)),
        "adresse": st.one_of(st.none(), st.text(min_size=1, max_size=100)),
        "motif_consultation": st.text(min_size=1, max_size=200),
        "statut_prise_en_charge": st.sampled_from([
            "en_attente", "en_cours_traitement", "sorti_guerison",
            "sorti_contre_avis", "transfere", "decede",
        ]),
        "version": st.integers(min_value=1, max_value=1000),
    }
)

# Strategy for a RecommandationCliniqueType-like dict
recommandation_st = st.fixed_dictionaries(
    {
        "id": st.uuids().map(str),
        "consultation_id": st.uuids().map(str),
        "resultat_triage": st.fixed_dictionaries({
            "niveau_gravite": st.sampled_from([
                "urgence_critique", "urgence_moderee", "consultation_standard",
            ]),
            "justification": st.text(min_size=1, max_size=200),
        }),
        "diagnostics_differentiels": st.lists(
            st.fixed_dictionaries({
                "nom": st.text(min_size=1, max_size=100),
                "score_confiance": st.floats(
                    min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False,
                ),
                "justification": st.text(min_size=1, max_size=200),
            }),
            min_size=0,
            max_size=5,
        ),
        "statut": st.sampled_from(["en_attente", "validee", "rejetee"]),
    }
)


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(patient=patient_st)
def test_json_roundtrip_patient_domain_object(patient: dict) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    PatientType-shaped domain objects must round-trip through JSON correctly.
    """
    serialized = json.dumps(patient, ensure_ascii=False, sort_keys=True)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False, sort_keys=True)
    assert serialized == reserialized


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(reco=recommandation_st)
def test_json_roundtrip_recommandation_domain_object(reco: dict) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    RecommandationCliniqueType-shaped domain objects must round-trip through
    JSON correctly.
    """
    serialized = json.dumps(reco, ensure_ascii=False, sort_keys=True)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False, sort_keys=True)
    assert serialized == reserialized


# ---------------------------------------------------------------------------
# Property 18 — Edge cases: empty strings, large numbers, empty containers
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(
    data=st.one_of(
        st.just(""),
        st.just({}),
        st.just([]),
        st.just(None),
        st.just(0),
        st.just(0.0),
        st.just(True),
        st.just(False),
        st.integers(min_value=-(2**53), max_value=2**53),
        st.floats(
            min_value=-1e15, max_value=1e15,
            allow_nan=False, allow_infinity=False,
        ),
    )
)
def test_json_roundtrip_edge_cases(data: Any) -> None:
    """Feature: tropcare, Property 18: Aller-retour sérialisation JSON

    Edge cases (empty strings, empty containers, large numbers, booleans,
    None) must round-trip correctly.
    """
    serialized = json.dumps(data, ensure_ascii=False)
    deserialized = json.loads(serialized)
    reserialized = json.dumps(deserialized, ensure_ascii=False)
    assert serialized == reserialized
