"""Tests for DeliveryPreferenceService (HAP-44)."""

from datetime import date

import pytest

from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.customer_portal.domain.delivery_preference_service import (
    DeliveryPreferenceService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


def _seed(session, account_id, year=2026, statuses=("offen", "problem")):
    session.add_all(
        [
            DeliveryMethod(year=year, name="Versand", is_default=True),
            DeliveryMethod(year=year, name="Abholung", is_default=True),
        ]
    )
    customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
    donator = Donator(name="Bäckerei Müller")
    session.add_all([customer, donator])
    session.flush()
    item = Item(name="Adventskranz", quantity=5, donator_id=donator.id, year=year, unit_price=25)
    draw_result = DrawResult(year=year)
    session.add_all([item, draw_result])
    session.flush()
    ids = []
    for offset, status in enumerate(statuses):
        number = 10 + offset
        session.add(WinningNumber(customer_id=customer.id, number=number, year=year))
        assignment = DrawAssignment(
            draw_result_id=draw_result.id,
            item_id=item.id,
            draw_date=date(year, 12, 1 + offset),
            winning_number=number,
            status=status,
        )
        session.add(assignment)
        session.flush()
        ids.append(assignment.id)
    session.commit()
    return ids


class TestGetPreference:
    """Test cases for DeliveryPreferenceService.get_preference."""

    def test_unlinked_account_gets_null_preference_and_options(
        self, app, test_organization, org_session
    ):
        """An account with no Customer row still sees the org's options."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )
            org_session.add(DeliveryMethod(year=2026, name="Versand", is_default=True))
            org_session.commit()

            result = DeliveryPreferenceService.get_preference(
                account.id, test_organization["slug"]
            )

            assert result == {
                "preferred_delivery_method": None,
                "available_methods": ["Versand"],
            }


class TestSetPreference:
    """Test cases for DeliveryPreferenceService.set_preference."""

    def test_sets_preference_and_applies_only_to_open_assignments(
        self, app, test_organization, org_session
    ):
        """"offen" assignments switch; a "problem" one keeps its method."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )
            open_id, problem_id = _seed(org_session, account.id)

            result = DeliveryPreferenceService.set_preference(
                account.id, test_organization["slug"], "Abholung"
            )

            assert result["preferred_delivery_method"] == "Abholung"
            assert result["applied_count"] == 1
            org_session.expire_all()
            assert org_session.get(DrawAssignment, open_id).delivery_method == "Abholung"
            assert org_session.get(DrawAssignment, problem_id).delivery_method == "Versand"

    def test_rejects_unconfigured_method(self, app, test_organization, org_session):
        """A name that isn't a configured DeliveryMethod is rejected."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )
            _seed(org_session, account.id)

            with pytest.raises(ValidationError) as exc_info:
                DeliveryPreferenceService.set_preference(
                    account.id, test_organization["slug"], "Brieftaube"
                )

            assert exc_info.value.error_code == "draw_assignment.delivery_method_invalid"

    def test_rejects_account_without_customer(self, app, test_organization):
        """An account that never claimed a number in this org can't set a preference."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )

            with pytest.raises(NotFoundError) as exc_info:
                DeliveryPreferenceService.set_preference(
                    account.id, test_organization["slug"], "Versand"
                )

            assert exc_info.value.error_code == "customer.not_linked"

    def test_org_without_configured_methods_falls_back_to_defaults(
        self, app, test_organization, org_session
    ):
        """No DeliveryMethod rows at all: Versand/Abholung are offered and accepted."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )
            org_session.add(
                Customer(first_name="Erika", last_name="Muster", portal_account_id=account.id)
            )
            org_session.commit()

            before = DeliveryPreferenceService.get_preference(
                account.id, test_organization["slug"]
            )
            result = DeliveryPreferenceService.set_preference(
                account.id, test_organization["slug"], "Abholung"
            )

            assert before["available_methods"] == ["Versand", "Abholung"]
            assert result["preferred_delivery_method"] == "Abholung"
            assert org_session.query(DeliveryMethod).count() == 0  # nothing persisted

    def test_leaves_superseded_assignments_untouched(
        self, app, test_organization, org_session
    ):
        """Open assignments of a superseded draw keep their method."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="pref@example.com", password="SecurePass123!"
            )
            (old_id,) = _seed(org_session, account.id, statuses=("offen",))
            mark_superseded(org_session, 2026)
            org_session.commit()

            result = DeliveryPreferenceService.set_preference(
                account.id, test_organization["slug"], "Abholung"
            )

            assert result["applied_count"] == 0
            org_session.expire_all()
            assert org_session.get(DrawAssignment, old_id).delivery_method == "Versand"
