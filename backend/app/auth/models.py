"""Pydantic schemas for authentication endpoints."""

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """POST /api/v1/auth/login request body."""

    email: str
    motDePasse: str


class UtilisateurInfo(BaseModel):
    """Public user information returned after login."""

    id: str
    nom: str
    prenom: str
    email: str
    role: str
    actif: bool
    changement_mdp_requis: bool = False


class AuthPayload(BaseModel):
    """Response body for successful login."""

    accessToken: str
    utilisateur: UtilisateurInfo


class ChangePasswordRequest(BaseModel):
    """POST /api/v1/auth/change-password request body."""

    ancienMotDePasse: str
    nouveauMotDePasse: str
