"""``customer_claim.failed`` for refused winning-number claims (#1076, SD-02).

Driven through ``POST .../account/claim/<org_slug>`` so the request passes the
real WSGI stack, the JWT check and the rate limiter.
"""

from unittest import mock

import pytest

from app import limiter
from app.core.config.constants import LOG_EVENT_CUSTOMER_CLAIM_FAILED
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.domain.delivery_preference_service import (
    DeliveryPreferenceService,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer_account.domain import claim_logging

BASE = "/api/public/customer-portal/account"
CLIENT_IP = "203.0.113.77"
NUMBER = 7313
WRONG_NUMBER = 98765
UNKNOWN_SECRET = "5ec2e7aa-1076-4f00-9abc-0123456789ab"
UA_MARKER = "ClaimUaMarker4711"
USER_AGENT = f"Mozilla/5.0 (Windows NT 10.0; {UA_MARKER}) Chrome/131.0.0.0 Safari/537.36"
# The event's own fields; principal_id is deliberately absent (data minimisation, #1076 review).
EVENT_FIELDS = ("principal_type", "client_ip", "org_slug", "outcome", "error_code", "ua_family", "ua_major", "ua_os")


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Keep the shared "10 per minute" limit from tripping across these tests."""
    limiter.storage.reset()
    claim_logging.RATE_LIMIT_LOG_THROTTLE.clear()
    yield
    limiter.storage.reset()
    claim_logging.RATE_LIMIT_LOG_THROTTLE.clear()


def _account_headers(client, email="claimlog.buyer@example.com"):
    response = client.post(f"{BASE}/register", json={"email": email, "password": "SecurePass123!"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.get_json()['access_token']}", "User-Agent": USER_AGENT}


def _seed(org_id, number=NUMBER) -> str:
    session = get_org_session(org_id)
    winning_number = WinningNumber(customer_id=None, number=number, year=2026)
    session.add(winning_number)
    session.commit()
    secret = str(winning_number.claim_secret)
    session.close()
    return secret


def _claim(client, slug, headers, secret, number):
    return client.post(
        f"{BASE}/claim/{slug}",
        json={"claim_secret": secret, "winning_number": number},
        headers=headers,
        environ_base={"REMOTE_ADDR": CLIENT_IP},
    )


def _failures(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_CUSTOMER_CLAIM_FAILED]


def _assert_no_secrets(record, *secrets):
    """Check the event's own fields by value: none holds or contains a secret, the number or the raw UA."""
    assert not hasattr(record, "principal_id")
    assert record.getMessage() == "Customer claim failed"
    values = [getattr(record, field) for field in EVENT_FIELDS]
    for secret in (UA_MARKER, USER_AGENT, "SecurePass123!", "claimlog.buyer@example.com", *secrets):
        for value in values:
            assert value != secret
            if isinstance(value, str) and isinstance(secret, str):
                assert secret not in value


def test_wrong_secret_is_logged_with_ip_and_ids_only(client, test_organization, caplog):
    headers = _account_headers(client)
    with caplog.at_level("INFO"):
        response = _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)

    assert response.status_code == 404
    [record] = _failures(caplog)
    assert record.error_code == response.get_json()["error_code"] == "winning_number.claim_secret_not_found"
    assert record.principal_type == "customer_account"
    assert record.client_ip == CLIENT_IP
    assert record.org_slug == test_organization["slug"]
    assert record.outcome == "failed"
    assert (record.ua_family, record.ua_major, record.ua_os) == ("chrome", 131, "windows")
    _assert_no_secrets(record, UNKNOWN_SECRET, NUMBER)


@pytest.mark.parametrize(
    ("payload_secret", "number", "status", "error_code"),
    [
        ("seeded", WRONG_NUMBER, 400, "winning_number.claim_number_mismatch"),
        ("not-a-uuid-secret", NUMBER, 400, "winning_number.invalid_claim_secret"),
        ("seeded", 0, 400, "winning_number.number_required"),
    ],
)
def test_refused_claims_never_log_secret_or_number(
    client, test_organization, caplog, payload_secret, number, status, error_code
):
    headers = _account_headers(client)
    secret = _seed(test_organization["id"]) if payload_secret == "seeded" else payload_secret
    with caplog.at_level("INFO"):
        response = _claim(client, test_organization["slug"], headers, secret, number)

    assert (response.status_code, response.get_json()["error_code"]) == (status, error_code)
    [record] = _failures(caplog)
    assert record.error_code == error_code
    _assert_no_secrets(record, secret, NUMBER, WRONG_NUMBER)


