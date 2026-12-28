"""Tests for the year-metadata routes' permission boundary (AT-165).

year_metadata_routes.py has no other HTTP-level test coverage today (only
the domain-model test_year_metadata_model.py); these two tests cover only
the permission check added in AT-165, not the endpoints' business logic.
"""

from flask_jwt_extended import create_access_token

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission


def _make_user_and_token(app, organization_id, username):
    with app.app_context():
        user = User(
            username=username,
            email=f"{username}@example.com",
            organization_id=organization_id,
        )
        user.set_password("TestPass123!")
        db.session.add(user)
        db.session.commit()

        token = create_access_token(
            identity=str(user.id),
            additional_claims={
                "username": user.username,
                "role": user.role,
                "organization_id": str(user.organization_id),
            },
        )
        return user.id, token


def test_get_year_metadata_without_draws_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'draws' grant gets 403."""
    _, token = _make_user_and_token(
        app, test_organization["id"], "ungranted_yearmeta_user"
    )

    response = client.get(
        "/api/years/2025/metadata", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def test_get_year_metadata_with_draws_permission_passes_authorization(
    client, app, test_organization
):
    """Test that a non-admin User with the 'draws' grant is authorized through.

    No metadata has been created for this year, so a 404 "not found"
    response (rather than 403) proves the permission check let the request
    through to the handler.
    """
    user_id, token = _make_user_and_token(
        app, test_organization["id"], "granted_yearmeta_user"
    )
    with app.app_context():
        db.session.add(UserPermission(user_id=user_id, feature="draws:read"))
        db.session.commit()

    response = client.get(
        "/api/years/2025/metadata", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404
