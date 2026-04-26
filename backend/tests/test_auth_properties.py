"""Property-based tests for authentication (Tasks 3.5.1–3.5.12).

Uses Hypothesis with an in-memory SQLite async database for isolation.
Each test validates a specific security property of the auth system.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.service import (
    AuthError,
    AuthService,
    SPECIAL_CHARS,
    validate_password_policy,
    _hash_password,
    _hash_refresh_token,
)
from app.db.models import Base, RevocationToken, Session, Utilisateur

# ---------------------------------------------------------------------------
# Module-level RSA key pair (generated once)
# ---------------------------------------------------------------------------
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

_rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PRIVATE_KEY = _rsa_key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
TEST_PUBLIC_KEY = (
    _rsa_key.public_key()
    .public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    .decode()
)


class _FakeSettings:
    DATABASE_URL = "sqlite+aiosqlite://"
    OPENSEARCH_URL = ""
    S3_ENDPOINT_URL = ""
    S3_BUCKET = ""
    JWT_PRIVATE_KEY_FILE = ""
    JWT_PUBLIC_KEY_FILE = ""
    LLM_API_URL = None
    LLM_API_KEY = None
    EMBEDDING_MODEL = ""
    ENVIRONMENT = "development"
    SEUIL_SIMILARITE = 0.75
    SEUIL_RESISTANCE = 0.30
    SEUIL_ALERTE_EPIDEMIO = 10

    @property
    def jwt_private_key(self):
        return TEST_PRIVATE_KEY

    @property
    def jwt_public_key(self):
        return TEST_PUBLIC_KEY


# ---------------------------------------------------------------------------
# Async DB fixture helpers
# ---------------------------------------------------------------------------

# We need to strip PostgreSQL-specific server_defaults once at import time
# so that SQLite can create the tables. We'll provide Python-side defaults.
_metadata_patched = False


def _patch_metadata_for_sqlite():
    """Remove PostgreSQL-specific server_defaults from the metadata (once)."""
    global _metadata_patched
    if _metadata_patched:
        return
    _metadata_patched = True
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if column.server_default is not None:
                default_text = str(column.server_default.arg)
                if "gen_random_uuid()" in default_text or "now()" in default_text:
                    column.server_default = None


_patch_metadata_for_sqlite()


async def _create_engine_and_tables():
    """Create an in-memory SQLite async engine and all tables."""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)

    # Auto-generate UUIDs and timestamps for models that rely on
    # PostgreSQL server_defaults (gen_random_uuid(), now()).
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


def _auto_uuid_and_timestamps(mapper, connection, target):
    """Provide Python-side defaults for UUID PKs and timestamps."""
    now = datetime.now(timezone.utc)
    # Auto-generate UUID primary key if missing
    if hasattr(target, "id") and target.id is None:
        target.id = uuid.uuid4()
    # Auto-generate timestamps if missing
    if hasattr(target, "cree_le") and target.cree_le is None:
        target.cree_le = now
    if hasattr(target, "modifie_le") and target.modifie_le is None:
        target.modifie_le = now
    if hasattr(target, "horodatage") and target.horodatage is None:
        target.horodatage = now
    if hasattr(target, "declenchee_le") and target.declenchee_le is None:
        target.declenchee_le = now


# Register the listener for all mapped classes
for _cls in Base.__subclasses__():
    event.listen(_cls, "before_insert", _auto_uuid_and_timestamps)


async def _make_user(
    session: AsyncSession,
    email: str = "test@tropcare.tg",
    password: str = "ValidPass1!xyz",
    role: str = "medecin",
    actif: bool = True,
    verrouille: bool = False,
) -> Utilisateur:
    """Create and persist a test user with Python-side defaults."""
    now = datetime.now(timezone.utc)
    user = Utilisateur(
        id=uuid.uuid4(),
        nom="Test",
        prenom="User",
        email=email,
        mot_de_passe_hash=_hash_password(password),
        role=role,
        actif=actif,
        verrouille=verrouille,
        tentatives_echouees=0,
        changement_mdp_requis=False,
        cree_le=now,
        modifie_le=now,
    )
    session.add(user)
    await session.flush()
    return user


def _run_async(coro):
    """Run an async coroutine in a new event loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

email_st = st.emails()
safe_password_st = st.text(
    alphabet=st.sampled_from(
        list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" + SPECIAL_CHARS)
    ),
    min_size=1,
    max_size=50,
)


