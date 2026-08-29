"""Token encryption module using Fernet symmetric encryption.

Encrypts access tokens and refresh tokens at rest in database storage.
"""

from __future__ import annotations

import base64
import hashlib
import logging
from os import getenv

from cryptography.fernet import Fernet

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_fernet_instance: Fernet | None = None


def _get_fernet() -> Fernet:
    """Initialize Fernet encryption cipher using TOKEN_ENCRYPTION_KEY or derived key."""
    global _fernet_instance
    if _fernet_instance is None:
        raw_key = getenv("TOKEN_ENCRYPTION_KEY")
        if not raw_key:
            settings = get_settings()
            raw_key = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"

        # Derive 32-byte URL-safe base64 key from raw key string
        digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
        fernet_key = base64.urlsafe_b64encode(digest)
        _fernet_instance = Fernet(fernet_key)
    return _fernet_instance


def encrypt_token(plain_token: str | None) -> str | None:
    """Encrypt a plain text token string."""
    if not plain_token:
        return None
    try:
        cipher = _get_fernet()
        return cipher.encrypt(plain_token.encode("utf-8")).decode("utf-8")
    except Exception as exc:
        logger.error("Token encryption failed: %s", exc)
        raise RuntimeError("Failed to encrypt token") from exc


def decrypt_token(cipher_text: str | None) -> str | None:
    """Decrypt an encrypted token string back to plain text."""
    if not cipher_text:
        return None
    try:
        cipher = _get_fernet()
        return cipher.decrypt(cipher_text.encode("utf-8")).decode("utf-8")
    except Exception as exc:
        logger.error("Token decryption failed: %s", exc)
        raise RuntimeError("Failed to decrypt token") from exc
