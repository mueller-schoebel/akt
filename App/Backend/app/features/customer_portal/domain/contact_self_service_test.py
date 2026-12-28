"""Tests for ContactSelfServiceService (Konto self-service)."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.domain.contact_self_service import (
    ContactSelfServiceService,
)
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import CustomerAccount


def _make_account(email: str) -> CustomerAccount:
    account = CustomerAccount(email=email)
    account.set_password("Str0ng!Pass9")
    return account


class TestGetContact:
    def test_returns_all_null_when_no_customer_row_exists(
        self, app, db_session, test_organization
    ):
        account = _make_account("nocustomer@example.com")
        db_session.add(account)
        db_session.commit()

        result = ContactSelfServiceService.get_contact(
            account.id, test_organization["slug"]
        )

        assert result == {
            "email": "nocustomer@example.com",
            "first_name": None,
            "last_name": None,
            "street": None,
            "city": None,
            "postal_code": None,
            "pending_contact_change": None,
        }

    def test_returns_existing_customer_fields_and_pending_change(
        self, app, db_session, test_organization, org_session
    ):
        account = _make_account("existing@example.com")
        db_session.add(account)
        db_session.commit()

        customer = Customer(
            first_name="Ada",
            last_name="Lovelace",
            portal_account_id=account.id,
            street="Old St 1",
        )
        org_session.add(customer)
        org_session.commit()

        result = ContactSelfServiceService.get_contact(
            account.id, test_organization["slug"]
        )

        assert result["first_name"] == "Ada"
        assert result["street"] == "Old St 1"
        assert result["pending_contact_change"] is None
        assert result["email"] == "existing@example.com"

    def test_unknown_org_slug_raises_not_found(self, app, db_session):
        account = _make_account("unknownorg@example.com")
        db_session.add(account)
        db_session.commit()

        from app.core.shared.exceptions import NotFoundError

        with pytest.raises(NotFoundError) as exc_info:
            ContactSelfServiceService.get_contact(account.id, "does-not-exist")

        assert exc_info.value.error_code == "organization.not_found"


class TestProposeContact:
    def test_creates_a_customer_row_with_only_the_pending_field_set(
        self, app, db_session, test_organization, org_session
    ):
        account = _make_account("brandnew@example.com")
        db_session.add(account)
        db_session.commit()

        result = ContactSelfServiceService.propose_contact(
            customer_account_id=account.id,
            org_slug=test_organization["slug"],
            first_name="Grace",
            last_name="Hopper",
            street="Navy Yard 1",
            city="Arlington",
            postal_code="22202",
        )

        assert result["first_name"] is None  # never applied directly
        assert result["last_name"] is None
        assert result["pending_contact_change"]["first_name"] == "Grace"
        assert result["pending_contact_change"]["last_name"] == "Hopper"
        assert result["pending_contact_change"]["street"] == "Navy Yard 1"
        assert result["pending_contact_change"]["city"] == "Arlington"
        assert result["pending_contact_change"]["postal_code"] == "22202"
        assert "requested_at" in result["pending_contact_change"]
        assert result["email"] == account.email

    def test_never_overwrites_live_fields_on_an_existing_customer(
        self, app, db_session, test_organization, org_session
    ):
        account = _make_account("haslive@example.com")
        db_session.add(account)
        db_session.commit()
        customer = Customer(
            first_name="Ada", last_name="Lovelace", portal_account_id=account.id, city="Berlin"
        )
        org_session.add(customer)
        org_session.commit()

        result = ContactSelfServiceService.propose_contact(
            customer_account_id=account.id,
            org_slug=test_organization["slug"],
            first_name="Ada",
            last_name="Lovelace",
            street="New St 5",
            city="Munich",
            postal_code="80331",
        )

        assert result["first_name"] == "Ada"  # unchanged
        assert result["last_name"] == "Lovelace"  # unchanged
        assert result["city"] == "Berlin"  # unchanged
        assert result["street"] is None  # unchanged (was never set live)
        assert result["pending_contact_change"]["city"] == "Munich"
        assert result["pending_contact_change"]["street"] == "New St 5"

    def test_reuses_the_same_customer_row_on_a_second_proposal(
        self, app, db_session, test_organization, org_session
    ):
        account = _make_account("second@example.com")
        db_session.add(account)
        db_session.commit()

        ContactSelfServiceService.propose_contact(
            customer_account_id=account.id,
            org_slug=test_organization["slug"],
            first_name="Grace",
            last_name="Hopper",
            street="Navy Yard 1",
            city="Arlington",
            postal_code="22202",
        )

        count_after_first = org_session.query(Customer).filter_by(
            portal_account_id=account.id
        ).count()
        assert count_after_first == 1

        result = ContactSelfServiceService.propose_contact(
            customer_account_id=account.id,
            org_slug=test_organization["slug"],
            first_name="Grace",
            last_name="Murray Hopper",
            street="Navy Yard 2",
            city="Arlington",
            postal_code="22202",
        )

        count_after_second = org_session.query(Customer).filter_by(
            portal_account_id=account.id
        ).count()
        assert count_after_second == 1
        assert result["pending_contact_change"]["last_name"] == "Murray Hopper"

    @pytest.mark.parametrize(
        "field,error_code",
        [
            ("first_name", "contact_change.first_name_required"),
            ("last_name", "contact_change.last_name_required"),
            ("street", "contact_change.street_required"),
            ("city", "contact_change.city_required"),
            ("postal_code", "contact_change.postal_code_required"),
        ],
    )
    def test_rejects_a_blank_required_field(
        self, app, db_session, test_organization, field, error_code
    ):
        account = _make_account(f"blank-{field}@example.com")
        db_session.add(account)
        db_session.commit()

        submitted = {
            "first_name": "Grace",
            "last_name": "Hopper",
            "street": "Navy Yard 1",
            "city": "Arlington",
            "postal_code": "22202",
        }
        submitted[field] = ""

        with pytest.raises(ValidationError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                **submitted,
            )
        assert exc_info.value.error_code == error_code

    def test_rejects_a_field_that_is_too_long(
        self, app, db_session, test_organization
    ):
        account = _make_account("toolong@example.com")
        db_session.add(account)
        db_session.commit()

        with pytest.raises(ValidationError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                first_name="A" * 101,
                last_name="Hopper",
                street="Navy Yard 1",
                city="Arlington",
                postal_code="22202",
            )
        assert exc_info.value.error_code == "contact_change.value_too_long"

    def test_rejects_a_last_name_over_the_db_column_width(
        self, app, db_session, test_organization
    ):
        """last_name is String(100) in the DB; the validator must match, not the old blanket 200."""
        account = _make_account("toolonglastname@example.com")
        db_session.add(account)
        db_session.commit()

        with pytest.raises(ValidationError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                first_name="Grace",
                last_name="H" * 101,
                street="Navy Yard 1",
                city="Arlington",
                postal_code="22202",
            )
        assert exc_info.value.error_code == "contact_change.value_too_long"

    def test_rejects_a_city_over_the_db_column_width(
        self, app, db_session, test_organization
    ):
        """city is String(100) in the DB; the validator must match, not the old blanket 200."""
        account = _make_account("toolongcity@example.com")
        db_session.add(account)
        db_session.commit()

        with pytest.raises(ValidationError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                first_name="Grace",
                last_name="Hopper",
                street="Navy Yard 1",
                city="A" * 101,
                postal_code="22202",
            )
        assert exc_info.value.error_code == "contact_change.value_too_long"

    def test_rejects_a_postal_code_over_the_db_column_width(
        self, app, db_session, test_organization
    ):
        """postal_code is String(20) in the DB, much narrower than the other fields."""
        account = _make_account("toolongpostal@example.com")
        db_session.add(account)
        db_session.commit()

        with pytest.raises(ValidationError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                first_name="Grace",
                last_name="Hopper",
                street="Navy Yard 1",
                city="Arlington",
                postal_code="1" * 21,
            )
        assert exc_info.value.error_code == "contact_change.value_too_long"

    def test_unknown_org_slug_raises_not_found(self, app, db_session):
        account = _make_account("unknownorgpropose@example.com")
        db_session.add(account)
        db_session.commit()

        from app.core.shared.exceptions import NotFoundError

        with pytest.raises(NotFoundError) as exc_info:
            ContactSelfServiceService.propose_contact(
                customer_account_id=account.id,
                org_slug="does-not-exist",
                first_name="Grace",
                last_name="Hopper",
                street="Navy Yard 1",
                city="Arlington",
                postal_code="22202",
            )
        assert exc_info.value.error_code == "organization.not_found"

    def test_concurrent_first_proposals_by_the_same_account_dont_500(
        self, app, test_organization
    ):
        """Two concurrent first-time proposals by the same account: both succeed, one Customer row.

        Proves the race on the unique Customer.portal_account_id index is
        caught by the begin_nested()/IntegrityError handling mirrored from
        WinningNumberClaimService.claim_winning_number: without it, the
        loser's flush would raise instead of falling back to the winner's
        row.
        """
        from app import db

        with app.app_context():
            account = _make_account("racer@example.com")
            db.session.add(account)
            db.session.commit()
            account_id = account.id

        thread_count = 2
        barrier = threading.Barrier(thread_count)

        def _call_from_thread(index):
            barrier.wait()
            with app.app_context():
                result = ContactSelfServiceService.propose_contact(
                    customer_account_id=account_id,
                    org_slug=test_organization["slug"],
                    first_name=f"Name{index}",
                    last_name="Racer",
                    street="Street 1",
                    city="City",
                    postal_code="00000",
                )
                return result

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            futures = [
                executor.submit(_call_from_thread, i) for i in range(thread_count)
            ]
            results = [future.result() for future in futures]

        assert len(results) == thread_count

        with app.app_context():
            session = get_org_session(test_organization["id"])
            count = (
                session.query(Customer)
                .filter_by(portal_account_id=account_id)
                .count()
            )
            session.close()
        assert count == 1