# ---------------------------------------------------------------------------
# 3.5.1 — Property 22: Generic error message on invalid credentials
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    wrong_email=email_st,
    wrong_password=safe_password_st,
)
def test_property_22_generic_error_on_invalid_credentials(wrong_email, wrong_password):
    """Feature: tropcare, Property 22: Message d'erreur générique sur identifiants invalides

    **Validates: Requirements 8.2**

    Regardless of whether the email or password is wrong, the error message
    must always be the same generic "Identifiants invalides".
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()
            real_email = "real@tropcare.tg"
            real_password = "RealPass1!xyz"

            async with factory() as session:
                await _make_user(session, email=real_email, password=real_password)
                await session.commit()

            errors = []

            # Wrong email
            async with factory() as session:
                try:
                    await auth.login(wrong_email, real_password, session)
                except AuthError as e:
                    errors.append(e.message)

            # Wrong password (only if wrong_password != real_password)
            if wrong_password != real_password:
                async with factory() as session:
                    try:
                        await auth.login(real_email, wrong_password, session)
                    except AuthError as e:
                        errors.append(e.message)

            # Both wrong
            async with factory() as session:
                try:
                    await auth.login(wrong_email, wrong_password, session)
                except AuthError as e:
                    errors.append(e.message)

            for msg in errors:
                assert msg == "Identifiants invalides", (
                    f"Error message should be generic, got: {msg}"
                )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 3.5.2 — Property 23: Systematic refresh token rotation
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(data=st.data())
def test_property_23_refresh_token_rotation(data):
    """Feature: tropcare, Property 23: Rotation systématique des refresh tokens

    **Validates: Requirements 8.9**

    After calling refresh_tokens(), the new access and refresh tokens must
    differ from the old ones, and the old session must be revoked.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                await _make_user(session)
                await session.commit()

            async with factory() as session:
                old_access, old_refresh, _ = await auth.login(
                    "test@tropcare.tg", "ValidPass1!xyz", session
                )
                await session.commit()

            async with factory() as session:
                new_access, new_refresh = await auth.refresh_tokens(old_refresh, session)
                await session.commit()

            assert new_access != old_access, "New access token must differ"
            assert new_refresh != old_refresh, "New refresh token must differ"

            old_hash = _hash_refresh_token(old_refresh)
            async with factory() as session:
                result = await session.execute(
                    select(Session).where(Session.refresh_token_hash == old_hash)
                )
                old_session = result.scalar_one_or_none()
                assert old_session is not None
                assert old_session.revoquee is True, "Old session must be revoked"

        await engine.dispose()

    _run_async(_run())



# ---------------------------------------------------------------------------
# 3.5.3 — Property 24: All sessions invalidated on invalid refresh token
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(data=st.data())
def test_property_24_invalidate_all_sessions_on_invalid_refresh(data):
    """Feature: tropcare, Property 24: Invalidation de toutes les sessions sur refresh token invalide

    **Validates: Requirements 8.10**

    When an already-used (revoked) refresh token is submitted, ALL sessions
    for that user must be revoked.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                user = await _make_user(session)
                user_id = user.id
                await session.commit()

            # Create two sessions
            async with factory() as session:
                _, refresh1, _ = await auth.login(
                    "test@tropcare.tg", "ValidPass1!xyz", session
                )
                await session.commit()

            async with factory() as session:
                _, refresh2, _ = await auth.login(
                    "test@tropcare.tg", "ValidPass1!xyz", session
                )
                await session.commit()

            # Use refresh1 to rotate (revokes refresh1's session)
            async with factory() as session:
                await auth.refresh_tokens(refresh1, session)
                await session.commit()

            # Reuse the already-used refresh1 — should fail and revoke ALL
            async with factory() as session:
                try:
                    await auth.refresh_tokens(refresh1, session)
                    await session.commit()
                except AuthError:
                    await session.commit()

            # All sessions for the user should be revoked
            async with factory() as session:
                result = await session.execute(
                    select(Session).where(
                        Session.utilisateur_id == user_id,
                        Session.revoquee == False,  # noqa: E712
                    )
                )
                active = result.scalars().all()
                assert len(active) == 0, (
                    f"Expected 0 active sessions, found {len(active)}"
                )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 3.5.4 — Property 25: Hashed storage of refresh tokens
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(data=st.data())
def test_property_25_refresh_token_stored_hashed(data):
    """Feature: tropcare, Property 25: Stockage haché des refresh tokens

    **Validates: Requirements 8.11**

    The stored refresh_token_hash must be the SHA-256 hex digest of the raw
    refresh token. The raw token must NOT appear anywhere in the DB.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                await _make_user(session)
                await session.commit()

            async with factory() as session:
                _, raw_refresh, _ = await auth.login(
                    "test@tropcare.tg", "ValidPass1!xyz", session
                )
                await session.commit()

            expected_hash = hashlib.sha256(raw_refresh.encode()).hexdigest()

            async with factory() as session:
                result = await session.execute(select(Session))
                sessions = result.scalars().all()

                found_hash = False
                for s in sessions:
                    if s.refresh_token_hash == expected_hash:
                        found_hash = True
                    assert s.refresh_token_hash != raw_refresh, (
                        "Raw refresh token must not be stored in DB"
                    )

                assert found_hash, (
                    "SHA-256 hash of refresh token must be stored in session"
                )

        await engine.dispose()

    _run_async(_run())



