"""Tests for claim_secret_crypto."""

from app.core.shared.utils.claim_secret_crypto import (
    decrypt_claim_secret,
    encrypt_claim_secret,
    hash_claim_secret,
)


class TestEncryptDecryptClaimSecret:
    """Round-tripping a plaintext through encrypt/decrypt recovers it."""

    def test_decrypt_recovers_the_original_plaintext(self, app):
        with app.app_context():
            plaintext = "8b1c1e2e-4b0a-4a3e-9c2a-2f6b1a7d5e10"

            encrypted = encrypt_claim_secret(plaintext)

            assert encrypted != plaintext
            assert decrypt_claim_secret(encrypted) == plaintext

    def test_encrypting_the_same_plaintext_twice_yields_different_ciphertext(self, app):
        """Fernet includes a random nonce — ciphertext must not be a stable lookup key."""
        with app.app_context():
            plaintext = "8b1c1e2e-4b0a-4a3e-9c2a-2f6b1a7d5e10"

            first = encrypt_claim_secret(plaintext)
            second = encrypt_claim_secret(plaintext)

            assert first != second
            assert decrypt_claim_secret(first) == plaintext
            assert decrypt_claim_secret(second) == plaintext


class TestHashClaimSecret:
    """The lookup hash is deterministic, unlike the encrypted value."""

    def test_hashing_the_same_plaintext_twice_yields_the_same_hash(self, app):
        with app.app_context():
            plaintext = "8b1c1e2e-4b0a-4a3e-9c2a-2f6b1a7d5e10"

            assert hash_claim_secret(plaintext) == hash_claim_secret(plaintext)

    def test_different_plaintexts_yield_different_hashes(self, app):
        with app.app_context():
            assert hash_claim_secret("secret-a") != hash_claim_secret("secret-b")
