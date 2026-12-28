"""Tests for ``update_reauth_actions``: re-auth only on an actual protected change (#868, #991)."""

import pytest

from app.features.membership.auth.domain.admin_reauth import (
    ACTION_CHANGE_ADMIN_EMAIL,
    ACTION_DEACTIVATE_ADMIN,
    ACTION_DEMOTE_ADMIN,
    ACTION_PROMOTE_TO_ADMIN,
    ACTION_REACTIVATE_ADMIN,
    update_reauth_actions,
)
from app.features.membership.auth.domain.user_model import User


def _target(role, email="target@example.com"):
    return User(id=9, username="target", email=email, role=role)


@pytest.mark.parametrize(
    ("role", "new_role", "new_email", "expected"),
    [
        ("user", "admin", None, [ACTION_PROMOTE_TO_ADMIN]),
        ("user", "user", "other@example.com", []),
        ("user", None, None, []),
        ("admin", "admin", "target@example.com", []),
        ("admin", "admin", " target@EXAMPLE.com ", []),
        ("admin", None, "other@example.com", [ACTION_CHANGE_ADMIN_EMAIL]),
        ("admin", "user", None, [ACTION_DEMOTE_ADMIN]),
        ("admin", "user", "other@example.com", [ACTION_CHANGE_ADMIN_EMAIL, ACTION_DEMOTE_ADMIN]),
        ("user", "admin", "other@example.com", [ACTION_PROMOTE_TO_ADMIN]),
    ],
)
def test_update_reauth_actions(role, new_role, new_email, expected):
    assert update_reauth_actions(_target(role), new_role, new_email) == expected


@pytest.mark.parametrize(
    ("role", "is_active", "new_is_active", "expected"),
    [
        ("admin", True, False, [ACTION_DEACTIVATE_ADMIN]),
        ("admin", True, True, []),
        ("admin", False, False, []),
        ("admin", False, True, [ACTION_REACTIVATE_ADMIN]),
        ("user", True, False, []),
    ],
)
def test_deactivating_an_active_admin_needs_reauth(role, is_active, new_is_active, expected):
    target = _target(role)
    target.is_active = is_active

    assert update_reauth_actions(target, None, None, new_is_active) == expected