# ---------------------------------------------------------------------------
# 3.5.5 — Property 26: Session limit with eviction
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(n_logins=st.integers(min_value=1, max_value=6))
def test_property_26_session_limit_with_eviction(n_logins):
    """Feature: tropcare, Property 26: Limite de sessions simultanées avec éviction

    **Validates: Requirements 8.16, 8.17**

    Active (non-revoked) session count must never exceed 3. When a 4th
    session is created, the oldest is evicted.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                user = await _make_user(session)
                user_id = user.id
                await session.commit()

            for i in range(n_logins):
                async with factory() as session:
                    await auth.login("test@tropcare.tg", "ValidPass1!xyz", session)
                    await session.commit()

                async with factory() as session:
                    result = await session.execute(
                        select(Session).where(
                            Session.utilisateur_id == user_id,
                            Session.revoquee == False,  # noqa: E712
                        )
                    )
                    active = result.scalars().all()
                    assert len(active) <= 3, (
                        f"After login {i+1}, active sessions = {len(active)}, expected <= 3"
                    )

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 3.5.6 — Property 27: Sessions invalidated on password reset
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(data=st.data())
def test_property_27_sessions_invalidated_on_password_reset(data):
    """Feature: tropcare, Property 27: Invalidation des sessions sur réinitialisation de mot de passe

    **Validates: Requirements 8.19**

    After admin_reset_password(), ALL sessions for the user must be revoked.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                user = await _make_user(session)
                user_id = user.id
                await session.commit()

            for _ in range(2):
                async with factory() as session:
                    await auth.login("test@tropcare.tg", "ValidPass1!xyz", session)
                    await session.commit()

            new_password = "NewSecure1!abc"
            async with factory() as session:
                await auth.admin_reset_password(user_id, new_password, session)
                await session.commit()

            async with factory() as session:
                result = await session.execute(
                    select(Session).where(
                        Session.utilisateur_id == user_id,
                        Session.revoquee == False,  # noqa: E712
                    )
                )
                active = result.scalars().all()
                assert len(active) == 0, (
                    f"Expected 0 active sessions after password reset, found {len(active)}"
                )

        await engine.dispose()

    _run_async(_run())



# ---------------------------------------------------------------------------
# 3.5.7 — Property 28: Revocation list verification
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    jti_revoked=st.uuids().map(str),
    jti_not_revoked=st.uuids().map(str),
)
def test_property_28_revocation_list_verification(jti_revoked, jti_not_revoked):
    """Feature: tropcare, Property 28: Vérification de la liste de révocation

    **Validates: Requirements 8.20**

    is_token_revoked() returns True for revoked JTIs and False for non-revoked.
    """
    if jti_revoked == jti_not_revoked:
        return

    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                revocation = RevocationToken(
                    id=uuid.uuid4(),
                    jeton_acces_jti=jti_revoked,
                    expire_le=datetime.now(timezone.utc) + timedelta(hours=1),
                )
                session.add(revocation)
                await session.commit()

            async with factory() as session:
                assert await auth.is_token_revoked(jti_revoked, session) is True

            async with factory() as session:
                assert await auth.is_token_revoked(jti_not_revoked, session) is False

        await engine.dispose()

    _run_async(_run())


