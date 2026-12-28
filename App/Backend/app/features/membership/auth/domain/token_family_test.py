"""Tests for ``revoke_session_tokens`` audit-claim handling (#867 finding 5)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import revoke_session_tokens


def _claims(fid, audit):
    claims = {
        "jti": f"jti-{fid}",
        "type": "access",
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "sub": "1",
        "fid": fid,
    }
    if audit is not None:
        claims["audit"] = audit
    return claims


@pytest.mark.parametrize(("audit", "family_revoked"), [(True, False), (None, True), (False, True), (1, True), ("true", True)])
def test_only_a_real_audit_claim_skips_family_revocation(app, audit, family_revoked):
    """Same rule as the audit-token guard: only ``audit is True`` marks a broker token."""
    fid = f"fam-{audit!r}"
    with app.app_context():
        revoke_session_tokens([_claims(fid, audit)])

        assert TokenBlacklist.is_revoked(f"jti-{fid}")
        assert TokenBlacklist.is_revoked(fid) is family_revoked
