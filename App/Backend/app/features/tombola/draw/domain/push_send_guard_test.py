"""Tests for push_send_guard (#993, audit F-4 send-time defence in depth)."""

import socket
import threading

import pytest

from app.features.tombola.draw.domain import push_send_guard
from app.features.tombola.draw.domain.push_send_guard import (
    HostCheck,
    NoRedirectSession,
    check_push_host,
    is_public_ip,
)


@pytest.fixture(autouse=True)
def _fresh_cache():
    push_send_guard.clear_host_cache()
    yield
    push_send_guard.clear_host_cache()


def _fake_getaddrinfo(*addresses):
    calls = []

    def fake(host, port, *args, **kwargs):
        calls.append(host)
        return [
            (socket.AF_INET6 if ":" in a else socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port))
            for a in addresses
        ]

    fake.calls = calls
    return fake


class TestIsPublicIp:
    """Address classification."""

    @pytest.mark.parametrize("address", ["142.250.185.106", "2a00:1450:4001:82b::200a", "::ffff:142.250.185.106", "64:ff9b::8efa:b96a"])
    def test_public(self, address):
        """Global unicast addresses (also when IPv4-mapped or NAT64-embedded) pass."""
        assert is_public_ip(address)

    @pytest.mark.parametrize(
        "address",
        [
            "169.254.169.254", "127.0.0.1", "10.1.2.3", "192.168.0.1", "172.16.0.1",
            "100.64.0.1", "0.0.0.0", "::1", "fe80::1", "fd00::1", "224.0.0.1", "ff02::1",
            "::ffff:127.0.0.1", "::ffff:10.0.0.1", "::ffff:169.254.169.254",
            "64:ff9b::7f00:1", "64:ff9b::a9fe:a9fe", "64:ff9b:1::a00:1", "not-an-ip",
        ],
    )
    def test_not_public(self, address):
        """Private, loopback, link-local, metadata, multicast, mapped/NAT64-wrapped internal."""
        assert not is_public_ip(address)


class TestCheckPushHost:
    """Resolution, caching and timeout."""

    def test_all_public_addresses_pass(self, mocker):
        """A host whose A and AAAA records are all public passes."""
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", _fake_getaddrinfo("142.250.185.106", "2a00:1450:4001:82b::200a"))
        assert check_push_host("fcm.googleapis.com") is HostCheck.PUBLIC

    @pytest.mark.parametrize(
        "addresses",
        [
            ("142.250.185.106", "169.254.169.254"),
            ("142.250.185.106", "::1"),
            ("2a00:1450:4001:82b::200a", "10.0.0.1"),
            ("2a00:1450:4001:82b::200a", "64:ff9b::7f00:1"),
        ],
    )
    def test_any_non_public_record_refuses(self, mocker, addresses):
        """One private record in an A+AAAA mix is enough to refuse."""
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", _fake_getaddrinfo(*addresses))
        assert check_push_host("fcm.googleapis.com") is HostCheck.NON_PUBLIC

    def test_dns_error_is_a_lookup_failure_not_a_policy_violation(self, mocker):
        """gaierror is reported separately from a non-public answer."""
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", side_effect=socket.gaierror("temporary failure"))
        assert check_push_host("fcm.googleapis.com") is HostCheck.LOOKUP_FAILED

    def test_empty_answer_is_a_lookup_failure(self, mocker):
        """No addresses at all cannot be sent to."""
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", _fake_getaddrinfo())
        assert check_push_host("fcm.googleapis.com") is HostCheck.LOOKUP_FAILED

    def test_result_is_cached_per_host(self, mocker):
        """One lookup per host within the cache window, not one per device."""
        fake = _fake_getaddrinfo("142.250.185.106")
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", fake)
        for _ in range(3):
            assert check_push_host("fcm.googleapis.com") is HostCheck.PUBLIC
        check_push_host("web.push.apple.com")
        assert fake.calls == ["fcm.googleapis.com", "web.push.apple.com"]

    def test_lookup_failures_are_not_cached(self, mocker):
        """A transient DNS error is retried on the next device."""
        mock = mocker.patch.object(push_send_guard.socket, "getaddrinfo", side_effect=socket.gaierror("x"))
        check_push_host("fcm.googleapis.com")
        check_push_host("fcm.googleapis.com")
        assert mock.call_count == 2

    def test_a_hung_resolver_times_out(self, mocker):
        """A resolver that never answers can't stall the fan-out."""
        release = threading.Event()
        mocker.patch.object(push_send_guard, "_LOOKUP_TIMEOUT_SECONDS", 0.05)
        mocker.patch.object(push_send_guard.socket, "getaddrinfo", side_effect=lambda *a, **k: release.wait(5) and [])
        try:
            assert check_push_host("fcm.googleapis.com") is HostCheck.LOOKUP_FAILED
        finally:
            release.set()


class TestNoRedirectSession:
    """The transport used for push POSTs."""

    def test_forces_allow_redirects_false(self, mocker):
        """Even an explicit allow_redirects=True is overridden."""
        base = mocker.patch("requests.Session.request", return_value=mocker.Mock(status_code=302))
        NoRedirectSession().post("https://fcm.googleapis.com/x", data=b"", allow_redirects=True)
        assert base.call_args.kwargs["allow_redirects"] is False

    def test_ignores_proxy_environment(self):
        """HTTP(S)_PROXY / .netrc from the environment are not honoured."""
        assert NoRedirectSession().trust_env is False
