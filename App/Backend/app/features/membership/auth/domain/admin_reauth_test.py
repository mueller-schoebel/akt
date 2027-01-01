"""Tests for ``update_reauth_actions`` and ``user_status_actions``: only an actual change counts (#868, #991)."""

import pytest

from app.features.membership.auth.domain.admin_reauth import (
    ACTION_CHANGE_ADMIN_EMAIL,
    ACTION_DEACTIVATE_ADMIN,
    ACTION_DEACTIVATE_USER,
    ACTION_DEMOTE_ADMIN,
    ACTION_PROMOTE_TO_ADMIN,
    ACTION_REACTIVATE_ADMIN,
    ACTION_REACTIVATE_USER,
    update_reauth_actions,
    user_status_actions,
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


@pytest.mark.parametrize(
    ("role", "is_active", "new_is_active", "expected"),
    [
        ("user", True, False, [ACTION_DEACTIVATE_USER]),
        ("user", False, True, [ACTION_REACTIVATE_USER]),
        ("user", True, True, []),
        ("user", False, False, []),
        ("user", True, None, []),
        ("admin", True, False, []),
        ("admin", False, True, []),
    ],
)
def test_user_status_actions_cover_only_non_admins(role, is_active, new_is_active, expected):
    target = _target(role)
    target.is_active = is_active

    assert user_status_actions(target, new_is_active) == expected
