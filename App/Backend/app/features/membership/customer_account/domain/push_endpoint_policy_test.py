"""Tests for push_endpoint_policy (#993, audit F-4)."""

import logging

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.membership.customer_account.domain import push_endpoint_policy
from app.features.membership.customer_account.domain.push_endpoint_policy import (
    DEFAULT_ALLOWED_PUSH_HOSTS,
    allowed_push_hosts,
    is_push_endpoint_allowed,
    log_effective_push_hosts,
    parse_allowed_hosts,
    validate_push_endpoint,
)

ALLOWED = [
    "https://fcm.googleapis.com/fcm/send/abc:APA91bXYZ",
    "https://updates.push.services.mozilla.com/wpush/v2/gAAAAAB",
    "https://web.push.apple.com/QGuQyavXutnMqA",
    "https://wns2-par02p.notify.windows.com/w/?token=BQYAAAB",
    "https://FCM.googleapis.com/fcm/send/upper-case-host",
    "https://fcm.googleapis.com:443/fcm/send/default-port",
]

REJECTED = [
    "https://169.254.169.254/latest/meta-data/",
    "https://127.0.0.1/x",
    "https://10.0.0.5/x",
    "https://[::1]/x",
    "https://[::ffff:169.254.169.254]/x",
    "https://2130706433/x",
    "https://evil.example/x",
    "https://fcm.googleapis.com.evil.com/x",
    "https://evilfcm.googleapis.com/x",
    "https://googleapis.com/x",
    "https://notify.windows.com/x",
    "https://push.apple.com.evil.com/x",
    "https://fcm.googleapis.com./x",
    "https://user:pass@fcm.googleapis.com/x",
    "https://evil.com@fcm.googleapis.com/x",
    "https://fcm.googleapis.com@evil.com/x",
    "https://fcm.googleapis.com\\@evil.com/x",
    "https://fcm.googleapis.com:8443/x",
    "https://fcm.googleapis.com:0/x",
    "https://fcm.googleapis.com:notaport/x",
    "https://fcm.googleapis.com /x",
    "https://fcm.googleapis.com\t/x",
    "http://fcm.googleapis.com/x",
    "ftp://fcm.googleapis.com/x",
    "https:///x",
    "https://fcm.googłeapis.com/x",
    "",
]


class TestValidatePushEndpoint:
    """Strict parsing plus host allowlist."""

    @pytest.mark.parametrize("endpoint", ALLOWED)
    def test_accepts_real_push_services(self, app, endpoint):
        """The documented push hosts pass."""
        with app.app_context():
            validate_push_endpoint(endpoint)

    @pytest.mark.parametrize("endpoint", REJECTED)
    def test_rejects_internal_or_foreign_or_malformed_urls(self, app, endpoint):
        """IP literals, foreign hosts, suffix tricks, userinfo and odd ports fail."""
        with app.app_context(), pytest.raises(ValidationError) as excinfo:
            validate_push_endpoint(endpoint)
        assert excinfo.value.error_code == "push.endpoint_not_allowed"



_KEY = "PUSH_ENDPOINT_ALLOWED_HOSTS"


@pytest.fixture(autouse=True)
def _fresh_error_log_memo():
    push_endpoint_policy._reported_invalid.clear()
    yield
    push_endpoint_policy._reported_invalid.clear()


