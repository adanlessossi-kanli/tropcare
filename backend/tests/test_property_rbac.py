"""Property-based tests for role-based access control (Task 12.3.4).

**Validates: Requirements 4.5, 5.5, 8.4**

Property 17: For any user and any protected operation (knowledge base management,
user management, RAM data import, threshold configuration), the operation SHALL
succeed if and only if the user has the administrateur role; médecin and infirmier
roles SHALL be rejected.
"""

from __future__ import annotations

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.auth.permissions import Permission, has_permission


# ---------------------------------------------------------------------------
# Constants derived from the permission matrix
# ---------------------------------------------------------------------------

ALL_PERMISSIONS = list(Permission)

ADMIN_ONLY_PERMISSIONS = [
    Permission.GERER_BASE_CONNAISSANCES,
    Permission.GERER_UTILISATEURS,
    Permission.CONFIGURER_SEUILS,
    Permission.JOURNAUX_AUDIT_TOUS,
    Permission.GERER_CATEGORIES_EPIDEMIO,
    Permission.IMPORTER_DONNEES_RAM,
]

NON_ADMIN_ROLES = ["medecin", "infirmier"]

ALL_ROLES = ["medecin", "infirmier", "administrateur"]

COMMON_PERMISSIONS = [
    Permission.CREER_PATIENT,
    Permission.CONSULTER_PATIENT,
    Permission.MODIFIER_PATIENT,
    Permission.ENREGISTRER_SORTIE_TRANSFERT,
    Permission.DECLENCHER_PIPELINE,
    Permission.VALIDER_REJETER_RECOMMANDATION,
]

# Permissions that médecin has
MEDECIN_PERMISSIONS = {
    Permission.CREER_PATIENT,
    Permission.CONSULTER_PATIENT,
    Permission.MODIFIER_PATIENT,
    Permission.ENREGISTRER_SORTIE_TRANSFERT,
    Permission.ENREGISTRER_DECES,
    Permission.DECLENCHER_PIPELINE,
    Permission.VALIDER_REJETER_RECOMMANDATION,
    Permission.JOURNAUX_AUDIT_PROPRES,
}


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

non_admin_role_strategy = st.sampled_from(NON_ADMIN_ROLES)
admin_only_perm_strategy = st.sampled_from(ADMIN_ONLY_PERMISSIONS)
all_perm_strategy = st.sampled_from(ALL_PERMISSIONS)
all_role_strategy = st.sampled_from(ALL_ROLES)
common_perm_strategy = st.sampled_from(COMMON_PERMISSIONS)

# Unknown role names: arbitrary text that is NOT a known role
unknown_role_strategy = st.text(min_size=1, max_size=50).filter(
    lambda r: r not in ALL_ROLES
)


# ---------------------------------------------------------------------------
# Property 17.1 — Admin-only permissions denied for non-admin roles (Req 4.5, 5.5, 8.4)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(role=non_admin_role_strategy, perm=admin_only_perm_strategy)
def test_admin_only_permissions_denied_for_non_admin(role: str, perm: Permission) -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 4.5, 5.5, 8.4**

    For any non-admin role and any admin-only permission, has_permission must
    return False.
    """
    assert has_permission(role, perm) is False, (
        f"Role '{role}' should NOT have permission '{perm.value}'"
    )


# ---------------------------------------------------------------------------
# Property 17.2 — Admin has all permissions (Req 8.4)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(perm=all_perm_strategy)
def test_admin_has_all_permissions(perm: Permission) -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 4.5, 5.5, 8.4**

    For any permission in the Permission enum, has_permission("administrateur", perm)
    must return True.
    """
    assert has_permission("administrateur", perm) is True, (
        f"Administrateur should have permission '{perm.value}'"
    )


# ---------------------------------------------------------------------------
# Property 17.3 — Infirmier cannot register death (Req 8.4)
# ---------------------------------------------------------------------------


def test_infirmier_cannot_register_death() -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 8.4**

    has_permission("infirmier", ENREGISTRER_DECES) must return False.
    """
    assert has_permission("infirmier", Permission.ENREGISTRER_DECES) is False, (
        "Infirmier should NOT have ENREGISTRER_DECES permission"
    )


# ---------------------------------------------------------------------------
# Property 17.4 — Common permissions shared by all roles (Req 8.4)
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(role=all_role_strategy, perm=common_perm_strategy)
def test_common_permissions_shared_by_all_roles(role: str, perm: Permission) -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 8.4**

    For any known role and any common permission (CREER_PATIENT, CONSULTER_PATIENT,
    MODIFIER_PATIENT, ENREGISTRER_SORTIE_TRANSFERT, DECLENCHER_PIPELINE,
    VALIDER_REJETER_RECOMMANDATION), has_permission must return True.
    """
    assert has_permission(role, perm) is True, (
        f"Role '{role}' should have common permission '{perm.value}'"
    )


# ---------------------------------------------------------------------------
# Property 17.5 — Unknown roles have no permissions (Req 8.4)
# ---------------------------------------------------------------------------


@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
@given(role=unknown_role_strategy, perm=all_perm_strategy)
def test_unknown_roles_have_no_permissions(role: str, perm: Permission) -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 8.4**

    For any unknown role string, has_permission must return False for all permissions.
    """
    assert has_permission(role, perm) is False, (
        f"Unknown role '{role}' should NOT have permission '{perm.value}'"
    )


# ---------------------------------------------------------------------------
# Property 17.6 — Admin permission set is superset of médecin (Req 8.4)
# ---------------------------------------------------------------------------


def test_admin_superset_of_medecin() -> None:
    """Feature: tropcare, Property 17: Contrôle d'accès basé sur les rôles

    **Validates: Requirements 8.4**

    The set of permissions granted to administrateur must be a superset of
    the permissions granted to médecin.
    """
    admin_perms = {p for p in ALL_PERMISSIONS if has_permission("administrateur", p)}
    medecin_perms = {p for p in ALL_PERMISSIONS if has_permission("medecin", p)}
    assert medecin_perms.issubset(admin_perms), (
        f"Médecin permissions not a subset of admin: "
        f"extra = {medecin_perms - admin_perms}"
    )