# ---------------------------------------------------------------------------
# 3.5.8 — Property 29: Protection of last admin account
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(data=st.data())
def test_property_29_last_admin_protection(data):
    """Feature: tropcare, Property 29: Protection du dernier compte administrateur

    **Validates: Requirements 8.15**

    Deactivating the sole admin must raise AuthError with code GEN_004.
    Deactivating one of two admins must succeed.
    """
    async def _run():
        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):
            auth = AuthService()

            async with factory() as session:
                admin1 = await _make_user(
                    session, email="admin1@tropcare.tg", role="administrateur"
                )
                admin1_id = admin1.id
                await session.commit()

            # Attempt to deactivate the sole admin — must fail
            async with factory() as session:
                try:
                    await auth.deactivate_user(admin1_id, session)
                    await session.commit()
                    assert False, "Should have raised AuthError for last admin"
                except AuthError as e:
                    assert e.code == "GEN_004", f"Expected GEN_004, got {e.code}"

            # Create a second admin
            async with factory() as session:
                admin2 = await _make_user(
                    session, email="admin2@tropcare.tg", role="administrateur"
                )
                _ = admin2.id  # ensure admin2 is persisted
                await session.commit()

            # Deactivating one of two admins should succeed
            async with factory() as session:
                await auth.deactivate_user(admin1_id, session)
                await session.commit()

            async with factory() as session:
                result = await session.execute(
                    select(Utilisateur).where(Utilisateur.id == admin1_id)
                )
                admin1_updated = result.scalar_one()
                assert admin1_updated.actif is False

        await engine.dispose()

    _run_async(_run())



# ---------------------------------------------------------------------------
# 3.5.9 — Property 33: Password policy validation
# ---------------------------------------------------------------------------

_valid_password_st = st.tuples(
    st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=1, max_size=5),
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=5),
    st.text(alphabet="0123456789", min_size=1, max_size=3),
    st.text(alphabet=SPECIAL_CHARS, min_size=1, max_size=3),
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" + SPECIAL_CHARS,
        min_size=0,
        max_size=10,
    ),
).map(lambda parts: "".join(parts)).filter(lambda p: len(p) >= 12)


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(password=st.text(min_size=0, max_size=50))
def test_property_33_password_policy_rejection(password):
    """Feature: tropcare, Property 33: Validation de la politique de mot de passe

    **Validates: Requirements 11.5**

    Passwords must have >=12 chars, uppercase, lowercase, digit, special char.
    """
    result = validate_password_policy(password)

    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_special = any(c in SPECIAL_CHARS for c in password)
    long_enough = len(password) >= 12

    if long_enough and has_upper and has_lower and has_digit and has_special:
        assert result is True, f"Password '{password}' should be accepted"
    else:
        assert result is False, f"Password '{password}' should be rejected"


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(password=_valid_password_st)
def test_property_33_valid_passwords_accepted(password):
    """Feature: tropcare, Property 33: Validation de la politique de mot de passe (valid)

    **Validates: Requirements 11.5**

    Passwords meeting all criteria must be accepted.
    """
    assert validate_password_policy(password) is True, (
        f"Valid password '{password}' should be accepted"
    )



# ---------------------------------------------------------------------------
# 3.5.10 — Property 34: Account lockout after failed attempts
# ---------------------------------------------------------------------------

@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(n_attempts=st.integers(min_value=1, max_value=10))
def test_property_34_account_lockout_after_failed_attempts(n_attempts):
    """Feature: tropcare, Property 34: Verrouillage de compte après tentatives échouées

    **Validates: Requirements 11.6**

    After exactly 5 failed login attempts, the account is locked.
    Subsequent correct-password attempts also fail when locked.
    Tests through the HTTP endpoint since the route handler manages counting.
    We cap at 9 requests per Hypothesis run to stay under the 10/min rate limit,
    and reset the limiter between runs.
    """
    # Cap at 9 to leave room for the post-lockout check request
    effective_attempts = min(n_attempts, 9)

    async def _run():
        from app.main import app
        from app.db.session import get_db_session
        from app.ratelimit.middleware import limiter
        from httpx import ASGITransport, AsyncClient

        # Reset rate limiter to avoid 429 interference
        try:
            limiter.reset()
        except Exception:
            pass

        engine = await _create_engine_and_tables()
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        real_password = "ValidPass1!xyz"
        email = f"locktest-{uuid.uuid4().hex[:8]}@tropcare.tg"

        async with factory() as session:
            user = await _make_user(session, email=email, password=real_password)
            user_id = user.id
            await session.commit()

        async def override_db():
            async with factory() as session:
                yield session

        app.dependency_overrides[get_db_session] = override_db

        with patch("app.config.get_settings", return_value=_FakeSettings()), \
             patch("app.auth.service.get_settings", return_value=_FakeSettings()):

            transport = ASGITransport(app=app)
            try:
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    for i in range(effective_attempts):
                        resp = await client.post(
                            "/api/v1/auth/login",
                            json={"email": email, "motDePasse": "WrongPass!"},
                        )
                        assert resp.status_code == 401, (
                            f"Attempt {i+1}: expected 401, got {resp.status_code}"
                        )

                # Check lockout state
                async with factory() as session:
                    result = await session.execute(
                        select(Utilisateur).where(Utilisateur.id == user_id)
                    )
                    u = result.scalar_one()

                    if effective_attempts >= 5:
                        assert u.verrouille is True, (
                            f"After {effective_attempts} failed attempts, account should be locked"
                        )
                        # Correct password should also fail when locked
                        async with AsyncClient(transport=transport, base_url="http://test") as client:
                            resp = await client.post(
                                "/api/v1/auth/login",
                                json={"email": email, "motDePasse": real_password},
                            )
                            assert resp.status_code == 401, (
                                "Locked account should reject even correct password"
                            )
                    else:
                        assert u.verrouille is False, (
                            f"After {effective_attempts} failed attempts (<5), account should NOT be locked"
                        )
            finally:
                app.dependency_overrides.pop(get_db_session, None)
                try:
                    limiter.reset()
                except Exception:
                    pass

        await engine.dispose()

    _run_async(_run())