class TestParseAllowedHosts:
    """Validation of PUSH_ENDPOINT_ALLOWED_HOSTS entries."""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("push.example.org", ("push.example.org",)),
            (" Push.Example.org , *.Internal.Example.org ", ("push.example.org", "*.internal.example.org")),
            ("*.example.org,", ("*.example.org",)),
        ],
    )
    def test_valid_entries(self, raw, expected):
        """Hostnames and `*.` + at least two labels are accepted, normalized."""
        assert parse_allowed_hosts(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [
            "*",
            "*.com",
            "*.",
            "*.*.example.org",
            "push.*.example.org",
            "https://fcm.googleapis.com",
            "fcm.googleapis.com:443",
            "fcm.googleapis.com/fcm",
            "localhost",
            "10.0.0.1",
            "fcm..googleapis.com",
            "fcm.googleapis.com.",
            "push.example.org,*",
            "push example.org",
        ],
    )
    def test_invalid_entries_invalidate_the_whole_setting(self, raw):
        """One bad entry makes the whole value invalid (None)."""
        assert parse_allowed_hosts(raw) is None

    def test_blank_means_no_override(self):
        """Empty or separators-only is "not configured", not "allow nothing"."""
        assert parse_allowed_hosts(" , ") == ()


class TestAllowlistConfig:
    """Effective allowlist from app config / env."""

    def test_empty_setting_falls_back_to_default(self, app, monkeypatch):
        """Empty never means "allow everything"."""
        monkeypatch.setitem(app.config, _KEY, " , ")
        with app.app_context():
            assert allowed_push_hosts() == DEFAULT_ALLOWED_PUSH_HOSTS
            assert not is_push_endpoint_allowed("https://evil.example/x")

    def test_configured_hosts_replace_the_default(self, app, monkeypatch):
        """A valid list is used as-is, wildcards on a dot boundary."""
        monkeypatch.setitem(app.config, _KEY, "push.example.org, *.Internal-Push.example.org")
        with app.app_context():
            assert is_push_endpoint_allowed("https://push.example.org/x")
            assert is_push_endpoint_allowed("https://a.internal-push.example.org/x")
            assert not is_push_endpoint_allowed("https://internal-push.example.org/x")
            assert not is_push_endpoint_allowed("https://fcm.googleapis.com/x")

    @pytest.mark.parametrize("raw", ["*", "*.com", "https://evil.example", "evil.example:8443"])
    def test_invalid_setting_falls_back_to_defaults_and_logs_once(self, app, monkeypatch, caplog, raw):
        """A bad value never widens the list; the error is logged once."""
        monkeypatch.setitem(app.config, _KEY, raw)
        with app.app_context(), caplog.at_level(logging.ERROR, logger=push_endpoint_policy.__name__):
            assert allowed_push_hosts() == DEFAULT_ALLOWED_PUSH_HOSTS
            assert allowed_push_hosts() == DEFAULT_ALLOWED_PUSH_HOSTS
            assert is_push_endpoint_allowed("https://fcm.googleapis.com/x")
            assert not is_push_endpoint_allowed("https://evil.example/x")
        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(errors) == 1

    def test_env_var_is_read_when_app_config_has_no_value(self, app, monkeypatch):
        """PUSH_ENDPOINT_ALLOWED_HOSTS from the environment is honoured."""
        monkeypatch.delitem(app.config, _KEY, raising=False)
        monkeypatch.setenv(_KEY, "*.push.example.org")
        with app.app_context():
            assert allowed_push_hosts() == ("*.push.example.org",)
        monkeypatch.setenv(_KEY, "*.org")
        with app.app_context():
            assert allowed_push_hosts() == DEFAULT_ALLOWED_PUSH_HOSTS
        monkeypatch.setenv(_KEY, "")
        with app.app_context():
            assert allowed_push_hosts() == DEFAULT_ALLOWED_PUSH_HOSTS

    def test_logs_the_effective_list(self, app, monkeypatch, caplog):
        """The startup log names the hosts actually in force."""
        monkeypatch.setitem(app.config, _KEY, "")
        with app.app_context(), caplog.at_level(logging.INFO, logger=push_endpoint_policy.__name__):
            log_effective_push_hosts()
        assert [r.getMessage() for r in caplog.records if r.name == push_endpoint_policy.__name__] == [
            f"Push endpoint host allowlist: {', '.join(DEFAULT_ALLOWED_PUSH_HOSTS)}"
        ]
