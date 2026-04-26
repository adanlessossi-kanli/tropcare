"""REST endpoints for authentication (Req 7.14, 8.1, 8.2, 8.5, 8.12, 11.6)."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthPayload, ChangePasswordRequest, LoginRequest, UtilisateurInfo
from app.auth.service import AUTH_001_INVALID_CREDENTIALS, AuthError, AuthService
from app.db.models import Utilisateur
from app.db.session import get_db_session
from app.ratelimit.middleware import limiter

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

GENERIC_ERROR_MESSAGE = "Identifiants invalides"
MAX_FAILED_ATTEMPTS = 5
REFRESH_COOKIE_MAX_AGE = 604800  # 7 days in seconds


def _error_response(code: str, message: str, status_code: int) -> HTTPException:
    """Build a structured error HTTPException."""
    correlation_id = str(uuid.uuid4())
    return HTTPException(
        status_code=status_code,
        detail={
            "error": {
                "code": code,
                "message": message,
                "correlation_id": correlation_id,
            }
        },
    )


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Set the refresh_token cookie with secure defaults."""
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=REFRESH_COOKIE_MAX_AGE,
        path="/api/v1/auth",
    )


def _extract_bearer_token(authorization: str | None) -> str:
    """Extract the token from an Authorization: Bearer header."""
    if not authorization or not authorization.startswith("Bearer "):
        raise _error_response("AUTH_001", "Jeton d'accès manquant", 401)
    return authorization[len("Bearer "):]


# ---------------------------------------------------------------------------
# POST /login
# ---------------------------------------------------------------------------

@router.post("/login")
@limiter.limit("10/minute")
async def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Authenticate a user and return tokens.

    Handles account locking after 5 consecutive failed attempts (Req 11.6).
    Always returns a generic error message on failure (Req 8.2).
    """
    auth_service = AuthService()

    try:
        access_token, refresh_token, user = await auth_service.login(
            body.email, body.motDePasse, db,
        )
    except AuthError:
        # On failure, increment failed attempts if the user exists
        result = await db.execute(
            select(Utilisateur).where(Utilisateur.email == body.email)
        )
        existing_user = result.scalar_one_or_none()

        if existing_user is not None and not existing_user.verrouille:
            existing_user.tentatives_echouees += 1
            if existing_user.tentatives_echouees >= MAX_FAILED_ATTEMPTS:
                existing_user.verrouille = True
            existing_user.modifie_le = datetime.now(timezone.utc)
            await db.commit()
        else:
            # Still commit any changes from the service layer
            await db.commit()

        raise _error_response(AUTH_001_INVALID_CREDENTIALS, GENERIC_ERROR_MESSAGE, 401)

    await db.commit()

    _set_refresh_cookie(response, refresh_token)

    payload = AuthPayload(
        accessToken=access_token,
        utilisateur=UtilisateurInfo(
            id=str(user.id),
            nom=user.nom,
            prenom=user.prenom,
            email=user.email,
            role=user.role,
            actif=user.actif,
            changement_mdp_requis=user.changement_mdp_requis,
        ),
    )
    return payload.model_dump()


# ---------------------------------------------------------------------------
# POST /logout
# ---------------------------------------------------------------------------

@router.post("/logout")
async def logout(
    authorization: str | None = Header(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Logout: revoke the session and add access token to revocation list."""
    token = _extract_bearer_token(authorization)
    auth_service = AuthService()

    try:
        await auth_service.logout(token, db)
        await db.commit()
    except Exception:
        raise _error_response("AUTH_001", "Jeton invalide", 401)

    return {"success": True}


# ---------------------------------------------------------------------------
# POST /refresh
# ---------------------------------------------------------------------------

@router.post("/refresh")
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Rotate refresh token and issue a new access token."""
    if not refresh_token:
        raise _error_response("AUTH_001", "Refresh token manquant", 401)

    auth_service = AuthService()

    try:
        new_access, new_refresh = await auth_service.refresh_tokens(refresh_token, db)
        await db.commit()
    except AuthError:
        await db.commit()
        raise _error_response("AUTH_001", "Refresh token invalide", 401)

    _set_refresh_cookie(response, new_refresh)

    return {"accessToken": new_access}


# ---------------------------------------------------------------------------
# POST /change-password
# ---------------------------------------------------------------------------

@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    authorization: str | None = Header(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Change the authenticated user's password."""
    token = _extract_bearer_token(authorization)
    auth_service = AuthService()

    try:
        claims = auth_service.verify_access_token(token)
    except Exception:
        raise _error_response("AUTH_001", "Jeton invalide", 401)

    user_id = uuid.UUID(claims["sub"])

    try:
        await auth_service.change_password(
            user_id, body.ancienMotDePasse, body.nouveauMotDePasse, db,
        )
        await db.commit()
    except AuthError as exc:
        raise _error_response(exc.code, exc.message, 400)

    return {"success": True}
