"""Tests for encryption module, TLS configuration, and patient anonymization.

Covers:
- FieldEncryptor encrypt/decrypt round-trip (Exigence 11.1)
- S3 ServerSideEncryption parameter (Exigence 11.1)
- Security headers middleware (Exigence 11.2)
- TLS configuration verification (Exigence 11.2, 11.3)
- Patient anonymization service (Exigence 11.8)
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from cryptography.fernet import Fernet

from app.db.encryption import (
    SENSITIVE_PATIENT_FIELDS,
    FieldEncryptor,
)
from app.security.tls import SecurityHeadersMiddleware, verify_tls_config


# =========================================================================
# FieldEncryptor tests (Exigence 11.1)
# =========================================================================


class TestFieldEncryptor:
    """Unit tests for application-level AES-256 field encryption."""

    def _make_key(self) -> str:
        return Fernet.generate_key().decode()

    def test_encrypt_decrypt_roundtrip(self):
        """Encrypting then decrypting returns the original plaintext."""
        enc = FieldEncryptor(self._make_key())
        original = "Jean-Pierre"
        cipher = enc.encrypt(original)
        assert cipher != original  # must be different
        assert enc.decrypt(cipher) == original

    def test_none_passthrough(self):
        """None values pass through unchanged."""
        enc = FieldEncryptor(self._make_key())
        assert enc.encrypt(None) is None
        assert enc.decrypt(None) is None

    def test_empty_string(self):
        """Empty strings encrypt and decrypt correctly."""
        enc = FieldEncryptor(self._make_key())
        cipher = enc.encrypt("")
        assert cipher is not None
        assert enc.decrypt(cipher) == ""

    def test_unicode_roundtrip(self):
        """Unicode characters survive encryption round-trip."""
        enc = FieldEncryptor(self._make_key())
        original = "Éloïse Müller — 日本語"
        assert enc.decrypt(enc.encrypt(original)) == original

    def test_different_ciphertexts_for_same_plaintext(self):
        """Fernet produces different ciphertexts each time (random IV)."""
        enc = FieldEncryptor(self._make_key())
        c1 = enc.encrypt("test")
        c2 = enc.encrypt("test")
        assert c1 != c2  # non-deterministic

    def test_encrypt_patient_fields(self):
        """Bulk encrypt only sensitive fields, leave others untouched."""
        enc = FieldEncryptor(self._make_key())
        data = {
            "nom": "Dupont",
            "prenom": "Marie",
            "telephone": "+228 90 12 34 56",
            "adresse": "Lomé, Togo",
            "date_naissance": "1990-01-01",
            "sexe": "F",
        }
        encrypted = enc.encrypt_patient_fields(data)
        # Sensitive fields should be encrypted (different from original)
        for field in SENSITIVE_PATIENT_FIELDS:
            if data.get(field) is not None:
                assert encrypted[field] != data[field]
        # Non-sensitive fields unchanged
        assert encrypted["date_naissance"] == "1990-01-01"
        assert encrypted["sexe"] == "F"

    def test_decrypt_patient_fields_roundtrip(self):
        """Bulk encrypt then decrypt returns original data."""
        enc = FieldEncryptor(self._make_key())
        data = {
            "nom": "Koffi",
            "prenom": "Ama",
            "telephone": "90123456",
            "adresse": "Kara",
        }
        encrypted = enc.encrypt_patient_fields(data)
        decrypted = enc.decrypt_patient_fields(encrypted)
        assert decrypted == data

    def test_missing_key_raises(self):
        """FieldEncryptor raises ValueError when key is empty."""
        with pytest.raises(ValueError, match="ENCRYPTION_KEY"):
            FieldEncryptor("")

    def test_arbitrary_key_derivation(self):
        """An arbitrary string key is derived into a valid Fernet key."""
        enc = FieldEncryptor("my-simple-passphrase")
        assert enc.decrypt(enc.encrypt("hello")) == "hello"

    def test_invalid_ciphertext_returns_raw(self):
        """Decrypting invalid ciphertext returns the raw value (graceful)."""
        enc = FieldEncryptor(self._make_key())
        result = enc.decrypt("not-a-valid-ciphertext")
        assert result == "not-a-valid-ciphertext"


# =========================================================================
# TLS configuration tests (Exigence 11.2, 11.3)
# =========================================================================


class TestTLSConfig:
    """Tests for TLS configuration verification."""

    def test_verify_tls_config_returns_expected_keys(self):
        info = verify_tls_config()
        assert info["minimum_tls_version"] == "TLSv1.2"
        assert "openssl_version" in info
        assert "protocol" in info


# =========================================================================
# Security headers middleware tests (Exigence 11.2)
# =========================================================================


class TestSecurityHeadersMiddleware:
    """Test that security headers are added to responses."""

    @pytest.mark.asyncio
    async def test_security_headers_added(self):
        """Middleware adds HSTS, X-Content-Type-Options, X-Frame-Options."""
        from starlette.applications import Starlette
        from starlette.responses import PlainTextResponse
        from starlette.routing import Route
        from starlette.testclient import TestClient

        async def homepage(request):
            return PlainTextResponse("ok")

        app = Starlette(routes=[Route("/", homepage)])
        app.add_middleware(SecurityHeadersMiddleware)

        client = TestClient(app)
        resp = client.get("/")
        assert resp.status_code == 200
        assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"


# =========================================================================
# S3 SSE encryption test (Exigence 11.1)
# =========================================================================


class TestS3Encryption:
    """Verify that S3 put_object calls include ServerSideEncryption."""

    @pytest.mark.asyncio
    async def test_upload_passes_sse_aes256(self):
        """KnowledgeBaseService.upload_document passes ServerSideEncryption='AES256'."""
        from app.knowledge.service import KnowledgeBaseService

        svc = KnowledgeBaseService()

        mock_s3 = MagicMock()
        mock_db = AsyncMock()
        mock_db.flush = AsyncMock()
        mock_db.add = MagicMock()

        with (
            patch("app.knowledge.service._get_s3_client", return_value=mock_s3),
            patch("app.knowledge.service.rag_service.index_document"),
            patch("app.knowledge.service.get_settings") as mock_settings,
        ):
            mock_settings.return_value.S3_BUCKET = "test-bucket"
            mock_settings.return_value.S3_ENDPOINT_URL = "http://localhost:4566"

            await svc.upload_document(
                mock_db,
                file_content=b"Hello world",
                filename="test.txt",
                categorie="test",
                admin_id=uuid.uuid4(),
            )

        # Verify put_object was called with ServerSideEncryption
        mock_s3.put_object.assert_called_once()
        call_kwargs = mock_s3.put_object.call_args[1]
        assert call_kwargs["ServerSideEncryption"] == "AES256"


# =========================================================================
# Patient anonymization tests (Exigence 11.8)
# =========================================================================


class TestAnonymizationService:
    """Tests for patient data anonymization."""

    def _make_patient(self, patient_id: uuid.UUID | None = None) -> MagicMock:
        """Create a mock Patient object."""
        p = MagicMock()
        p.id = patient_id or uuid.uuid4()
        p.nom = "Koffi"
        p.prenom = "Ama"
        p.telephone = "+228 90 12 34 56"
        p.adresse = "Lomé, Togo"
        p.date_naissance = date(1990, 1, 15)
        p.sexe = "F"
        p.motif_consultation = "Fièvre"
        p.date_admission = datetime(2024, 1, 1, tzinfo=timezone.utc)
        p.statut_prise_en_charge = "en_attente"
        p.version = 1
        p.modifie_le = datetime.now(timezone.utc)
        return p

    @pytest.mark.asyncio
    async def test_anonymize_replaces_pii_fields(self):
        """Anonymization replaces nom, prenom and clears telephone, adresse."""
        from app.patients.anonymization import AnonymizationService, ANONYMIZED_PREFIX

        svc = AnonymizationService()
        patient = self._make_patient()
        admin_id = uuid.uuid4()

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.flush = AsyncMock()

        with (
            patch("app.patients.anonymization.repo.get_patient_by_id", return_value=patient),
            patch.object(svc._audit, "log_action", new_callable=AsyncMock),
        ):
            result = await svc.anonymize_patient(
                mock_db, patient.id, requested_by=admin_id, reason="RGPD request"
            )

        assert result.nom.startswith(ANONYMIZED_PREFIX)
        assert result.prenom.startswith(ANONYMIZED_PREFIX)
        assert result.telephone is None
        assert result.adresse is None

    @pytest.mark.asyncio
    async def test_anonymize_deletes_version_history(self):
        """Anonymization deletes all PatientVersion records."""
        from app.patients.anonymization import AnonymizationService

        svc = AnonymizationService()
        patient = self._make_patient()

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.flush = AsyncMock()

        with (
            patch("app.patients.anonymization.repo.get_patient_by_id", return_value=patient),
            patch.object(svc._audit, "log_action", new_callable=AsyncMock),
        ):
            await svc.anonymize_patient(
                mock_db, patient.id, requested_by=uuid.uuid4()
            )

        # Verify that db.execute was called (for the DELETE statement)
        assert mock_db.execute.called

    @pytest.mark.asyncio
    async def test_anonymize_logs_audit_trail(self):
        """Anonymization logs the operation in the audit trail."""
        from app.patients.anonymization import AnonymizationService

        svc = AnonymizationService()
        patient = self._make_patient()
        admin_id = uuid.uuid4()

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.flush = AsyncMock()

        with (
            patch("app.patients.anonymization.repo.get_patient_by_id", return_value=patient),
            patch.object(svc._audit, "log_action", new_callable=AsyncMock) as mock_log,
        ):
            await svc.anonymize_patient(
                mock_db, patient.id, requested_by=admin_id, reason="Patient request"
            )

        mock_log.assert_called_once()
        call_kwargs = mock_log.call_args[1]
        assert call_kwargs["utilisateur_id"] == admin_id
        assert call_kwargs["entite_id"] == patient.id
        assert call_kwargs["details"]["action"] == "anonymization"
        assert call_kwargs["details"]["reason"] == "Patient request"

    @pytest.mark.asyncio
    async def test_anonymize_nonexistent_patient_raises(self):
        """Anonymizing a non-existent patient raises PatientError."""
        from app.patients.anonymization import AnonymizationService
        from app.patients.service import PatientError

        svc = AnonymizationService()
        mock_db = AsyncMock()

        with patch("app.patients.anonymization.repo.get_patient_by_id", return_value=None):
            with pytest.raises(PatientError):
                await svc.anonymize_patient(
                    mock_db, uuid.uuid4(), requested_by=uuid.uuid4()
                )

    @pytest.mark.asyncio
    async def test_anonymize_preserves_medical_data(self):
        """Anonymization preserves non-PII medical fields."""
        from app.patients.anonymization import AnonymizationService

        svc = AnonymizationService()
        patient = self._make_patient()
        original_motif = patient.motif_consultation
        original_sexe = patient.sexe
        original_dob = patient.date_naissance

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.flush = AsyncMock()

        with (
            patch("app.patients.anonymization.repo.get_patient_by_id", return_value=patient),
            patch.object(svc._audit, "log_action", new_callable=AsyncMock),
        ):
            result = await svc.anonymize_patient(
                mock_db, patient.id, requested_by=uuid.uuid4()
            )

        # Medical data should be preserved
        assert result.motif_consultation == original_motif
        assert result.sexe == original_sexe
        assert result.date_naissance == original_dob
