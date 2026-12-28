"""Tests for CrossOrgAssignmentService."""

from datetime import date

from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.customer_portal.domain.cross_org_assignment_service import (
    CrossOrgAssignmentService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


def _create_second_org(app, name="Second Org", slug="second-org"):
    """Create and provision a second org's schema, for cross-org tests.

    Mirrors the `test_organization` fixture's setup exactly, since only
    one such fixture can be injected per test — cross-org tests need a
    second, independently-schema'd organization alongside it.
    """
    with app.app_context():
        org = Organization(name=name, slug=slug, pwa_enabled=True)
        db.session.add(org)
        db.session.commit()
        apply_org_migrations(org.id)
        return {"id": org.id, "name": org.name, "slug": org.slug}


def _drop_second_org(app, org_data):
    """Tear down a second org created by `_create_second_org`."""
    with app.app_context():
        schema_name = f"org_{str(org_data['id']).replace('-', '_')}"
        engine = get_org_engine(org_data["id"])
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(org_data["id"])


def _seed_assignment(org_id, year=2026, number=7, status="offen", customer=None):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()

    if customer is None:
        customer = Customer(first_name="Erika", last_name="Muster")
        session.add(customer)
        session.flush()
    else:
        customer = session.merge(customer)

    wn = WinningNumber(customer_id=customer.id, number=number, year=year)
    session.add(wn)
    session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=number,
        status=status,
    )
    session.add(assignment)
    if not session.query(DeliveryMethod).filter_by(year=year).first():
        session.add_all(
            [
                DeliveryMethod(year=year, name="Versand", is_default=True),
                DeliveryMethod(year=year, name="Abholung", is_default=True),
            ]
        )
    session.commit()
    assignment_id = assignment.id
    customer_id = customer.id
    session.close()
    return assignment_id, customer_id


class TestListMyAssignmentsAcrossOrgs:
    """Test cases for CrossOrgAssignmentService.list_my_assignments_across_orgs (HAP-45)."""

    def test_returns_no_entries_when_account_has_no_links(self, app, test_organization):
        """An account that has never claimed anywhere gets an empty list, not an error."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            assignments = CrossOrgAssignmentService.list_my_assignments_across_orgs(
                account.id
            )

            assert assignments == []

    def test_aggregates_assignments_from_every_linked_org(self, app, test_organization):
        """A link + a linked Customer in each org surfaces both orgs' assignments, each labeled.

        Uses a `Customer` with `portal_account_id` set directly (rather
        than going through the real claim flow) in each of two orgs, plus
        the `CustomerAccountOrgLink` rows the claim flow would have
        created — `claim_service_test.py`'s `TestCustomerAccountOrgLink`
        separately proves the real claim flow populates those links
        correctly.
        """
        second_org = _create_second_org(app)
        try:
            with app.app_context():
                account = CustomerAccountService.register(
                    email="buyer@example.com", password="SecurePass123!"
                )

                session_a = get_org_session(test_organization["id"])
                customer_a = Customer(
                    first_name="Erika", last_name="Muster", portal_account_id=account.id
                )
                session_a.add(customer_a)
                session_a.commit()
                session_a.close()
                _seed_assignment(test_organization["id"], number=7, customer=customer_a)

                session_b = get_org_session(second_org["id"])
                customer_b = Customer(
                    first_name="Erika", last_name="Muster", portal_account_id=account.id
                )
                session_b.add(customer_b)
                session_b.commit()
                session_b.close()
                _seed_assignment(second_org["id"], number=9, customer=customer_b)

                db.session.add_all(
                    [
                        CustomerAccountOrgLink(
                            customer_account_id=account.id,
                            organization_id=test_organization["id"],
                        ),
                        CustomerAccountOrgLink(
                            customer_account_id=account.id,
                            organization_id=second_org["id"],
                        ),
                    ]
                )
                db.session.commit()

                assignments = CrossOrgAssignmentService.list_my_assignments_across_orgs(
                    account.id
                )

                orgs_seen = {a["organization_slug"] for a in assignments}
                assert orgs_seen == {test_organization["slug"], second_org["slug"]}
                assert len(assignments) == 2
        finally:
            _drop_second_org(app, second_org)

    def test_skips_orgs_with_no_claims_for_this_account(self, app, test_organization):
        """A link only exists per-org after a claim — an org with none contributes nothing."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            assignments = CrossOrgAssignmentService.list_my_assignments_across_orgs(
                account.id
            )

            assert assignments == []

    def test_skips_a_pwa_disabled_org_instead_of_erroring_the_whole_list(
        self, app, test_organization
    ):
        """One linked org having its PWA disabled must not 500 the whole cross-org list."""
        second_org = _create_second_org(app, name="Disabled Org", slug="disabled-org")
        with app.app_context():
            Organization.query.filter_by(id=second_org["id"]).update({"pwa_enabled": False})
            db.session.commit()
        try:
            with app.app_context():
                account = CustomerAccountService.register(
                    email="buyer2@example.com", password="SecurePass123!"
                )

                session_a = get_org_session(test_organization["id"])
                customer_a = Customer(
                    first_name="Erika", last_name="Muster", portal_account_id=account.id
                )
                session_a.add(customer_a)
                session_a.commit()
                session_a.close()
                _seed_assignment(test_organization["id"], number=7, customer=customer_a)

                db.session.add_all(
                    [
                        CustomerAccountOrgLink(
                            customer_account_id=account.id,
                            organization_id=test_organization["id"],
                        ),
                        CustomerAccountOrgLink(
                            customer_account_id=account.id,
                            organization_id=second_org["id"],
                        ),
                    ]
                )
                db.session.commit()

                assignments = CrossOrgAssignmentService.list_my_assignments_across_orgs(
                    account.id
                )

                assert {a["organization_slug"] for a in assignments} == {
                    test_organization["slug"]
                }
        finally:
            _drop_second_org(app, second_org)


