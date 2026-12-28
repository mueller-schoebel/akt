"""
Tests for customer models.

Tests cover:
- Customer model CRUD operations
- WinningNumber model and relationships
- Validation and constraints
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.customer.domain.models import Customer, WinningNumber


class TestCustomerModel:
    """Test Customer model functionality."""

    def test_create_customer(self, app):
        """Test creating a new customer."""
        with app.app_context():
            customer = Customer(
                first_name="Max",
                last_name="Mustermann",
                street="Musterstraße 1",
                city="Musterstadt",
                postal_code="12345",
                notes="Test customer",
            )
            db.session.add(customer)
            db.session.commit()

            assert customer.id is not None
            assert customer.first_name == "Max"
            assert customer.last_name == "Mustermann"
            assert customer.street == "Musterstraße 1"
            assert customer.city == "Musterstadt"
            assert customer.postal_code == "12345"
            assert customer.full_name == "Max Mustermann"
            assert customer.created_at is not None
            assert customer.updated_at is not None

    def test_customer_to_dict(self, app):
        """Test customer serialization to dictionary."""
        with app.app_context():
            customer = Customer(
                first_name="Max",
                last_name="Mustermann",
                street="Teststraße 1",
                city="Teststadt",
                postal_code="12345",
                notes="Test Notes",
            )
            db.session.add(customer)
            db.session.commit()

            data = customer.to_dict()
            assert data["id"] == customer.id
            assert data["first_name"] == "Max"
            assert data["last_name"] == "Mustermann"
            assert data["street"] == "Teststraße 1"
            assert data["city"] == "Teststadt"
            assert data["postal_code"] == "12345"
            assert data["notes"] == "Test Notes"
            assert "created_at" in data
            assert "updated_at" in data

    def test_customer_without_optional_fields(self, app):
        """Test creating customer without optional fields."""
        with app.app_context():
            customer = Customer(first_name="Max", last_name="Mustermann")
            db.session.add(customer)
            db.session.commit()

            assert customer.street is None
            assert customer.city is None
            assert customer.postal_code is None
            assert customer.notes is None

    def test_pending_contact_change_defaults_to_none_and_round_trips(self, org_session):
        """Test that pending_contact_change defaults to None and round-trips correctly."""
        customer = Customer(first_name="Ada", last_name="Lovelace")
        org_session.add(customer)
        org_session.flush()
        assert customer.pending_contact_change is None

        customer.pending_contact_change = {
            "first_name": "Ada",
            "last_name": "L.",
            "street": "Main St 1",
            "city": "Berlin",
            "postal_code": "10115",
            "requested_at": "2026-08-31T12:00:00+00:00",
        }
        org_session.commit()
        org_session.refresh(customer)
        assert customer.pending_contact_change["city"] == "Berlin"


class TestWinningNumberModel:
    """Test WinningNumber model functionality."""

    def test_create_winning_number(self, app):
        """Test creating a winning number."""
        with app.app_context():
            customer = Customer(first_name="Max", last_name="Mustermann")
            db.session.add(customer)
            db.session.commit()

            winning_number = WinningNumber(
                customer_id=customer.id, number=123, year=2024
            )
            db.session.add(winning_number)
            db.session.commit()

            assert winning_number.id is not None
            assert winning_number.number == 123
            assert winning_number.year == 2024
            assert winning_number.customer_id == customer.id

    def test_winning_number_unique_constraint(self, app, unique_winning_number):
        """Test that same number cannot be assigned twice in same year."""
        with app.app_context():
            customer1 = Customer(first_name="Max", last_name="Mustermann")
            customer2 = Customer(first_name="Anna", last_name="Schmidt")
            db.session.add_all([customer1, customer2])
            db.session.commit()

            # First assignment should work
            wn1 = WinningNumber(
                customer_id=customer1.id, number=unique_winning_number, year=2024
            )
            db.session.add(wn1)
            db.session.commit()

            # Second assignment of same number in same year should fail
            wn2 = WinningNumber(
                customer_id=customer2.id, number=unique_winning_number, year=2024
            )
            db.session.add(wn2)

            with pytest.raises(IntegrityError):
                db.session.commit()

            db.session.rollback()

    def test_winning_number_different_years(self, app, unique_winning_number):
        """Test that same number can be assigned in different years."""
        with app.app_context():
            customer1 = Customer(first_name="Max", last_name="Mustermann")
            customer2 = Customer(first_name="Anna", last_name="Schmidt")
            db.session.add_all([customer1, customer2])
            db.session.commit()

            wn1 = WinningNumber(
                customer_id=customer1.id, number=unique_winning_number, year=2024
            )
            wn2 = WinningNumber(
                customer_id=customer2.id, number=unique_winning_number, year=2025
            )
            db.session.add_all([wn1, wn2])
            db.session.commit()

            assert wn1.number == wn2.number
            assert wn1.year != wn2.year

    def test_customer_winning_numbers_relationship(self, app, unique_winning_number):
        """Test relationship between customer and winning numbers."""
        with app.app_context():
            customer = Customer(first_name="Max", last_name="Mustermann")
            db.session.add(customer)
            db.session.commit()

            wn1 = WinningNumber(
                customer_id=customer.id, number=unique_winning_number, year=2024
            )
            wn2 = WinningNumber(
                customer_id=customer.id, number=unique_winning_number + 1, year=2024
            )
            wn3 = WinningNumber(
                customer_id=customer.id, number=unique_winning_number + 2, year=2025
            )
            db.session.add_all([wn1, wn2, wn3])
            db.session.commit()

            assert len(customer.winning_numbers) == 3
            numbers = [wn.number for wn in customer.winning_numbers]
            assert unique_winning_number in numbers
            assert unique_winning_number + 1 in numbers
            assert unique_winning_number + 2 in numbers

    def test_claim_secret_is_not_stored_in_plaintext(self, app):
        """The DB column holds an encrypted token, never the raw UUID string."""
        with app.app_context():
            wn = WinningNumber(customer_id=None, number=1, year=2026)
            db.session.add(wn)
            db.session.commit()

            assert wn.claim_secret_encrypted != wn.claim_secret
            assert wn.claim_secret_encrypted != str(wn.claim_secret)

    def test_claim_secret_property_round_trips(self, app):
        """The claim_secret property transparently decrypts the stored value."""
        with app.app_context():
            wn = WinningNumber(customer_id=None, number=2, year=2026)
            db.session.add(wn)
            db.session.commit()
            db.session.refresh(wn)

            from app.core.shared.utils.claim_secret_crypto import decrypt_claim_secret

            assert str(wn.claim_secret) == decrypt_claim_secret(wn.claim_secret_encrypted)

    def test_two_winning_numbers_get_different_claim_secrets(self, app):
        with app.app_context():
            wn1 = WinningNumber(customer_id=None, number=3, year=2026)
            wn2 = WinningNumber(customer_id=None, number=4, year=2026)
            db.session.add_all([wn1, wn2])
            db.session.commit()

            assert str(wn1.claim_secret) != str(wn2.claim_secret)
            assert wn1.claim_secret_lookup_hash != wn2.claim_secret_lookup_hash

    def test_lookup_hash_finds_the_right_row_by_plaintext(self, app):
        """Mirrors how claim-time lookup resolves a WinningNumber by its secret."""
        with app.app_context():
            wn = WinningNumber(customer_id=None, number=5, year=2026)
            db.session.add(wn)
            db.session.commit()
            plaintext = str(wn.claim_secret)

            from app.core.shared.utils.claim_secret_crypto import hash_claim_secret

            found = (
                WinningNumber.query.filter_by(
                    claim_secret_lookup_hash=hash_claim_secret(plaintext)
                ).first()
            )

            assert found is not None
            assert found.id == wn.id

    def test_cascade_delete(self, app, unique_winning_number):
        """Test that deleting customer also deletes winning numbers."""
        with app.app_context():
            customer = Customer(first_name="Max", last_name="Mustermann")
            db.session.add(customer)
            db.session.commit()

            wn1 = WinningNumber(
                customer_id=customer.id, number=unique_winning_number, year=2024
            )
            wn2 = WinningNumber(
                customer_id=customer.id, number=unique_winning_number + 1, year=2024
            )
            db.session.add_all([wn1, wn2])
            db.session.commit()

            customer_id = customer.id
            db.session.delete(customer)
            db.session.commit()

            # Winning numbers should be deleted
            assert WinningNumber.query.filter_by(customer_id=customer_id).count() == 0
