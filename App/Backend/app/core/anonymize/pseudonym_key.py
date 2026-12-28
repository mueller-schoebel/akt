"""Resolve the pseudonym key K from env or file (never from code, never logged)."""

import secrets
from collections.abc import Mapping
from pathlib import Path

from app.core.anonymize import config
from app.core.shared.exceptions import ValidationError


def resolve_pseudonym_key(
    environ: Mapping[str, str], key_file: str | None = None
) -> bytes:
    """Return K from ``key_file`` or the environment, or a fresh random one.

    Args:
        environ: Process environment (``ANONYMIZE_PSEUDONYM_KEY``).
        key_file: Optional path of a file holding the key.

    Returns:
        The key bytes. Under ``PSEUDONYM_KEY_POLICY == "per_run"`` a random key
        is generated when none is supplied; it is only held in memory.

    Raises:
        ValidationError: Key too short, or missing under the "persistent" policy.
    """
    raw = (
        Path(key_file).read_text().strip()
        if key_file
        else environ.get(config.PSEUDONYM_KEY_ENV)
    )
    if not raw:
        if config.PSEUDONYM_KEY_POLICY == "per_run":
            return secrets.token_bytes(32)
        raise ValidationError(
            f"{config.PSEUDONYM_KEY_ENV} (or --key-file) is required",
            error_code="anonymize.key_required",
        )
    if len(raw) < config.PSEUDONYM_KEY_MIN_LENGTH:
        raise ValidationError(
            "Pseudonym key is too short", error_code="anonymize.key_too_short"
        )
    return raw.encode()
