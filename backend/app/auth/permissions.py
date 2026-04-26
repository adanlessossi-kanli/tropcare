"""Role-based permission matrix and FastAPI dependency for authorization.

Implements the permissions matrix from the design document (Req 8.3, 8.4).
"""

import uuid
from enum import Enum

from fastapi import HTTPException, Request


class Permission(str, Enum):
    """Actions that can be gated by role."""

    # Patient management
    CREER_PATIENT = "creer_patient"
    CONSULTER_PATIENT = "consulter_patient"
    MODIFIER_PATIENT = "modifier_patient"
    ENREGISTRER_SORTIE_TRANSFERT = "enregistrer_sortie_transfert"
    ENREGISTRER_DECES = "enregistrer_deces"

    # Clinical pipeline
    DECLENCHER_PIPELINE = "declencher_pipeline"
    VALIDER_REJETER_RECOMMANDATION = "valider_rejeter_recommandation"

    # Administration
    GERER_BASE_CONNAISSANCES = "gerer_base_connaissances"
    GERER_UTILISATEURS = "gerer_utilisateurs"
    CONFIGURER_SEUILS = "configurer_seuils"
    GERER_CATEGORIES_EPIDEMIO = "gerer_categories_epidemio"
    IMPORTER_DONNEES_RAM = "importer_donnees_ram"

    # Audit
    JOURNAUX_AUDIT_PROPRES = "journaux_audit_propres"
    JOURNAUX_AUDIT_TOUS = "journaux_audit_tous"


# ---------------------------------------------------------------------------
# Permission matrix
# ---------------------------------------------------------------------------

_ROLE_PERMISSIONS: dict[str, set[Permission]] = {
    "medecin": {
        Permission.CREER_PATIENT,
        Permission.CONSULTER_PATIENT,
        Permission.MODIFIER_PATIENT,
        Permission.ENREGISTRER_SORTIE_TRANSFERT,
        Permission.ENREGISTRER_DECES,
        Permission.DECLENCHER_PIPELINE,
        Permission.VALIDER_REJETER_RECOMMANDATION,
        Permission.JOURNAUX_AUDIT_PROPRES,
    },
    "infirmier": {
        Permission.CREER_PATIENT,
        Permission.CONSULTER_PATIENT,
        Permission.MODIFIER_PATIENT,
        Permission.ENREGISTRER_SORTIE_TRANSFERT,
        Permission.DECLENCHER_PIPELINE,
        Permission.VALIDER_REJETER_RECOMMANDATION,
    },
    "administrateur": {
        Permission.CREER_PATIENT,
        Permission.CONSULTER_PATIENT,
        Permission.MODIFIER_PATIENT,
        Permission.ENREGISTRER_SORTIE_TRANSFERT,
        Permission.ENREGISTRER_DECES,
        Permission.DECLENCHER_PIPELINE,
        Permission.VALIDER_REJETER_RECOMMANDATION,
        Permission.GERER_BASE_CONNAISSANCES,
        Permission.GERER_UTILISATEURS,
        Permission.CONFIGURER_SEUILS,
        Permission.JOURNAUX_AUDIT_PROPRES,
        Permission.JOURNAUX_AUDIT_TOUS,
        Permission.GERER_CATEGORIES_EPIDEMIO,
        Permission.IMPORTER_DONNEES_RAM,
    },
}


def has_permission(role: str, permission: str) -> bool:
    """Return True if *role* is allowed to perform *permission*."""
    allowed = _ROLE_PERMISSIONS.get(role)
    if allowed is None:
        return False
    return permission in allowed


def require_permission(permission: str):
    """FastAPI dependency that checks the current user's role.

    Reads ``request.state.user_role`` (set by the auth middleware) and
    raises HTTP 403 if the role lacks the requested permission.
    """

    async def _check(request: Request) -> None:
        role: str | None = getattr(request.state, "user_role", None)
        if role is None:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": {
                        "code": "AUTH_001",
                        "message": "Authentification requise",
                        "correlation_id": str(uuid.uuid4()),
                    }
                },
            )
        if not has_permission(role, permission):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": {
                        "code": "AUTH_003",
                        "message": "Permissions insuffisantes",
                        "correlation_id": str(uuid.uuid4()),
                    }
                },
            )

    return _check
