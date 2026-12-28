"""Tests for trusted-proxy client-IP resolution and the demo env switches (AT-152 hardening)."""

import pytest
from werkzeug.test import Client
from werkzeug.wrappers import Response

from app.core.config.demo_settings import _env_bool
from app.core.shared.utils.trusted_proxy import TrustedProxyFix, parse_trusted_proxies


def _echo_remote_addr(environ, start_response):
    """Minimal WSGI app: answers with the REMOTE_ADDR the app would see."""
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [environ["REMOTE_ADDR"].encode()]


def _client(trusted: str) -> Client:
    return Client(TrustedProxyFix(_echo_remote_addr, trusted), Response)


class TestParseTrustedProxies:
    """The TRUSTED_PROXIES value is parsed strictly."""

    def test_empty_trusts_nobody(self):
        assert parse_trusted_proxies("") == []
        assert parse_trusted_proxies("   ") == []

    def test_accepts_single_addresses_and_networks(self):
        networks = parse_trusted_proxies("172.20.0.5, 10.0.0.0/8")

        assert [str(n) for n in networks] == ["172.20.0.5/32", "10.0.0.0/8"]

    @pytest.mark.parametrize("raw", ["0.0.0.0/0", "::/0", "10.0.0.5, 0.0.0.0/0", "0.0.0.0/0.0.0.0"])
    def test_trust_everybody_network_is_rejected(self, raw):
        """A /0 network would trust X-Forwarded-For from any peer, the hole F-10 (#1013) closed."""
        with pytest.raises(ValueError, match="prefix length 0"):
            parse_trusted_proxies(raw)

    def test_invalid_entry_fails_loudly(self):
        """A typo must not silently trust nobody (or everybody)."""
        with pytest.raises(ValueError):
            parse_trusted_proxies("not-an-ip")


class TestTrustedProxyFix:
    """X-Forwarded-For is honoured only from a trusted peer."""

    def test_trusted_peer_gets_the_forwarded_client(self):
        response = _client("10.0.0.5").get(
            "/", environ_base={"REMOTE_ADDR": "10.0.0.5"}, headers={"X-Forwarded-For": "203.0.113.9"}
        )

        assert response.data == b"203.0.113.9"

    def test_trusted_peer_uses_the_address_its_proxy_appended(self):
        """Caddy appends the real client to any client-supplied header, so the rightmost entry wins."""
        response = _client("10.0.0.5").get(
            "/",
            environ_base={"REMOTE_ADDR": "10.0.0.5"},
            headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.9"},
        )

        assert response.data == b"203.0.113.9"

    def test_untrusted_peer_cannot_spoof_its_address(self):
        response = _client("10.0.0.5").get(
            "/", environ_base={"REMOTE_ADDR": "198.51.100.1"}, headers={"X-Forwarded-For": "203.0.113.9"}
        )

        assert response.data == b"198.51.100.1"

    def test_network_entry_matches_peers_inside_it(self):
        response = _client("172.16.0.0/12").get(
            "/", environ_base={"REMOTE_ADDR": "172.20.5.9"}, headers={"X-Forwarded-For": "203.0.113.9"}
        )

        assert response.data == b"203.0.113.9"

    def test_no_trust_configured_ignores_forwarded_header(self):
        response = _client("").get(
            "/", environ_base={"REMOTE_ADDR": "10.0.0.5"}, headers={"X-Forwarded-For": "203.0.113.9"}
        )

        assert response.data == b"10.0.0.5"

    def test_edge_subnet_trusts_caddy_but_not_a_peer_outside_it(self):
        """Production value: the private edge subnet (Caddy 172.31.250.10), nothing else."""
        client = _client("172.31.250.0/28")
        forwarded = {"X-Forwarded-For": "203.0.113.9"}

        via_caddy = client.get("/", environ_base={"REMOTE_ADDR": "172.31.250.10"}, headers=forwarded)
        via_proxy_net = client.get("/", environ_base={"REMOTE_ADDR": "172.18.0.7"}, headers=forwarded)

        assert via_caddy.data == b"203.0.113.9"
        assert via_proxy_net.data == b"172.18.0.7"


class TestBuildProxyMiddleware:
    """Environment-dependent proxy middleware: production needs TRUSTED_PROXIES."""

    class _Logger:
        def __init__(self):
            self.warnings = []

        def warning(self, message, extra=None):
            self.warnings.append((message, extra))

    def _build(self, raw, production):
        from app.core.shared.utils.trusted_proxy import build_proxy_middleware

        logger = self._Logger()
        return build_proxy_middleware(_echo_remote_addr, raw, production=production, logger=logger), logger

    def test_unset_in_production_refuses_to_start(self):
        """F-10 (#1013): fail closed instead of trusting X-Forwarded-For from any peer."""
        with pytest.raises(ValueError, match="TRUSTED_PROXIES"):
            self._build(None, production=True)

    def test_explicit_empty_in_production_trusts_nobody_and_warns(self):
        middleware, logger = self._build("", production=True)

        assert isinstance(middleware, TrustedProxyFix)
        assert middleware.networks == []
        assert logger.warnings and logger.warnings[0][1]["outcome"] == "trust_nobody"

    def test_configured_value_in_production_does_not_warn(self):
        middleware, logger = self._build("172.31.250.0/28", production=True)

        assert isinstance(middleware, TrustedProxyFix)
        assert logger.warnings == []

    def test_unset_outside_production_trusts_nobody_silently(self):
        middleware, logger = self._build(None, production=False)

        assert isinstance(middleware, TrustedProxyFix)
        assert middleware.networks == []
        assert logger.warnings == []


class TestDemoEnvSwitch:
    """DEMO_ENABLED parses as a boolean and defaults to off."""

    @pytest.mark.parametrize("raw", ["1", "true", "TRUE", "yes", "on"])
    def test_truthy_values(self, monkeypatch, raw):
        monkeypatch.setenv("DEMO_ENABLED_TEST_FLAG", raw)

        assert _env_bool("DEMO_ENABLED_TEST_FLAG", default=False) is True

    @pytest.mark.parametrize("raw", ["0", "false", "no", "off", "anything-else"])
    def test_falsy_values(self, monkeypatch, raw):
        monkeypatch.setenv("DEMO_ENABLED_TEST_FLAG", raw)

        assert _env_bool("DEMO_ENABLED_TEST_FLAG", default=True) is False

    def test_unset_or_empty_uses_default(self, monkeypatch):
        monkeypatch.delenv("DEMO_ENABLED_TEST_FLAG", raising=False)
        assert _env_bool("DEMO_ENABLED_TEST_FLAG", default=False) is False
        monkeypatch.setenv("DEMO_ENABLED_TEST_FLAG", "  ")
        assert _env_bool("DEMO_ENABLED_TEST_FLAG", default=True) is True
