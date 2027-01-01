"""POST /api/auth/refresh has a per-client request limit."""

from app.features.membership.auth.api.refresh_rate_limit import REFRESH_RATE_LIMIT
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist

URL = "/api/auth/refresh"
LIMIT = int(REFRESH_RATE_LIMIT.split()[0])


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
    """The 429 comes before the token is read: nothing is rotated, no cookie is deleted."""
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
