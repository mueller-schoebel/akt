"""Tests for marking and logging claims made after the year's draw (#85)."""

import time
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.config.constants import LOG_EVENT_CUSTOMER_CLAIM_LATE
from app.core.config.logging import RequestContextFilter
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import LockTimeoutError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

YEAR = 2026
NUMBER = 4711
EMAIL = "late.buyer@example.com"


@pytest.fixture
def account_id(app):
    """A registered customer account."""
    with app.app_context():
        return CustomerAccountService.register(email=EMAIL, password="SecurePass123!").id


def _seed(org_id, *, draw_year=None):
    """A blank ticket of YEAR, the year's metadata and optionally a draw; returns the secret."""
    session = get_org_session(org_id)
    try:
        number = WinningNumber(customer_id=None, number=NUMBER, year=YEAR)
        session.add_all([number, YearMetadata(year=YEAR, highest_ticket_number=5000)])
        if draw_year is not None:
            session.add(DrawResult(year=draw_year))
        session.commit()
        return str(number.claim_secret)
    finally:
        session.close()


def _claim(account_id, org, secret):
    return WinningNumberClaimService.claim_winning_number(
        account_id, org["slug"], secret, expected_number=NUMBER
    )


def _stored(org_id):
    session = get_org_session(org_id)
    try:
        number = session.execute(select(WinningNumber)).scalar_one()
        return number.customer_id, number.late_claimed_at
    finally:
        session.close()


def _events(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_CUSTOMER_CLAIM_LATE]


@pytest.mark.parametrize("draw_year", [None, YEAR - 1], ids=["no_draw", "other_year_drawn"])
def test_claim_without_a_draw_in_its_year_is_not_marked(
    app, test_organization, account_id, caplog, draw_year
):
    """Only a draw of the ticket's own year makes a claim late."""
    with app.app_context(), caplog.at_level("INFO"):
        secret = _seed(test_organization["id"], draw_year=draw_year)

        assert _claim(account_id, test_organization, secret).late_claimed_at is None

        assert _stored(test_organization["id"])[1] is None
        assert _events(caplog) == []


def test_claim_after_the_draw_succeeds_and_is_marked(app, test_organization, account_id):
    """The claim stays allowed; the record keeps when it happened."""
    with app.app_context():
        secret = _seed(test_organization["id"], draw_year=YEAR)

        _claim(account_id, test_organization, secret)

        customer_id, late_claimed_at = _stored(test_organization["id"])
        assert customer_id is not None
        age = datetime.now(UTC).replace(tzinfo=None) - late_claimed_at
        assert timedelta(0) <= age < timedelta(minutes=1)


def test_late_claim_is_logged_once_without_personal_data(
    app, test_organization, account_id, caplog
):
    """Year, number and organization only: no account, customer, email, IP or secret."""
    with app.app_context(), caplog.at_level("INFO"):
        secret = _seed(test_organization["id"], draw_year=YEAR)

        _claim(account_id, test_organization, secret)

        (record,) = _events(caplog)
        assert (record.year, record.winning_number, record.org_slug) == (
            YEAR, NUMBER, test_organization["slug"],
        )
        for field in ("client_ip", "customer_id", "account_id", "principal_id"):
            assert not hasattr(record, field)
        text = repr(record.__dict__)
        assert EMAIL not in text
        assert str(account_id) not in text
        assert secret not in text


def test_late_claim_over_http_logs_no_account_id(client, test_organization, caplog):
    """The request filter adds the JWT subject to log lines; this event keeps it out."""
    base = "/api/public/customer-portal/account"
    registered = client.post(
        f"{base}/register", json={"email": EMAIL, "password": "SecurePass123!"}
    ).get_json()
    with client.application.app_context():
        secret = _seed(test_organization["id"], draw_year=YEAR)
        account = CustomerAccount.query.filter_by(email=EMAIL).one().id

    with caplog.filtering(RequestContextFilter()), caplog.at_level("INFO"):
        response = client.post(
            f"{base}/claim/{test_organization['slug']}",
            json={"claim_secret": secret, "winning_number": NUMBER},
            headers={"Authorization": f"Bearer {registered['access_token']}"},
        )

    assert (response.status_code, response.get_json()) == (200, {"number": NUMBER, "year": YEAR})
    (record,) = _events(caplog)
    assert record.request_id
    assert str(account) not in repr(record.__dict__)


def test_reclaim_after_the_draw_leaves_an_early_claim_unmarked(
    app, test_organization, account_id, caplog
):
    """Scanning an already owned ticket again after the draw is not a late claim."""
    with app.app_context(), caplog.at_level("INFO"):
        secret = _seed(test_organization["id"])
        _claim(account_id, test_organization, secret)
        session = get_org_session(test_organization["id"])
        session.add(DrawResult(year=YEAR))
        session.commit()
        session.close()

        _claim(account_id, test_organization, secret)

        assert _stored(test_organization["id"])[1] is None
        assert _events(caplog) == []


def test_reclaim_keeps_the_first_late_timestamp(app, test_organization, account_id, caplog):
    """A second scan neither moves the timestamp nor logs again."""
    with app.app_context(), caplog.at_level("INFO"):
        secret = _seed(test_organization["id"], draw_year=YEAR)
        _claim(account_id, test_organization, secret)
        first = _stored(test_organization["id"])[1]
        time.sleep(0.01)

        _claim(account_id, test_organization, secret)

        assert _stored(test_organization["id"])[1] == first
        assert len(_events(caplog)) == 1


def test_claim_during_a_running_draw_is_refused_as_retryable(
    app, test_organization, account_id, monkeypatch
):
    """The claim checks under the year lock (#1048), so it cannot slip past a running draw."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 200)
    with app.app_context():
        secret = _seed(test_organization["id"])
        draw = get_org_session(test_organization["id"])
        try:
            draw.execute(select(YearMetadata).filter_by(year=YEAR).with_for_update())
            draw.add(DrawResult(year=YEAR))
            draw.flush()

            with pytest.raises(LockTimeoutError) as exc_info:
                _claim(account_id, test_organization, secret)

            assert exc_info.value.error_code == "draw.in_progress"
            assert _stored(test_organization["id"]) == (None, None)
            session = get_org_session(test_organization["id"])
            assert session.query(Customer).count() == 0
            session.close()
            draw.commit()
        finally:
            draw.close()

        _claim(account_id, test_organization, secret)

        assert _stored(test_organization["id"])[1] is not None