def test_already_claimed_ticket_is_logged(client, test_organization, caplog):
    secret = _seed(test_organization["id"])
    owner = _account_headers(client, "claimlog.owner@example.com")
    assert _claim(client, test_organization["slug"], owner, secret, NUMBER).status_code == 200
    with caplog.at_level("INFO"):
        response = _claim(client, test_organization["slug"], _account_headers(client), secret, NUMBER)

    assert response.status_code == 409
    [record] = _failures(caplog)
    assert record.error_code == "winning_number.already_claimed"
    _assert_no_secrets(record, secret, NUMBER, "claimlog.owner@example.com")


@pytest.mark.parametrize(("slug", "logged"), [("no-such-org-1076", "no-such-org-1076"), ("evil%0Aslug", None)])
def test_unknown_org_logs_only_a_slug_shaped_value(client, caplog, slug, logged):
    headers = _account_headers(client)
    with caplog.at_level("INFO"):
        response = _claim(client, slug, headers, UNKNOWN_SECRET, NUMBER)

    assert response.get_json()["error_code"] == "organization.not_found"
    [record] = _failures(caplog)
    assert record.org_slug == logged


def test_successful_claim_logs_no_failure(client, test_organization, caplog):
    secret = _seed(test_organization["id"])
    with caplog.at_level("INFO"):
        response = _claim(client, test_organization["slug"], _account_headers(client), secret, NUMBER)

    assert response.status_code == 200
    assert _failures(caplog) == []


def test_rate_limit_hit_is_logged_and_keeps_the_default_429(client, test_organization, caplog):
    headers = _account_headers(client)
    for _ in range(10):
        _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)
    caplog.clear()
    with caplog.at_level("INFO"):
        response = _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)

    assert response.status_code == 429
    assert response.get_json()["error_code"] == "http_429"
    [record] = _failures(caplog)
    assert record.error_code == "http_429"
    assert record.client_ip == CLIENT_IP
    _assert_no_secrets(record, UNKNOWN_SECRET, NUMBER)


def test_untrusted_forwarded_header_does_not_become_client_ip(client, test_organization, caplog):
    headers = {**_account_headers(client), "X-Forwarded-For": "1.2.3.4"}
    with caplog.at_level("INFO"):
        _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)

    [record] = _failures(caplog)
    assert record.client_ip == CLIENT_IP


def test_logging_failure_does_not_change_the_response(client, test_organization, caplog):
    headers = _account_headers(client)
    with (
        mock.patch.object(claim_logging, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)

    assert response.status_code == 404
    assert response.get_json()["error_code"] == "winning_number.claim_secret_not_found"
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_CUSTOMER_CLAIM_FAILED for r in caplog.records)


def test_rate_limit_breaches_log_once_per_ip_and_minute(client, test_organization, caplog):
    """#1076 review: the attacker controls the volume, so a burst over the limit writes one line."""
    headers = _account_headers(client)
    for _ in range(10):
        _claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER)
    caplog.clear()
    with caplog.at_level("INFO"):
        responses = [_claim(client, test_organization["slug"], headers, UNKNOWN_SECRET, NUMBER) for _ in range(5)]

    assert {r.status_code for r in responses} == {429}
    assert {r.get_json()["error_code"] for r in responses} == {"http_429"}
    assert [r.error_code for r in _failures(caplog)] == ["http_429"]


def test_failing_preference_after_a_successful_claim_is_not_a_failed_claim(client, test_organization, caplog):
    """#1076 review: set_preference runs outside the logged block; the response is the same as before."""
    secret = _seed(test_organization["id"])
    headers = _account_headers(client)
    refused = ValidationError("preference refused", error_code="delivery.preference_invalid")
    with (
        mock.patch.object(DeliveryPreferenceService, "validate"),
        mock.patch.object(DeliveryPreferenceService, "set_preference", side_effect=refused),
        caplog.at_level("INFO"),
    ):
        response = client.post(
            f"{BASE}/claim/{test_organization['slug']}",
            json={"claim_secret": secret, "winning_number": NUMBER, "preferred_delivery_method": "pickup"},
            headers=headers,
            environ_base={"REMOTE_ADDR": CLIENT_IP},
        )

    assert (response.status_code, response.get_json()["error_code"]) == (400, "delivery.preference_invalid")
    assert _failures(caplog) == []


@pytest.mark.parametrize("payload", [{"winning_number": NUMBER}, {"claim_secret": 12345, "winning_number": NUMBER}])
def test_schema_refused_body_logs_no_event(client, test_organization, caplog, payload):
    """Documented gap (SD-02): flask-restx validate=True answers 400 before the handler runs."""
    headers = _account_headers(client)
    with caplog.at_level("INFO"):
        response = client.post(f"{BASE}/claim/{test_organization['slug']}", json=payload, headers=headers)

    assert response.status_code == 400
    assert _failures(caplog) == []
