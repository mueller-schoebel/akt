"""Tests for the SuperAdmin model."""

from app import db
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


class TestSuperAdminModel:
    """Test cases for SuperAdmin model."""

    def test_create_super_admin(self, app):
        """Test creating a new super admin."""
        with app.app_context():
            admin = SuperAdmin(username="root", email="root@example.com")
            admin.set_password("RootPass123!")

            db.session.add(admin)
            db.session.commit()

            assert admin.id is not None
            assert admin.username == "root"
            assert admin.email == "root@example.com"
            assert admin.created_at is not None

    def test_password_hashing(self, app):
        """Test that password is hashed and not stored as plain text."""
        with app.app_context():
            admin = SuperAdmin(username="root", email="root@example.com")
            admin.set_password("RootPass123!")

            assert admin.password_hash != "RootPass123!"
            assert len(admin.password_hash) > 50

    def test_password_verification(self, app):
        """Test password verification."""
        with app.app_context():
            admin = SuperAdmin(username="root", email="root@example.com")
            admin.set_password("RootPass123!")

            assert admin.check_password("RootPass123!") is True
            assert admin.check_password("WrongPass123!") is False

    def test_to_dict_excludes_password_hash(self, app):
        """Test super admin serialization excludes the password hash."""
        with app.app_context():
            admin = SuperAdmin(username="root", email="root@example.com")
            admin.set_password("RootPass123!")
            db.session.add(admin)
            db.session.commit()

            data = admin.to_dict()

            assert data["username"] == "root"
            assert data["email"] == "root@example.com"
            assert "password_hash" not in data

    def test_unique_username_constraint(self, app):
        """Test that username must be globally unique (no org scoping for SuperAdmin)."""
        from sqlalchemy.exc import IntegrityError

        with app.app_context():
            admin1 = SuperAdmin(username="root", email="root1@example.com")
            admin1.set_password("RootPass123!")
            db.session.add(admin1)
            db.session.commit()

            admin2 = SuperAdmin(username="root", email="root2@example.com")
            admin2.set_password("RootPass123!")
            db.session.add(admin2)

            import pytest

            with pytest.raises(IntegrityError):
                db.session.commit()
