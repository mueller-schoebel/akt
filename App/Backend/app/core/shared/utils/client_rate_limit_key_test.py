"""Tests for the per-client rate-limit key."""

import pytest

from app.core.shared.utils.client_rate_limit_key import client_rate_limit_key


def _key(app, address):
    """Return the key for a request whose client address is ``address``."""
    environ = {} if address is None else {"REMOTE_ADDR": address}
    with app.test_request_context("/", environ_base=environ):
        return client_rate_limit_key()


@pytest.mark.parametrize(
    ("first", "second", "same_client"),
    [
        ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", True),
        ("2001:db8:1:2::1", "2001:db8:1:3::1", False),
        ("203.0.113.1", "203.0.113.2", False),
        ("203.0.113.1", "::ffff:203.0.113.1", True),
        ("::ffff:203.0.113.1", "::ffff:203.0.113.2", False),
    ],
)
def test_addresses_map_to_clients(app, first, second, same_client):
    """IPv6 counts per /64 network, IPv4 (also IPv4-mapped) per address."""
    assert (_key(app, first) == _key(app, second)) is same_client


@pytest.mark.parametrize("address", [None, "", "not-an-address"])
def test_key_is_never_empty(app, address):
    """Flask-Limiter skips a limit whose key is empty, so there is always a key."""
    assert _key(app, address)
