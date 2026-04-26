"""Authentication service — pure business logic layer.

Handles JWT RS256 token generation/verification, refresh token rotation,
session management, password policy, and initial admin account creation.
"""

import hashlib
import logging
import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt as _bcrypt
import jwt
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.enums import Role
from app.db.models import RevocationToken, Session, Utilisateur

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)
MAX_SESSIONS_PER_USER = 3
INITIAL_ADMIN_PASSWORD_LENGTH = 20
MIN_PASSWORD_LENGTH = 12
SPECIAL_CHARS = "!@#$%^&*()-_=+[]{}|;:',.<>?/`~"

# Error codes
AUTH_001_INVALID_CREDENTIALS = "AUTH_001"
AUTH_004_ACCOUNT_LOCKED = "AUTH_004"
AUTH_005_PASSWORD_CHANGE_REQUIRED = "AUTH_005"
AUTH_006_SESSION_LIMIT_EXCEEDED = "AUTH_006"


class AuthError(Exception):
    """Raised when an authentication operation fails."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _hash_refresh_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a raw refresh token."""
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _generate_refresh_token() -> str:
    """Generate a cryptographically-random opaque refresh token."""
    return secrets.token_urlsafe(48)


def _hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return _bcrypt.hashpw(password.encode(), _bcrypt.gensalt(rounds=12)).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain password against a bcrypt hash."""
    return _bcrypt.checkpw(plain.encode(), hashed.encode())


def validate_password_policy(password: str) -> bool:
    """Check that *password* satisfies the password policy.

    Policy (Req 11.5):
    - At least 12 characters
    - At least 1 uppercase letter
    - At least 1 lowercase letter
    - At least 1 digit
    - At least 1 special character
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        return False
    if not any(c.isupper() for c in password):
        return False
    if not any(c.islower() for c in password):
        return False
    if not any(c.isdigit() for c in password):
        return False
    if not any(c in SPECIAL_CHARS for c in password):
        return False
    return True


def _generate_initial_admin_password() -> str:
    """Generate a random 20-char password that satisfies the policy."""
    # Guarantee at least one of each required category
    guaranteed = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(SPECIAL_CHARS),
    ]
    remaining_length = INITIAL_ADMIN_PASSWORD_LENGTH - len(guaranteed)
    pool = string.ascii_letters + string.digits + SPECIAL_CHARS
    rest = [secrets.choice(pool) for _ in range(remaining_length)]
    combined = guaranteed + rest
    # Shuffle so the guaranteed chars aren't always at the start
    secrets.SystemRandom().shuffle(combined)
    return "".join(combined)


