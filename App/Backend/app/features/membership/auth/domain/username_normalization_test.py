"""Every user-create path validates and normalises the username (audit F-13).

The admin path (``POST /api/auth/users``) used to store the username as typed:
any characters, any case, Unicode look-alikes. It now goes through the same
rules as public registration, and the lookups match the normalised form.
"""

import pytest

from app import db
from app.core.shared.exceptions import AlreadyExistsError, ValidationError
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService

PASSWORD = "TestPass123!"


def _create(org_id, username, email="new@example.com"):
    return UserService.create_user(
        username=username, email=email, password=PASSWORD, organization_id=org_id
    )


class TestCreateUserNormalisesUsername:
    """``UserService.create_user`` is the one place all create paths go through."""

    def test_username_is_stripped_and_lowercased(self, app, test_organization):
        """Mixed case and surrounding blanks are stored in the canonical form."""
        with app.app_context():
            user = _create(test_organization["id"], "  Max.Mustermann ")
            assert user.username == "max.mustermann"

    def test_fullwidth_compatibility_characters_fold_to_ascii(self, app, test_organization):
        """NFKC turns full-width look-alikes into their ASCII letters."""
        with app.app_context():
            user = _create(test_organization["id"], "ａｄｍｉｎ２")
            assert user.username == "admin2"

    @pytest.mark.parametrize(
        "username",
        [
            "аdmin",  # Cyrillic "а" that looks like a Latin "a"
            "bad name",
            "user@example",
            "_leading",
            "zero​width",
        ],
    )
    def test_invalid_characters_are_rejected(self, app, test_organization, username):
        """Only ASCII letters, digits, ``.``, ``_`` and ``-`` are allowed, starting alphanumeric."""
        with app.app_context(), pytest.raises(ValidationError) as exc_info:
            _create(test_organization["id"], username)
        assert exc_info.value.error_code == "user.username_invalid"

    def test_too_long_username_is_rejected(self, app, test_organization):
        """More than 50 characters is its own error code."""
        with app.app_context(), pytest.raises(ValidationError) as exc_info:
            _create(test_organization["id"], "a" * 51)
        assert exc_info.value.error_code == "user.username_too_long"

    def test_too_short_username_keeps_its_code(self, app, test_organization):
        """The existing code for a short name stays the same."""
        with app.app_context(), pytest.raises(ValidationError) as exc_info:
            _create(test_organization["id"], "ab")
        assert exc_info.value.error_code == "user.username_too_short"

    def test_case_twin_of_a_legacy_username_is_a_duplicate(self, app, test_organization):
        """A legacy mixed-case row blocks its lowercase twin in the same org."""
        with app.app_context():
            legacy = User(username="LegacyBob", email="bob@example.com", organization_id=test_organization["id"])
            legacy.set_password(PASSWORD)
            db.session.add(legacy)
            db.session.commit()

            with pytest.raises(AlreadyExistsError) as exc_info:
                _create(test_organization["id"], "legacybob")
            assert exc_info.value.error_code == "user.username_exists"


class TestAdminCreateRoute:
    """``POST /api/auth/users`` answers with the error codes, and the new user can log in."""

    def test_invalid_username_answers_400_with_code(self, client, admin_auth_headers):
        """The admin route no longer stores arbitrary characters."""
        response = client.post(
            "/api/auth/users",
            json={"username": "bad name", "email": "x@example.com", "password": PASSWORD},
            headers=admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "user.username_invalid"

    def test_user_logs_in_with_the_name_as_typed_by_the_admin(
        self, client, admin_auth_headers, test_organization
    ):
        """Stored lowercase, the user can still log in with the mixed-case name they were given."""
        created = client.post(
            "/api/auth/users",
            json={"username": "Erika.Muster", "email": "erika@example.com", "password": PASSWORD},
            headers=admin_auth_headers,
        )
        assert created.status_code == 201
        assert created.get_json()["user"]["username"] == "erika.muster"

        login = client.post(
            "/api/auth/login",
            json={"username": "Erika.Muster", "password": PASSWORD, "org_slug": test_organization["slug"]},
        )
        assert login.status_code == 200

    def test_legacy_mixed_case_user_still_logs_in(self, client, test_organization):
        """Rows created before the fix keep logging in with their exact name."""
        with client.application.app_context():
            user = User(username="LegacyAnna", email="anna@example.com", organization_id=test_organization["id"])
            user.set_password(PASSWORD)
            db.session.add(user)
            db.session.commit()

        login = client.post(
            "/api/auth/login",
            json={"username": "LegacyAnna", "password": PASSWORD, "org_slug": test_organization["slug"]},
        )
        assert login.status_code == 200


class TestOrgCreationWithInvalidAdminName:
    """Org creation runs the same check and leaves nothing behind when it fails."""

    def test_invalid_admin_username_rolls_back_the_organization(self, app):
        """``user.username_invalid``, and no organization row with that slug survives."""
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )
        from app.features.membership.organization.domain.organization_service import (
            OrganizationService,
        )

        with app.app_context():
            with pytest.raises(ValidationError) as exc_info:
                OrganizationService.create_organization(
                    name="Umlaut Org", slug="umlaut-org", admin_username="Max Müller",
                    admin_email="max@example.com", admin_password=PASSWORD,
                )
            assert exc_info.value.error_code == "user.username_invalid"
            assert Organization.query.filter_by(slug="umlaut-org").first() is None


def test_failed_admin_creation_drops_the_new_org_schema(app):
    """A failure after the schema was migrated removes that schema again (PR #1009 review)."""
    from unittest import mock

    from sqlalchemy import text

    from app.core.shared.db import org_migrations
    from app.features.membership.organization.domain import organization_service

    created: list = []

    def migrate_and_remember(organization_id):
        created.append(organization_id)
        org_migrations.apply_org_migrations(organization_id)

    with (
        app.app_context(),
        mock.patch.object(organization_service, "apply_org_migrations", migrate_and_remember),
        mock.patch.object(UserService, "create_user", side_effect=RuntimeError("boom")),
        pytest.raises(RuntimeError),
    ):
        organization_service.OrganizationService.create_organization(
            name="Boom", slug="boom-org", admin_username="boomadmin",
            admin_email="boom@example.com", admin_password=PASSWORD,
        )

    schema = f"org_{str(created[0]).replace('-', '_')}"
    with app.app_context():
        exists = db.session.execute(
            text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"), {"s": schema}
        ).first()
    assert exists is None