# ---------------------------------------------------------------------------
# 3.5.11 — Property 19: Rejection of unauthenticated requests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_property_19_reject_unauthenticated_requests():
    """Feature: tropcare, Property 19: Rejet des requêtes non authentifiées

    **Validates: Requirements 7.4**

    Protected endpoints must return 401 with AUTH_001 when no Authorization
    header is provided, and 401 for invalid/expired tokens.
    """
    from app.main import app
    from httpx import ASGITransport, AsyncClient
    import jwt as pyjwt

    with patch("app.config.get_settings", return_value=_FakeSettings()), \
         patch("app.auth.service.get_settings", return_value=_FakeSettings()):

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # No Authorization header
            resp = await client.get("/api/v1/patients")
            assert resp.status_code == 401
            body = resp.json()
            assert body["error"]["code"] == "AUTH_001"

            # Invalid token
            resp = await client.get(
                "/api/v1/patients",
                headers={"Authorization": "Bearer invalid.token.here"},
            )
            assert resp.status_code == 401
            body = resp.json()
            assert body["error"]["code"] == "AUTH_001"

            # Expired token
            now = datetime.now(timezone.utc)
            expired_payload = {
                "sub": str(uuid.uuid4()),
                "role": "medecin",
                "jti": str(uuid.uuid4()),
                "iat": now - timedelta(hours=2),
                "exp": now - timedelta(hours=1),
                "session_id": str(uuid.uuid4()),
            }
            expired_token = pyjwt.encode(
                expired_payload, TEST_PRIVATE_KEY, algorithm="RS256"
            )
            resp = await client.get(
                "/api/v1/patients",
                headers={"Authorization": f"Bearer {expired_token}"},
            )
            assert resp.status_code == 401


# ---------------------------------------------------------------------------
# 3.5.12 — Property 40: Rate limiting with HTTP 429 response
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_property_40_rate_limit_429_response():
    """Feature: tropcare, Property 40: Limitation de débit avec réponse HTTP 429

    **Validates: Requirements 8.21, 8.22, 8.23, 8.24**

    More than 10 login requests per minute from the same IP must trigger 429.
    The response must include Retry-After header and RATE_LIMIT_EXCEEDED code.
    """
    from app.main import app
    from app.db.session import get_db_session
    from app.ratelimit.middleware import limiter
    from httpx import ASGITransport, AsyncClient

    # Reset limiter
    try:
        limiter.reset()
    except Exception:
        pass

    # Build a mock DB session that properly handles the login route's
    # post-failure user lookup (result.scalar_one_or_none() returns None)
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None

    mock_session = AsyncMock()
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()

    async def override_db():
        yield mock_session

    app.dependency_overrides[get_db_session] = override_db

    with patch("app.config.get_settings", return_value=_FakeSettings()), \
         patch("app.auth.service.get_settings", return_value=_FakeSettings()), \
         patch(
             "app.api.auth_routes.AuthService.login",
             new_callable=AsyncMock,
             side_effect=AuthError("AUTH_001", "Identifiants invalides"),
         ):

        transport = ASGITransport(app=app)
        try:
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                for i in range(10):
                    resp = await client.post(
                        "/api/v1/auth/login",
                        json={"email": "x@x.com", "motDePasse": "wrong"},
                    )
                    assert resp.status_code != 429, (
                        f"Request {i+1} rate-limited too early"
                    )

                # 11th request should be rate-limited
                resp = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "x@x.com", "motDePasse": "wrong"},
                )
                assert resp.status_code == 429
                body = resp.json()
                assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"
                assert "Retry-After" in resp.headers
                assert body["error"]["retry_after"] > 0
        finally:
            app.dependency_overrides.pop(get_db_session, None)
            try:
                limiter.reset()
            except Exception:
                pass
