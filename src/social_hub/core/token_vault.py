"""Fernet symmetric encryption wrapper for OAuth access and refresh tokens."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from social_hub.config import get_settings


def derive_fernet_key(raw_key: str) -> bytes:
    """Return a valid 32-byte urlsafe base64-encoded Fernet key.

    If ``raw_key`` is already a valid Fernet key, it is used directly.
    Otherwise, a deterministic key is derived via SHA-256 so local dev
    and test environments with placeholder secrets do not crash.
    """
    candidate = raw_key.encode("utf-8")
    try:
        Fernet(candidate)
        return candidate
    except (ValueError, TypeError):
        digest = hashlib.sha256(candidate).digest()
        return base64.urlsafe_b64encode(digest)


class TokenVault:
    """Encrypts and decrypts OAuth tokens using Fernet symmetric encryption."""

    def __init__(self, encryption_key: str | None = None) -> None:
        raw_key = encryption_key if encryption_key is not None else get_settings().encryption_key
        self._fernet = Fernet(derive_fernet_key(raw_key))

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext token into a base64 ciphertext string."""
        if not plaintext:
            raise ValueError("Cannot encrypt an empty token.")
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a ciphertext string back to plaintext.

        Raises:
            InvalidToken: If the ciphertext is corrupted or encrypted with a different key.
        """
        return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")

    def can_decrypt(self, ciphertext: str) -> bool:
        """Check whether a ciphertext can be decrypted with this vault's key."""
        try:
            self.decrypt(ciphertext)
            return True
        except InvalidToken:
            return False


def get_token_vault() -> TokenVault:
    """Construct a TokenVault using the current application settings."""
    return TokenVault(get_settings().encryption_key)
