"""Application-level field encryption using Fernet (AES-256-CBC).

Since PostgreSQL does not natively support TDE (Transparent Data Encryption),
we use application-level encryption for sensitive patient fields (nom, prenom,
telephone, adresse) via the ``cryptography`` library's Fernet implementation,
which uses AES-256-CBC with HMAC-SHA256 for authenticated encryption.

Exigence 11.1 — Chiffrement AES-256 au repos.
"""

from __future__ import annotations

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

# Fields on the Patient model that contain PII and must be encrypted at rest.
SENSITIVE_PATIENT_FIELDS: tuple[str, ...] = ("nom", "prenom", "telephone", "adresse")


def _derive_fernet_key(raw_key: str) -> bytes:
    """Derive a valid 32-byte Fernet key from an arbitrary string.

    If *raw_key* is already a valid Fernet key (url-safe base64 of 32 bytes)
    it is returned as-is.  Otherwise we derive one via SHA-256.
    """
    # Try using it directly as a Fernet key
    try:
        Fernet(raw_key.encode())
        return raw_key.encode()
    except Exception:
        pass

    # Derive a 32-byte key via SHA-256 and base64-encode for Fernet
    digest = hashlib.sha256(raw_key.encode()).digest()
    return base64.urlsafe_b64encode(digest)


class FieldEncryptor:
    """Encrypt / decrypt individual string fields using Fernet (AES-256).

    Usage::

        enc = FieldEncryptor(settings.ENCRYPTION_KEY)
        cipher = enc.encrypt("Jean")
        plain  = enc.decrypt(cipher)
    """

    def __init__(self, key: str) -> None:
        if not key:
            raise ValueError("ENCRYPTION_KEY must be set for field encryption")
        self._fernet = Fernet(_derive_fernet_key(key))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def encrypt(self, plaintext: str | None) -> str | None:
        """Encrypt a plaintext string.  Returns ``None`` if input is ``None``."""
        if plaintext is None:
            return None
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str | None) -> str | None:
        """Decrypt a ciphertext string.  Returns ``None`` if input is ``None``."""
        if ciphertext is None:
            return None
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except InvalidToken:
            logger.warning("Failed to decrypt field — returning raw value")
            return ciphertext

    # ------------------------------------------------------------------
    # Bulk helpers for Patient dicts
    # ------------------------------------------------------------------

    def encrypt_patient_fields(self, data: dict) -> dict:
        """Return a copy of *data* with sensitive fields encrypted."""
        out = dict(data)
        for field in SENSITIVE_PATIENT_FIELDS:
            if field in out and out[field] is not None:
                out[field] = self.encrypt(out[field])
        return out

    def decrypt_patient_fields(self, data: dict) -> dict:
        """Return a copy of *data* with sensitive fields decrypted."""
        out = dict(data)
        for field in SENSITIVE_PATIENT_FIELDS:
            if field in out and out[field] is not None:
                out[field] = self.decrypt(out[field])
        return out
