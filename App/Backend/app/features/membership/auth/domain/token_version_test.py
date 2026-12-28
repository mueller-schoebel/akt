"""Unit tests for the token_version revocation counter (AT-348)."""

from types import SimpleNamespace

from app.features.membership.auth.domain.token_version import (
    is_token_stale,
    revoke_principal_tokens,
)


def _principal(version):
    return SimpleNamespace(token_version=version)


def test_matching_version_is_fresh():
    assert is_token_stale(_principal(3), {"tv": 3}) is False


def test_older_version_is_stale():
    assert is_token_stale(_principal(3), {"tv": 2}) is True


def test_missing_claim_counts_as_version_zero():
    assert is_token_stale(_principal(0), {}) is False
    assert is_token_stale(_principal(1), {}) is True


def test_unflushed_default_counts_as_zero():
    assert is_token_stale(_principal(None), {"tv": 0}) is False


def test_revoke_bumps_version_so_old_tokens_go_stale():
    principal = _principal(0)
    revoke_principal_tokens(principal)
    assert principal.token_version == 1
    assert is_token_stale(principal, {"tv": 0}) is True
    assert is_token_stale(principal, {"tv": 1}) is False
