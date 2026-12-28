"""Keyed, deterministic derivation of pseudonyms and dummy values.

All values derive from ``HMAC-SHA256(K, domain NUL value)``. K lives only in
this object, is never logged and is dropped with the object.
"""

import hashlib
import hmac
from collections.abc import Sequence


class Pseudonymizer:
    """Derives deterministic values from a secret key K."""

    __slots__ = ("_key",)

    def __init__(self, key: bytes) -> None:
        """Hold the key; never exposed via ``repr``.

        Args:
            key: Secret pseudonym key K.
        """
        self._key = key

    def __repr__(self) -> str:
        """Return a representation that does not contain the key."""
        return "<Pseudonymizer key=hidden>"

    def digest(self, domain: str, value: str) -> bytes:
        """Return HMAC-SHA256 over ``domain`` and ``value``."""
        message = f"{domain}\x00{value}".encode()
        return hmac.new(self._key, message, hashlib.sha256).digest()

    def hex(self, domain: str, value: str, length: int) -> str:
        """Return ``length`` hex characters derived from the value."""
        return self.digest(domain, value).hex()[:length]

    def digits(self, domain: str, value: str, count: int) -> str:
        """Return ``count`` decimal digits derived from the value."""
        number = int.from_bytes(self.digest(domain, value), "big")
        return str(number).zfill(count)[-count:] if count else ""

    def pick(
        self, domain: str, value: str, options: Sequence[str], by_length: bool = True
    ) -> str:
        """Pick an option deterministically, never equal to ``value``.

        Args:
            domain: Domain separation label.
            value: Original value (also the hash input).
            options: Candidate replacements.
            by_length: Restrict to candidates whose length is within one of
                the original; otherwise to the five closest in length.

        Returns:
            A replacement from ``options`` different from ``value``.
        """
        pool = [o for o in options if o != value]
        if by_length:
            close = [o for o in pool if abs(len(o) - len(value)) <= 1]
            if not close:
                close = sorted(pool, key=lambda o: abs(len(o) - len(value)))[:5]
            pool = close
        index = int.from_bytes(self.digest(domain, value)[:8], "big") % len(pool)
        return pool[index]
