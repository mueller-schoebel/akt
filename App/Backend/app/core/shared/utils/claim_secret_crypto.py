"""Encryption at rest for WinningNumber.claim_secret.

A leaked DB dump must not hand out every unclaimed ticket's secret.
Encryption (not hashing) is used deliberately: the print-shop export
needs to recover the plaintext on demand, arbitrarily long after
generation (e.g. reprinting after a lost export file) — a capability
hashing would destroy irreversibly. `CLAIM_SECRET_ENCRYPTION_KEY` must
be stored outside the database (env var/secrets manager) for this to
protect anything; a DB dump alone is then useless without it.

`encrypt_claim_secret`/`decrypt_claim_secret` recover the plaintext for
display (export). `hash_claim_secret` produces a deterministic, keyed
digest for equality lookups (claim-time), since Fernet's ciphertext is
randomized per call and can't be used as a lookup key.
"""

import hashlib
import hmac

from cryptography.fernet import Fernet
from flask import current_app


def _key_bytes() -> bytes:
    key = current_app.config["CLAIM_SECRET_ENCRYPTION_KEY"]
    return key.encode() if isinstance(key, str) else key


def encrypt_claim_secret(plaintext: str) -> str:
    """Encrypt a plaintext claim_secret for storage.

    Args:
        plaintext: The UUID string to encrypt.

    Returns:
        A Fernet token (url-safe base64 string) — different every call
        for the same plaintext, since Fernet includes a random nonce.
    """
    return Fernet(_key_bytes()).encrypt(plaintext.encode()).decode()


def decrypt_claim_secret(token: str) -> str:
    """Recover the plaintext claim_secret from its stored Fernet token.

    Args:
        token: The Fernet token previously returned by `encrypt_claim_secret`.

    Returns:
        The original plaintext UUID string.
    """
    return Fernet(_key_bytes()).decrypt(token.encode()).decode()


def hash_claim_secret(plaintext: str) -> str:
    """Compute the deterministic lookup hash for a plaintext claim_secret.

    Args:
        plaintext: The UUID string to hash.

    Returns:
        A hex-encoded HMAC-SHA256 digest, keyed by
        `CLAIM_SECRET_ENCRYPTION_KEY` so it can't be recomputed without
        that key even if the digest algorithm is known.
    """
    return hmac.new(_key_bytes(), plaintext.encode(), hashlib.sha256).hexdigest()
