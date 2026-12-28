"""VAPID key pair generation for Web Push (HAP-27).

The generated pair is meant to be copied into `VAPID_PUBLIC_KEY`/
`VAPID_PRIVATE_KEY` once and kept stable — the public key can't change
without invalidating every browser's existing push subscription.
"""

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def generate_vapid_keypair() -> str:
    """Generate a P-256 VAPID key pair in the URL-safe base64 form Web Push expects.

    Returns:
        A two-line string: `VAPID_PUBLIC_KEY=...` then `VAPID_PRIVATE_KEY=...`,
        ready to paste into a `.env` file.
    """
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()

    private_value = private_key.private_numbers().private_value.to_bytes(32, "big")
    private_b64 = _url_safe_b64(private_value)

    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    public_b64 = _url_safe_b64(public_bytes)

    return f"VAPID_PUBLIC_KEY={public_b64}\nVAPID_PRIVATE_KEY={private_b64}"


def _url_safe_b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
