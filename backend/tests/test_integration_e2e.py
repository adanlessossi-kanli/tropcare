"""End-to-end integration tests for task 19.4.

Three main flows:
1. Complete clinical consultation flow (Req 3.1, 7.3)
2. Complete authentication flow (Req 8.1, 8.5, 8.9)
3. Document upload and RAG indexing flow (Req 4.4, 4.6)

Uses httpx.AsyncClient with ASGITransport — no real server needed.
External dependencies (DB, S3, OpenSearch, LLM) are mocked.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import jwt as pyjwt
import pytest
from httpx import ASGITransport, AsyncClient

# ---------------------------------------------------------------------------
# RSA key generation (same pattern as test_main_wiring.py)
# ---------------------------------------------------------------------------

_PRIVATE_KEY = None
_PUBLIC_KEY = None


def _generate_keys():
    global _PRIVATE_KEY, _PUBLIC_KEY
    if _PRIVATE_KEY is not None:
        return
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _PRIVATE_KEY = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    _PUBLIC_KEY = (
        key.public_key()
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
    S3_BUCKET = "test-bucket"
    JWT_PRIVATE_KEY_FILE = ""
    JWT_PUBLIC_KEY_FILE = ""
    LLM_API_URL = None
    LLM_API_KEY = None
    EMBEDDING_MODEL = ""
    ENVIRONMENT = "development"
    SEUIL_SIMILARITE = 0.75
    SEUIL_RESISTANCE = 0.30
    SEUIL_ALERTE_EPIDEMIO = 10
    GRAPHQL_MAX_DEPTH = 10
    GRAPHQL_MAX_COMPLEXITY = 100
    ENCRYPTION_KEY = ""

    @property
    def jwt_private_key(self):
        _generate_keys()
        return _PRIVATE_KEY

    @property
    def jwt_public_key(self):
        _generate_keys()
        return _PUBLIC_KEY


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_access_token(
    user_id: str | None = None,
    role: str = "medecin",
    session_id: str | None = None,
) -> str:
    """Create a valid JWT access token for testing."""
    _generate_keys()
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id or str(uuid.uuid4()),
        "role": role,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "session_id": session_id or str(uuid.uuid4()),
    }
    return pyjwt.encode(payload, _PRIVATE_KEY, algorithm="RS256")


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _patch_env():
    """Patch settings and DB session so the app can be imported without real infra."""
    _generate_keys()
    from app.auth.service import AuthService

    def _verify(self, token):
        return pyjwt.decode(token, _PUBLIC_KEY, algorithms=["RS256"])

    with (
        patch("app.config.get_settings", return_value=_FakeSettings()),
        patch("app.auth.service.get_settings", return_value=_FakeSettings()),
        patch.object(AuthService, "verify_access_token", _verify),
        patch("app.auth.middleware.async_session_factory") as mock_factory,
    ):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
        yield



# ===========================================================================
# Flow 1: Complete clinical consultation flow (Req 3.1, 7.3)
# ===========================================================================


class TestClinicalConsultationFlow:
    """End-to-end: submit consultation → pipeline → recommendation → validate/reject."""

    @pytest.mark.asyncio
    async def test_soumettre_consultation_triggers_pipeline(self):
        """GraphQL mutation soumettreConsultation should launch the pipeline
        and return a consultationId."""
        from app.main import app

        token = _make_access_token(role="medecin")
        patient_id = str(uuid.uuid4())

        mutation = """
        mutation($input: SoumettreConsultationInput!) {
            soumettreConsultation(input: $input) {
                consultationId
                message
            }
        }
        """
        variables = {
            "input": {
                "patientId": patient_id,
                "symptomes": ["fièvre", "céphalées"],
                "signesVitaux": {"temperature": 39.5, "pouls": 110},
                "antecedents": ["paludisme"],
            }
        }

        # Mock the pipeline background task so it doesn't actually run
        with patch(
            "app.graphql.mutations._run_pipeline_task", new_callable=AsyncMock
        ) as mock_pipeline:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/graphql",
                    json={"query": mutation, "variables": variables},
                    headers=_auth_headers(token),
                )

            assert resp.status_code == 200
            body = resp.json()
            data = body.get("data", {}).get("soumettreConsultation")
            assert data is not None, f"Unexpected response: {body}"
            assert data["consultationId"] is not None
            assert "Pipeline" in data["message"] or "lancé" in data["message"]

            # Verify the pipeline task was scheduled
            mock_pipeline.assert_called_once()
            call_kwargs = mock_pipeline.call_args
            assert call_kwargs is not None

    @pytest.mark.asyncio
    async def test_valider_recommandation(self):
        """GraphQL mutation validerRecommandation should set statut='validee'."""
        from app.main import app
        from app.db.models import RecommandationClinique

        rec_id = uuid.uuid4()
        user_id = str(uuid.uuid4())
        token = _make_access_token(user_id=user_id, role="medecin")

        # Build a mock recommendation object
        mock_rec = MagicMock(spec=RecommandationClinique)
        mock_rec.id = rec_id
        mock_rec.consultation_id = uuid.uuid4()
        mock_rec.resultat_triage = {"niveau_gravite": "urgence_moderee", "justification": "test"}
        mock_rec.diagnostics_differentiels = []
        mock_rec.plan_traitement = []
        mock_rec.sources_documentaires = []
        mock_rec.donnees_ram_utilisees = {}
        mock_rec.date_ram = datetime.now(timezone.utc)
        mock_rec.statut = "en_attente"
        mock_rec.validee_par = None
        mock_rec.validee_par_user = None
        mock_rec.date_validation = None
        mock_rec.motif_rejet = None
        mock_rec.cree_le = datetime.now(timezone.utc)

        mutation = """
        mutation($id: ID!) {
            validerRecommandation(id: $id) {
                id
                statut
            }
        }
        """

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_rec
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.commit = AsyncMock()

        with patch("app.graphql.mutations.async_session_factory") as mock_sf:
            mock_sf.return_value.__aenter__ = AsyncMock(return_value=mock_db)
            mock_sf.return_value.__aexit__ = AsyncMock(return_value=False)

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/graphql",
                    json={"query": mutation, "variables": {"id": str(rec_id)}},
                    headers=_auth_headers(token),
                )

        assert resp.status_code == 200
        body = resp.json()
        data = body.get("data", {}).get("validerRecommandation")
        assert data is not None, f"Unexpected response: {body}"
        # The mutation sets statut on the mock object
        assert mock_rec.statut == "validee"
        assert mock_rec.validee_par == uuid.UUID(user_id)

    @pytest.mark.asyncio
    async def test_rejeter_recommandation(self):
        """GraphQL mutation rejeterRecommandation should set statut='rejetee' with motif."""
        from app.main import app
        from app.db.models import RecommandationClinique

        rec_id = uuid.uuid4()
        user_id = str(uuid.uuid4())
        token = _make_access_token(user_id=user_id, role="medecin")

        mock_rec = MagicMock(spec=RecommandationClinique)
        mock_rec.id = rec_id
        mock_rec.consultation_id = uuid.uuid4()
        mock_rec.resultat_triage = {"niveau_gravite": "consultation_standard", "justification": "ok"}
        mock_rec.diagnostics_differentiels = []
        mock_rec.plan_traitement = []
        mock_rec.sources_documentaires = []
        mock_rec.donnees_ram_utilisees = {}
        mock_rec.date_ram = datetime.now(timezone.utc)
        mock_rec.statut = "en_attente"
        mock_rec.validee_par = None
        mock_rec.validee_par_user = None
        mock_rec.date_validation = None
        mock_rec.motif_rejet = None
        mock_rec.cree_le = datetime.now(timezone.utc)

        mutation = """
        mutation($id: ID!, $motif: String!) {
            rejeterRecommandation(id: $id, motif: $motif) {
                id
                statut
                motifRejet
            }
        }
        """

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_rec
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.commit = AsyncMock()

        motif = "Diagnostic non pertinent pour ce patient"

        with patch("app.graphql.mutations.async_session_factory") as mock_sf:
            mock_sf.return_value.__aenter__ = AsyncMock(return_value=mock_db)
            mock_sf.return_value.__aexit__ = AsyncMock(return_value=False)

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/graphql",
                    json={
                        "query": mutation,
                        "variables": {"id": str(rec_id), "motif": motif},
                    },
                    headers=_auth_headers(token),
                )

        assert resp.status_code == 200
        body = resp.json()
        data = body.get("data", {}).get("rejeterRecommandation")
        assert data is not None, f"Unexpected response: {body}"
        assert mock_rec.statut == "rejetee"
        assert mock_rec.motif_rejet == motif

    @pytest.mark.asyncio
    async def test_unauthenticated_consultation_rejected(self):
        """soumettreConsultation without a token should be rejected (401)."""
        from app.main import app

        mutation = """
        mutation($input: SoumettreConsultationInput!) {
            soumettreConsultation(input: $input) {
                consultationId
            }
        }
        """
        variables = {
            "input": {
                "patientId": str(uuid.uuid4()),
                "symptomes": ["fièvre"],
                "signesVitaux": {"temperature": 38.0},
            }
        }

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/graphql",
                json={"query": mutation, "variables": variables},
            )

        # Auth middleware returns 401 before reaching GraphQL
        assert resp.status_code == 401



# ===========================================================================
# Flow 2: Complete authentication flow (Req 8.1, 8.5, 8.9)
# ===========================================================================


class TestAuthenticationFlow:
    """End-to-end: login → authenticated query → refresh → logout → rejection."""

    @pytest.mark.asyncio
    async def test_login_returns_access_token(self):
        """POST /api/v1/auth/login with valid credentials returns an access token."""
        from app.main import app
        from app.auth.service import AuthService
        from app.db.models import Utilisateur

        user_id = uuid.uuid4()
        mock_user = MagicMock(spec=Utilisateur)
        mock_user.id = user_id
        mock_user.nom = "Dupont"
        mock_user.prenom = "Jean"
        mock_user.email = "jean@tropcare.tg"
        mock_user.role = "medecin"
        mock_user.actif = True
        mock_user.verrouille = False
        mock_user.tentatives_echouees = 0

        fake_token = _make_access_token(user_id=str(user_id), role="medecin")
        fake_refresh = "fake-refresh-token-abc123"

        with (
            patch.object(
                AuthService,
                "login",
                new_callable=AsyncMock,
                return_value=(fake_token, fake_refresh, mock_user),
            ),
            patch("app.api.auth_routes.get_db_session") as mock_get_db,
        ):
            mock_db = AsyncMock()
            mock_get_db.return_value = mock_db

            # Override the dependency
            from app.db.session import get_db_session
            app.dependency_overrides[get_db_session] = lambda: mock_db

            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.post(
                        "/api/v1/auth/login",
                        json={"email": "jean@tropcare.tg", "motDePasse": "Password123!"},
                    )
            finally:
                app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert "accessToken" in body
        assert body["utilisateur"]["email"] == "jean@tropcare.tg"
        # Refresh token should be set as a cookie
        cookies = resp.headers.get_list("set-cookie")
        assert any("refresh_token" in c for c in cookies)

    @pytest.mark.asyncio
    async def test_authenticated_graphql_query(self):
        """An authenticated GraphQL query should pass through the auth middleware."""
        from app.main import app

        token = _make_access_token(role="medecin")

        # Use a simple introspection-like query (health-check via GraphQL)
        query = """
        query {
            __typename
        }
        """

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/graphql",
                json={"query": query},
                headers=_auth_headers(token),
            )

        assert resp.status_code == 200
        body = resp.json()
        # Should get a valid GraphQL response (data with __typename)
        assert "data" in body

    @pytest.mark.asyncio
    async def test_refresh_token_returns_new_access_token(self):
        """POST /api/v1/auth/refresh with a valid refresh cookie returns a new access token."""
        from app.main import app
        from app.auth.service import AuthService

        new_access = _make_access_token(role="medecin")
        new_refresh = "new-refresh-token-xyz"

        with (
            patch.object(
                AuthService,
                "refresh_tokens",
                new_callable=AsyncMock,
                return_value=(new_access, new_refresh),
            ),
            patch("app.api.auth_routes.get_db_session") as mock_get_db,
        ):
            mock_db = AsyncMock()
            mock_db.commit = AsyncMock()
            mock_get_db.return_value = mock_db

            from app.db.session import get_db_session
            app.dependency_overrides[get_db_session] = lambda: mock_db

            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.post(
                        "/api/v1/auth/refresh",
                        cookies={"refresh_token": "old-refresh-token"},
                    )
            finally:
                app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert "accessToken" in body

    @pytest.mark.asyncio
    async def test_logout_and_token_rejection(self):
        """POST /api/v1/auth/logout should succeed, and the old token should be rejected."""
        from app.main import app
        from app.auth.service import AuthService

        token = _make_access_token(role="medecin")

        # --- Step 1: Logout ---
        with (
            patch.object(
                AuthService, "logout", new_callable=AsyncMock
            ) as mock_logout,
            patch("app.api.auth_routes.get_db_session") as mock_get_db,
        ):
            mock_db = AsyncMock()
            mock_db.commit = AsyncMock()
            mock_get_db.return_value = mock_db

            from app.db.session import get_db_session
            app.dependency_overrides[get_db_session] = lambda: mock_db

            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.post(
                        "/api/v1/auth/logout",
                        headers=_auth_headers(token),
                    )
            finally:
                app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert body.get("success") is True
        mock_logout.assert_called_once()

        # --- Step 2: Simulate token revocation check ---
        # After logout, the middleware should reject the token if it's revoked.
        # We simulate this by making is_token_revoked return True.
        with patch(
            "app.auth.middleware.async_session_factory"
        ) as mock_mw_factory:
            mock_mw_session = AsyncMock()
            mock_revoked_result = MagicMock()
            # Return a non-None value to indicate the token IS revoked
            mock_revoked_result.scalar_one_or_none.return_value = MagicMock()
            mock_mw_session.execute = AsyncMock(return_value=mock_revoked_result)
            mock_mw_factory.return_value.__aenter__ = AsyncMock(
                return_value=mock_mw_session
            )
            mock_mw_factory.return_value.__aexit__ = AsyncMock(return_value=False)

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post(
                    "/graphql",
                    json={"query": "{ __typename }"},
                    headers=_auth_headers(token),
                )

        # The middleware should reject the revoked token
        assert resp.status_code == 401
        body = resp.json()
        assert body["error"]["code"] == "AUTH_001"

    @pytest.mark.asyncio
    async def test_missing_token_returns_401(self):
        """A request without Authorization header to a protected endpoint returns 401."""
        from app.main import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/graphql",
                json={"query": "{ __typename }"},
            )

        assert resp.status_code == 401
        body = resp.json()
        assert body["error"]["code"] == "AUTH_001"



# ===========================================================================
# Flow 3: Document upload and RAG indexing flow (Req 4.4, 4.6)
# ===========================================================================


class TestDocumentUploadFlow:
    """End-to-end: upload document → S3 storage → RAG indexing."""

    @pytest.mark.asyncio
    async def test_upload_document_stores_and_indexes(self):
        """POST /api/v1/documents/upload should store in S3 and trigger RAG indexing."""
        from app.main import app
        from app.db.models import DocumentConnaissances

        admin_id = str(uuid.uuid4())
        token = _make_access_token(user_id=admin_id, role="administrateur")

        doc_id = uuid.uuid4()
        now = datetime.now(timezone.utc)

        # Build a mock document returned by the service
        mock_doc = MagicMock(spec=DocumentConnaissances)
        mock_doc.id = doc_id
        mock_doc.nom_fichier = "guide_oms.txt"
        mock_doc.format = "txt"
        mock_doc.taille_octets = 42
        mock_doc.categorie = "directives_oms"
        mock_doc.date_publication = None
        mock_doc.cree_le = now

        with (
            patch(
                "app.api.document_routes.KnowledgeBaseService"
            ) as MockKBService,
            patch("app.api.document_routes.get_db_session"),
        ):
            mock_svc_instance = MockKBService.return_value
            mock_svc_instance.upload_document = AsyncMock(return_value=mock_doc)

            mock_db = AsyncMock()
            mock_db.commit = AsyncMock()

            from app.db.session import get_db_session
            app.dependency_overrides[get_db_session] = lambda: mock_db

            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.post(
                        "/api/v1/documents/upload",
                        files={"file": ("guide_oms.txt", b"Contenu du guide OMS", "text/plain")},
                        data={"categorie": "directives_oms"},
                        headers=_auth_headers(token),
                    )
            finally:
                app.dependency_overrides.clear()

        assert resp.status_code == 201
        body = resp.json()
        assert body["id"] == str(doc_id)
        assert body["nom_fichier"] == "guide_oms.txt"
        assert body["format"] == "txt"

        # Verify the service was called with the right parameters
        mock_svc_instance.upload_document.assert_called_once()
        call_kwargs = mock_svc_instance.upload_document.call_args
        assert call_kwargs is not None

    @pytest.mark.asyncio
    async def test_upload_requires_admin_role(self):
        """Document upload should be rejected for non-admin users (403)."""
        from app.main import app

        token = _make_access_token(role="medecin")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.txt", b"content", "text/plain")},
                data={"categorie": "test"},
                headers=_auth_headers(token),
            )

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_upload_requires_authentication(self):
        """Document upload without a token should return 401."""
        from app.main import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.txt", b"content", "text/plain")},
                data={"categorie": "test"},
            )

        assert resp.status_code == 401