class TestListMyOrganizations:
    """Test cases for CrossOrgAssignmentService.list_my_organizations."""

    def test_lists_linked_orgs_with_claim_counts(self, app, test_organization):
        second_org = _create_second_org(app)
        try:
            with app.app_context():
                account = CustomerAccountService.register(
                    email="switcher@example.com", password="SecurePass123!"
                )
                account_id = account.id

                assignment_id, customer_id = _seed_assignment(test_organization["id"])
                db.session.add(
                    CustomerAccountOrgLink(
                        customer_account_id=account_id,
                        organization_id=test_organization["id"],
                    )
                )
                db.session.add(
                    CustomerAccountOrgLink(
                        customer_account_id=account_id,
                        organization_id=second_org["id"],
                    )
                )
                db.session.commit()

                session = get_org_session(test_organization["id"])
                customer = session.get(Customer, customer_id)
                customer.portal_account_id = account_id
                session.commit()
                session.close()

                results = CrossOrgAssignmentService.list_my_organizations(account_id)

                assert len(results) == 2
                by_slug = {r["slug"]: r for r in results}
                assert by_slug[test_organization["slug"]]["name"] == test_organization["name"]
                assert by_slug[test_organization["slug"]]["claim_count"] == 1
                assert by_slug[second_org["slug"]]["claim_count"] == 0
        finally:
            _drop_second_org(app, second_org)

    def test_returns_empty_list_for_an_account_with_no_links(self, app):
        with app.app_context():
            account = CustomerAccountService.register(
                email="lonely@example.com", password="SecurePass123!"
            )
            results = CrossOrgAssignmentService.list_my_organizations(account.id)
            assert results == []

    def test_skips_a_pwa_disabled_org_instead_of_erroring_the_whole_switcher(
        self, app, test_organization
    ):
        """One linked org having its PWA disabled must not 500 the whole org-switcher list."""
        second_org = _create_second_org(app, name="Disabled Org 2", slug="disabled-org-2")
        with app.app_context():
            Organization.query.filter_by(id=second_org["id"]).update({"pwa_enabled": False})
            db.session.commit()
        try:
            with app.app_context():
                account = CustomerAccountService.register(
                    email="switcher2@example.com", password="SecurePass123!"
                )
                account_id = account.id

                assignment_id, customer_id = _seed_assignment(test_organization["id"])
                db.session.add_all(
                    [
                        CustomerAccountOrgLink(
                            customer_account_id=account_id,
                            organization_id=test_organization["id"],
                        ),
                        CustomerAccountOrgLink(
                            customer_account_id=account_id,
                            organization_id=second_org["id"],
                        ),
                    ]
                )
                db.session.commit()

                session = get_org_session(test_organization["id"])
                customer = session.get(Customer, customer_id)
                customer.portal_account_id = account_id
                session.commit()
                session.close()

                results = CrossOrgAssignmentService.list_my_organizations(account_id)

                assert {r["slug"] for r in results} == {test_organization["slug"]}
        finally:
            _drop_second_org(app, second_org)
