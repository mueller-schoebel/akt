"""Tests for the read-only preview of new retention periods."""

from datetime import UTC, date, datetime

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain import retention_preview
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_policy import (
    platform_defaults,
)
from app.features.membership.organization.domain.retention_preview import (
    ShortenedPeriod,
    next_run_date,
    preview_defaults,
    preview_overrides,
)

TODAY = date(2027, 6, 1)
# 17 months before TODAY: kept by the built-in defaults (36/72), due after 12 months.
LAST_CHANGE = datetime(2026, 1, 1, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def org_id(app, test_organization):
    """The test organization with one customer and one donor, inside an app context."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        session.add(Customer(first_name="Erika", last_name="Muster", updated_at=LAST_CHANGE))
        session.add(Donator(name="Spender", updated_at=LAST_CHANGE))
        session.commit()
        session.close()
        yield test_organization["id"]


def _set(org_id, **fields):
    """Set columns on the organization."""
    org = db.session.get(Organization, org_id)
    for key, value in fields.items():
        setattr(org, key, value)
    db.session.commit()


def _unreadable(_organization_id):
    """Stand-in for ``get_org_session`` that fails."""
    raise RuntimeError("boom")


class TestNextRunDate:
    """The preview looks at the next run, not at today."""

    def test_is_tomorrow(self):
        """On New Year's Eve the next run already sees the new year."""
        assert next_run_date(datetime(2026, 12, 31, 12, tzinfo=UTC)) == date(2027, 1, 1)

    def test_year_boundary_is_counted(self, org_id, monkeypatch):
        """A season whose period ends tonight is due, although it is not due today."""
        session = get_org_session(org_id)
        customer = session.query(Customer).one()
        customer.updated_at = datetime(2025, 12, 31, tzinfo=UTC).replace(tzinfo=None)
        session.commit()
        session.close()
        assert preview_overrides(org_id, 12, None, today=date(2026, 12, 31)).customers == 0

        monkeypatch.setattr(retention_preview, "next_run_date", lambda: date(2027, 1, 1))
        assert preview_overrides(org_id, 12, None).customers == 1
        assert preview_defaults(12, 72).customers == 1


class TestPreviewOverrides:
    """Effect of new values for one organization."""

    def test_counts_people_due_under_the_new_periods(self, org_id):
        """A shorter customer period covers the customer, the donor stays."""
        result = preview_overrides(org_id, 12, None, today=TODAY)
        assert (result.shortened, result.customers, result.donators) == (True, 1, 0)
        assert result.periods == [ShortenedPeriod("customers", 36, 12)]

    def test_unchanged_periods_are_not_shortened(self, org_id):
        """Choosing the default's own value explicitly changes nothing."""
        result = preview_overrides(org_id, 36, 72, today=TODAY)
        assert (result.shortened, result.customers, result.donators) == (False, 0, 0)

    def test_reset_to_a_shorter_default_is_shortened(self, org_id):
        """Leaving a longer own period for the default is a shortening."""
        _set(org_id, customer_retention_months=60)
        assert preview_overrides(org_id, None, None, today=TODAY).shortened

    def test_tells_how_many_are_additionally_due(self, org_id):
        """People who are due under the old period already are not additional."""
        _set(org_id, customer_retention_months=13)
        result = preview_overrides(org_id, 12, 12, today=TODAY)
        assert (result.customers, result.additional_customers) == (1, 0)
        assert (result.donators, result.additional_donators) == (1, 1)
        assert result.periods == [
            ShortenedPeriod("customers", 13, 12),
            ShortenedPeriod("donors", 72, 12),
        ]

    def test_counts_nothing_if_no_period_is_shortened(self, org_id, monkeypatch):
        """Without a shorter period the organization's data is not even read."""
        _set(org_id, customer_retention_months=12)
        monkeypatch.setattr(retention_preview, "get_org_session", _unreadable)
        result = preview_overrides(org_id, 13, 0, today=TODAY)
        assert (result.shortened, result.customers) == (False, 0)

    def test_demo_organization_has_nobody_due(self, org_id):
        """The daily run skips demo organizations."""
        _set(org_id, is_demo=True)
        result = preview_overrides(org_id, 12, 12, today=TODAY)
        assert (result.shortened, result.customers, result.donators) == (True, 0, 0)

    def test_changes_nothing(self, org_id):
        """Neither the stored periods nor the people change."""
        preview_overrides(org_id, 12, 12, today=TODAY)

        db.session.expire_all()
        org = db.session.get(Organization, org_id)
        assert (org.customer_retention_months, org.donor_retention_months) == (None, None)
        session = get_org_session(org_id)
        assert session.query(Customer).one().first_name == "Erika"
        assert session.query(Donator).one().name == "Spender"
        session.close()


class TestPreviewDefaults:
    """Effect of new platform defaults across organizations."""

    def test_counts_organizations_and_people(self, org_id):
        """Organizations without own periods follow the new defaults."""
        result = preview_defaults(12, 12, today=TODAY)
        assert result.shortened
        assert (result.organizations, result.customers, result.donators) == (1, 1, 1)
        assert result.organizations_unchecked == 0
        assert (result.additional_customers, result.additional_donators) == (1, 1)
        assert result.periods == [
            ShortenedPeriod("customers", 36, 12),
            ShortenedPeriod("donors", 72, 12),
        ]

    def test_own_period_is_not_affected_per_field(self, org_id):
        """An own customer period shields the customers, not the donors."""
        _set(org_id, customer_retention_months=12)
        result = preview_defaults(12, 12, today=TODAY)
        assert (result.organizations, result.customers, result.donators) == (1, 0, 1)

    def test_longer_default_is_not_shortened(self, org_id, monkeypatch):
        """Never (0) is longer than any period; then no organization is read."""
        monkeypatch.setattr(retention_preview, "get_org_session", _unreadable)
        result = preview_defaults(0, 84, today=TODAY)
        assert (result.shortened, result.organizations_unchecked) == (False, 0)

    def test_skips_demo_and_deleted_organizations(self, org_id):
        """The same organizations as in the daily run are counted."""
        _set(org_id, is_demo=True)
        assert preview_defaults(12, 12, today=TODAY).organizations == 0
        _set(org_id, is_demo=False, deleted_at=datetime.now(UTC).replace(tzinfo=None))
        assert preview_defaults(12, 12, today=TODAY).organizations == 0

    def test_reports_organizations_that_cannot_be_checked(self, org_id, monkeypatch):
        """A failing organization is reported and does not stop the others."""
        db.session.add(Organization(name="Kaputt", slug="kaputt"))
        db.session.commit()
        broken = Organization.query.filter_by(slug="kaputt").one().id
        original = retention_preview.get_org_session

        def session_for(organization_id):
            if organization_id == broken:
                raise RuntimeError("boom")
            return original(organization_id)

        monkeypatch.setattr(retention_preview, "get_org_session", session_for)
        result = preview_defaults(12, 12, today=TODAY)
        assert (result.organizations, result.organizations_unchecked) == (1, 1)

    def test_changes_nothing(self, org_id):
        """Neither the defaults nor the people change."""
        preview_defaults(12, 12, today=TODAY)

        db.session.expire_all()
        assert platform_defaults() == (36, 72)
        assert AppSetting.query.count() == 0
        session = get_org_session(org_id)
        assert session.query(Customer).one().first_name == "Erika"
        session.close()