class AuthService:
    """Pure business-logic authentication service.

    Every public method receives an ``AsyncSession`` so the caller controls
    the database transaction boundary.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._private_key = settings.jwt_private_key
        self._public_key = settings.jwt_public_key

    # ------------------------------------------------------------------
    # JWT generation & verification
    # ------------------------------------------------------------------

    def create_access_token(
        self,
        user_id: str,
        role: str,
        session_id: str,
    ) -> str:
        """Create a signed RS256 JWT access token."""
        now = datetime.now(timezone.utc)
        jti = str(uuid.uuid4())
        payload = {
            "sub": user_id,
            "role": role,
            "jti": jti,
            "iat": now,
            "exp": now + ACCESS_TOKEN_LIFETIME,
            "session_id": session_id,
        }
        return jwt.encode(payload, self._private_key, algorithm="RS256")

    def verify_access_token(self, token: str) -> dict:
        """Decode and verify an RS256 JWT access token.

        Raises ``jwt.ExpiredSignatureError`` or ``jwt.InvalidTokenError``
        on failure.
        """
        return jwt.decode(token, self._public_key, algorithms=["RS256"])

    async def is_token_revoked(self, jti: str, db: AsyncSession) -> bool:
        """Return True if the access token identified by *jti* is revoked."""
        result = await db.execute(
            select(RevocationToken).where(RevocationToken.jeton_acces_jti == jti)
        )
        return result.scalar_one_or_none() is not None

    async def revoke_access_token(
        self, jti: str, exp: datetime, db: AsyncSession
    ) -> None:
        """Add an access token to the revocation list."""
        revocation = RevocationToken(jeton_acces_jti=jti, expire_le=exp)
        db.add(revocation)
        await db.flush()

    # ------------------------------------------------------------------
    # Refresh token helpers
    # ------------------------------------------------------------------

    async def _create_session(
        self,
        user_id: uuid.UUID,
        raw_refresh_token: str,
        db: AsyncSession,
    ) -> Session:
        """Persist a new session row with the hashed refresh token."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        session = Session(
            utilisateur_id=user_id,
            refresh_token_hash=_hash_refresh_token(raw_refresh_token),
            cree_le=now,
            expire_le=now + REFRESH_TOKEN_LIFETIME,
            revoquee=False,
        )
        db.add(session)
        await db.flush()
        return session

    async def _enforce_session_limit(
        self, user_id: uuid.UUID, db: AsyncSession
    ) -> None:
        """Evict the oldest active session if the user already has MAX sessions."""
        result = await db.execute(
            select(Session)
            .where(Session.utilisateur_id == user_id, Session.revoquee == False)  # noqa: E712
            .order_by(Session.cree_le.asc())
        )
        active_sessions = list(result.scalars().all())
        while len(active_sessions) >= MAX_SESSIONS_PER_USER:
            oldest = active_sessions.pop(0)
            oldest.revoquee = True
            await db.flush()

    async def _invalidate_all_sessions(
        self, user_id: uuid.UUID, db: AsyncSession
    ) -> None:
        """Revoke every active session for a user (Req 8.10, 8.19)."""
        await db.execute(
            update(Session)
            .where(Session.utilisateur_id == user_id, Session.revoquee == False)  # noqa: E712
            .values(revoquee=True)
        )
        await db.flush()

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------

    async def login(
        self, email: str, password: str, db: AsyncSession
    ) -> tuple[str, str, Utilisateur]:
        """Authenticate a user and return (access_token, refresh_token, user).

        Raises ``AuthError`` on failure.
        """
        result = await db.execute(
            select(Utilisateur).where(Utilisateur.email == email)
        )
        user = result.scalar_one_or_none()

        if user is None or not _verify_password(password, user.mot_de_passe_hash):
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Identifiants invalides")

        if user.verrouille:
            raise AuthError(AUTH_004_ACCOUNT_LOCKED, "Compte verrouillé")

        if not user.actif:
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Identifiants invalides")

        # Reset failed attempts on successful login
        user.tentatives_echouees = 0
        await db.flush()

        # Enforce session limit (evict oldest if needed)
        await self._enforce_session_limit(user.id, db)

        # Create refresh token + session
        raw_refresh = _generate_refresh_token()
        session = await self._create_session(user.id, raw_refresh, db)

        # Create access token
        access_token = self.create_access_token(
            user_id=str(user.id),
            role=user.role,
            session_id=str(session.id),
        )

        return access_token, raw_refresh, user

    # ------------------------------------------------------------------
    # Refresh token rotation
    # ------------------------------------------------------------------

    async def refresh_tokens(
        self, raw_refresh_token: str, db: AsyncSession
    ) -> tuple[str, str]:
        """Rotate tokens: validate old refresh, issue new access + refresh.

        On invalid/expired refresh token, invalidate ALL sessions for the
        user (Req 8.10).

        Returns (new_access_token, new_raw_refresh_token).
        """
        token_hash = _hash_refresh_token(raw_refresh_token)

        result = await db.execute(
            select(Session).where(
                Session.refresh_token_hash == token_hash,
                Session.revoquee == False,  # noqa: E712
            )
        )
        session = result.scalar_one_or_none()

        if session is None:
            # Try to find the session even if revoked to identify the user
            result2 = await db.execute(
                select(Session).where(Session.refresh_token_hash == token_hash)
            )
            old_session = result2.scalar_one_or_none()
            if old_session is not None:
                await self._invalidate_all_sessions(old_session.utilisateur_id, db)
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Refresh token invalide")

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if session.expire_le < now:
            await self._invalidate_all_sessions(session.utilisateur_id, db)
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Refresh token expiré")

        # Invalidate old session
        session.revoquee = True
        await db.flush()

        # Load user
        user_result = await db.execute(
            select(Utilisateur).where(Utilisateur.id == session.utilisateur_id)
        )
        user = user_result.scalar_one()

        # Create new session + tokens
        new_raw_refresh = _generate_refresh_token()
        new_session = await self._create_session(user.id, new_raw_refresh, db)

        new_access = self.create_access_token(
            user_id=str(user.id),
            role=user.role,
            session_id=str(new_session.id),
        )

        return new_access, new_raw_refresh

    # ------------------------------------------------------------------
    # Logout
    # ------------------------------------------------------------------

    async def logout(
        self, access_token: str, db: AsyncSession
    ) -> None:
        """Logout: revoke the refresh token session and add access token to
        the revocation list (Req 8.12).
        """
        payload = self.verify_access_token(access_token)
        session_id = payload.get("session_id")
        jti = payload["jti"]
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)

        # Revoke the session (refresh token)
        if session_id:
            result = await db.execute(
                select(Session).where(Session.id == uuid.UUID(session_id))
            )
            session = result.scalar_one_or_none()
            if session is not None:
                session.revoquee = True

        # Add access token to revocation list
        await self.revoke_access_token(jti, exp, db)

    # ------------------------------------------------------------------
    # Password management
    # ------------------------------------------------------------------

    async def change_password(
        self,
        user_id: uuid.UUID,
        old_password: str,
        new_password: str,
        db: AsyncSession,
    ) -> None:
        """Change a user's password after verifying the old one."""
        result = await db.execute(
            select(Utilisateur).where(Utilisateur.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Utilisateur introuvable")

        if not _verify_password(old_password, user.mot_de_passe_hash):
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Ancien mot de passe incorrect")

        if not validate_password_policy(new_password):
            raise AuthError(
                AUTH_001_INVALID_CREDENTIALS,
                "Le mot de passe ne respecte pas la politique de sécurité "
                "(min 12 caractères, 1 majuscule, 1 minuscule, 1 chiffre, 1 caractère spécial)",
            )

        user.mot_de_passe_hash = _hash_password(new_password)
        user.changement_mdp_requis = False
        user.modifie_le = datetime.now(timezone.utc)
        await db.flush()

    async def admin_reset_password(
        self,
        target_user_id: uuid.UUID,
        new_password: str,
        db: AsyncSession,
    ) -> None:
        """Admin resets a user's password and invalidates all sessions (Req 8.19)."""
        if not validate_password_policy(new_password):
            raise AuthError(
                AUTH_001_INVALID_CREDENTIALS,
                "Le mot de passe ne respecte pas la politique de sécurité",
            )

        result = await db.execute(
            select(Utilisateur).where(Utilisateur.id == target_user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Utilisateur introuvable")

        user.mot_de_passe_hash = _hash_password(new_password)
        user.changement_mdp_requis = True
        user.modifie_le = datetime.now(timezone.utc)
        await db.flush()

        # Invalidate all sessions for the target user
        await self._invalidate_all_sessions(target_user_id, db)

    # ------------------------------------------------------------------
    # Protection of last admin account (Req 8.15)
    # ------------------------------------------------------------------

    async def check_last_admin(
        self, user_id: uuid.UUID, db: AsyncSession
    ) -> bool:
        """Return True if *user_id* is the last active admin.

        Used to prevent deactivation/deletion of the last admin account.
        """
        result = await db.execute(
            select(func.count())
            .select_from(Utilisateur)
            .where(
                Utilisateur.role == Role.administrateur.value,
                Utilisateur.actif == True,  # noqa: E712
            )
        )
        active_admin_count = result.scalar_one()

        # Check if the target user is an admin
        user_result = await db.execute(
            select(Utilisateur).where(Utilisateur.id == user_id)
        )
        user = user_result.scalar_one_or_none()
        if user is None or user.role != Role.administrateur.value:
            return False

        return active_admin_count <= 1

    async def deactivate_user(
        self, user_id: uuid.UUID, db: AsyncSession
    ) -> None:
        """Deactivate a user account, rejecting if it's the last admin."""
        if await self.check_last_admin(user_id, db):
            raise AuthError(
                "GEN_004",
                "Impossible de désactiver le dernier compte administrateur actif",
            )

        result = await db.execute(
            select(Utilisateur).where(Utilisateur.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise AuthError(AUTH_001_INVALID_CREDENTIALS, "Utilisateur introuvable")

        user.actif = False
        user.modifie_le = datetime.now(timezone.utc)
        await db.flush()

        # Invalidate all sessions
        await self._invalidate_all_sessions(user_id, db)

    # ------------------------------------------------------------------
    # Initial admin account creation (Req 8.13, 8.14)
    # ------------------------------------------------------------------

    async def ensure_initial_admin(self, db: AsyncSession) -> None:
        """Create the initial admin account if no users exist in the DB.

        Uses INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD from env if set,
        otherwise generates a random password logged once at startup.
        """
        from app.config import get_settings

        result = await db.execute(select(func.count()).select_from(Utilisateur))
        user_count = result.scalar_one()

        if user_count > 0:
            return

        settings = get_settings()
        email = settings.INITIAL_ADMIN_EMAIL
        password = settings.INITIAL_ADMIN_PASSWORD or _generate_initial_admin_password()
        hashed = _hash_password(password)

        admin = Utilisateur(
            nom="Admin",
            prenom="Initial",
            email=email,
            mot_de_passe_hash=hashed,
            role=Role.administrateur.value,
            actif=True,
            changement_mdp_requis=not bool(settings.INITIAL_ADMIN_PASSWORD),
        )
        db.add(admin)
        await db.flush()

        if settings.INITIAL_ADMIN_PASSWORD:
            logger.warning(
                "=== INITIAL ADMIN ACCOUNT CREATED (from env) ===\n"
                "  Email:    %s\n"
                "  Password: (set via INITIAL_ADMIN_PASSWORD)\n"
                "=================================================",
                email,
            )
        else:
            logger.warning(
                "=== INITIAL ADMIN ACCOUNT CREATED ===\n"
                "  Email:    %s\n"
                "  Password: %s\n"
                "  ** Change this password immediately at first login **\n"
                "=====================================",
                email,
                password,
            )
