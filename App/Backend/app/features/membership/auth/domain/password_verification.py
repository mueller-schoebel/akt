"""Constant-cost password verification for the logins (issues #995 and #1002).

A login for an account that does not exist must cost as much as a wrong
password, or the response time tells an attacker which usernames or emails
exist. So when no account is found, the password is still checked with
bcrypt, against a dummy hash. That hash is computed once, at import, with the
same ``bcrypt.gensalt()`` default cost that ``User.set_password``,
``SuperAdmin.set_password`` and ``CustomerAccount.set_password`` use. Used by
the staff login and the customer-account login.
"""

import secrets
from typing import Protocol

import bcrypt

from app.core.shared.utils.user_validation import exceeds_bcrypt_limit

# Hash of a random, discarded secret: no password can match it.
DUMMY_PASSWORD_HASH: str = bcrypt.hashpw(
    secrets.token_urlsafe(32).encode("utf-8"), bcrypt.gensalt()
).decode("utf-8")
# Fixed bcrypt input for the cost-only check of an over-long password.
_OVERLONG_PLACEHOLDER = b"overlong-password-placeholder"


class PasswordPrincipal(Protocol):
    """Any account that can verify its own password (User, SuperAdmin, CustomerAccount)."""

    def check_password(self, password: str) -> bool:
        """Return True if ``password`` matches the stored hash."""
        ...


def verify_password(principal: PasswordPrincipal | None, password: str) -> bool:
    """Check a password with one bcrypt run, whether or not the account exists.

    Args:
        principal: The account the login resolved to, or None if none was found.
        password: The submitted plaintext password.

    Returns:
        True only if ``principal`` exists and the password matches its hash.
        A password over bcrypt's 72-byte limit never matches (bcrypt >= 5
        would raise ValueError); it is not truncated.
    """
    if exceeds_bcrypt_limit(password):
        # No stored password can be this long (registration rejects it), so
        # it fails for every account. Still pay one bcrypt check, on a fixed
        # input against the dummy hash, so the cost matches every other attempt.
        bcrypt.checkpw(_OVERLONG_PLACEHOLDER, DUMMY_PASSWORD_HASH.encode("utf-8"))
        return False
    if principal is None:
        bcrypt.checkpw(password.encode("utf-8"), DUMMY_PASSWORD_HASH.encode("utf-8"))
        return False
    return principal.check_password(password)
