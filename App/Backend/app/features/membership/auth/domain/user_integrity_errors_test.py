"""A unique violation at commit gets the same answer as the pre-check."""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import AlreadyExistsError
from app.features.membership.auth.domain.user_integrity_errors import user_write_error
from app.features.membership.auth.domain.user_model import User


@pytest.mark.parametrize(
    ("username", "email", "error_code"),
    [
        ("testuser", "other@example.com", "user.username_exists"),
        ("other", "testuser@example.com", "user.email_exists"),
    ],
)
def test_unique_violation_is_already_exists(app, test_user, username, email, error_code):
    """The violated constraint decides between username and email conflict."""
    user = User(username=username, email=email, role="user", organization_id=test_user["organization_id"])
    user.set_password("OtherPass123!")
    db.session.add(user)

    with pytest.raises(IntegrityError) as exc:
        db.session.commit()
    db.session.rollback()

    error = user_write_error(exc.value, message="Failed to create user", error_code="user.create_failed")
    assert isinstance(error, AlreadyExistsError)
    assert error.error_code == error_code
