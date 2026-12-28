"""Tests for generate_vapid_keypair."""

import base64

from app.core.shared.utils.vapid import generate_vapid_keypair


class TestGenerateVapidKeypair:
    """Test cases for generate_vapid_keypair."""

    def test_returns_public_and_private_key_lines(self):
        """The output has exactly the two expected env-var lines."""
        result = generate_vapid_keypair()

        lines = result.split("\n")
        assert len(lines) == 2
        assert lines[0].startswith("VAPID_PUBLIC_KEY=")
        assert lines[1].startswith("VAPID_PRIVATE_KEY=")

    def test_public_key_decodes_to_65_bytes(self):
        """The public key is an uncompressed P-256 point: 0x04 + 32 + 32 bytes."""
        result = generate_vapid_keypair()
        public_b64 = result.split("\n")[0].split("=", 1)[1]

        padded = public_b64 + "=" * (-len(public_b64) % 4)
        decoded = base64.urlsafe_b64decode(padded)

        assert len(decoded) == 65
        assert decoded[0] == 0x04

    def test_private_key_decodes_to_32_bytes(self):
        """The private key is a raw 32-byte P-256 scalar."""
        result = generate_vapid_keypair()
        private_b64 = result.split("\n")[1].split("=", 1)[1]

        padded = private_b64 + "=" * (-len(private_b64) % 4)
        decoded = base64.urlsafe_b64decode(padded)

        assert len(decoded) == 32

    def test_generates_a_different_pair_each_call(self):
        """Two calls produce different key pairs."""
        assert generate_vapid_keypair() != generate_vapid_keypair()
