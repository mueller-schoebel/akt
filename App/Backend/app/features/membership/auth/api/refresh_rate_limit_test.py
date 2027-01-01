"""POST /api/auth/refresh has a per-client request limit."""

import logging

import pytest

from app.features.membership.auth.api import refresh_rate_limit
from app.features.membership.auth.api.refresh_rate_limit import REFRESH_RATE_LIMIT
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist

URL = "/api/auth/refresh"
LIMIT = int(REFRESH_RATE_LIMIT.split()[0])
EVENT = "jwt.refresh_rate_limited"


@pytest.fixture(autouse=True)
def _reset_log_throttle():
    refresh_rate_limit.LOG_THROTTLE.clear()
    yield
    refresh_rate_limit.LOG_THROTTLE.clear()


def _events(caplog):
    return [record for record in caplog.records if getattr(record, "event", None) == EVENT]


def _login(client, org):
    response = client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "TestPass123!", "org_slug": org["slug"]},
    )
    assert response.status_code == 200


def _refresh(client, address="198.51.100.1"):
    csrf = client.get_cookie("csrf_refresh_token", path="/")
    headers = {"X-CSRF-TOKEN": csrf.value} if csrf else {}
    return client.post(URL, headers=headers, environ_base={"REMOTE_ADDR": address})


def _use_up_limit(client, address="198.51.100.1"):
    """Spend the budget with cheap requests that carry no cookie."""
    statuses = {_refresh(client, address).status_code for _ in range(LIMIT)}
    assert statuses == {401}


def test_request_over_the_limit_gets_429_with_error_code(app):
    client = app.test_client()
    _use_up_limit(client)
    response = _refresh(client)
    assert response.status_code == 429
    assert response.get_json()["error_code"] == "auth.rate_limited"


def test_valid_session_survives_a_limited_request(app, test_user, test_organization):
    """The 429 comes before the refresh token is checked: nothing is rotated, no cookie is deleted."""
    client = app.test_client()
    _login(client, test_organization)
    _use_up_limit(app.test_client())
    rows_before = TokenBlacklist.query.count()

    limited = _refresh(client)

    assert limited.status_code == 429
    assert limited.headers.getlist("Set-Cookie") == []
    assert TokenBlacklist.query.count() == rows_before
    assert _refresh(client, address="198.51.100.2").status_code == 200


def test_ipv6_addresses_of_one_network_share_the_limit(app):
    client = app.test_client()
    _use_up_limit(client, address="2001:db8:0:1::1")
    assert _refresh(client, address="2001:db8:0:1::2").status_code == 429
    assert _refresh(client, address="2001:db8:0:2::1").status_code == 401


def test_ordinary_use_stays_below_the_limit(app, test_user, test_organization):
    client = app.test_client()
    _login(client, test_organization)
    assert [_refresh(client).status_code for _ in range(10)] == [200] * 10


def test_first_refused_request_per_client_is_logged(app, caplog):
    client = app.test_client()
    with caplog.at_level(logging.INFO):
        _use_up_limit(client, address="198.51.100.1")
        assert _events(caplog) == []
        assert [_refresh(client, "198.51.100.1").status_code for _ in range(3)] == [429] * 3
        _use_up_limit(client, address="198.51.100.2")
        assert _refresh(client, "198.51.100.2").status_code == 429

    events = _events(caplog)
    assert [event.client_ip for event in events] == ["198.51.100.1", "198.51.100.2"]
    assert {(event.levelname, event.error_code) for event in events} == {("WARNING", "auth.rate_limited")}


def test_addresses_of_one_ipv6_network_are_logged_once(app, caplog):
    client = app.test_client()
    with caplog.at_level(logging.INFO):
        _use_up_limit(client, address="2001:db8:0:1::1")
        for host in (2, 3, 4):
            assert _refresh(client, f"2001:db8:0:1::{host}").status_code == 429
    assert [event.client_ip for event in _events(caplog)] == ["2001:db8:0:1::2"]


def test_failing_log_keeps_the_429(app, monkeypatch):
    def broken_throttle(_key):
        raise RuntimeError("log broken")

    client = app.test_client()
    _use_up_limit(client)
    monkeypatch.setattr(refresh_rate_limit.LOG_THROTTLE, "allow", broken_throttle)
    response = _refresh(client)
    assert response.status_code == 429
    assert response.get_json()["error_code"] == "auth.rate_limited"
