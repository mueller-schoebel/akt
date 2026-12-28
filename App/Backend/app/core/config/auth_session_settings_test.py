"""Tests for the env-overridable auth session settings (AT-326)."""

import importlib
import logging
from datetime import timedelta

import pytest

from app.core.config import auth_session_settings


def test_defaults_are_thirty_days_and_ten_seconds(monkeypatch):
    monkeypatch.delenv("AUTH_SESSION_MAX_AGE", raising=False)
    monkeypatch.delenv("AUTH_REFRESH_REUSE_GRACE", raising=False)
    monkeypatch.delenv("CUSTOMER_SESSION_MAX_AGE", raising=False)
    settings = importlib.reload(auth_session_settings).AuthSessionSettings

    assert timedelta(days=30) == settings.AUTH_SESSION_MAX_AGE
    assert timedelta(seconds=10) == settings.AUTH_REFRESH_REUSE_GRACE
    assert timedelta(days=30) == settings.CUSTOMER_SESSION_MAX_AGE


def test_env_overrides_are_read_in_seconds(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_MAX_AGE", "3600")
    monkeypatch.setenv("AUTH_REFRESH_REUSE_GRACE", "3")
    monkeypatch.setenv("CUSTOMER_SESSION_MAX_AGE", "7200")
    settings = importlib.reload(auth_session_settings).AuthSessionSettings

    assert timedelta(hours=1) == settings.AUTH_SESSION_MAX_AGE
    assert timedelta(seconds=3) == settings.AUTH_REFRESH_REUSE_GRACE
    assert timedelta(hours=2) == settings.CUSTOMER_SESSION_MAX_AGE
    monkeypatch.undo()
    importlib.reload(auth_session_settings)


@pytest.mark.parametrize("name", ["AUTH_SESSION_MAX_AGE", "CUSTOMER_SESSION_MAX_AGE"])
@pytest.mark.parametrize("raw", ["0", "-1", "abc", "", "1.5"])
def test_invalid_or_non_positive_session_cap_falls_back_to_default(monkeypatch, caplog, name, raw):
    """A typo must not cap sessions at 0 s (every refresh rejected) or crash the import."""
    monkeypatch.setenv(name, raw)
    with caplog.at_level(logging.WARNING):
        settings = importlib.reload(auth_session_settings).AuthSessionSettings

    assert timedelta(days=30) == getattr(settings, name)
    assert name in caplog.text
    monkeypatch.undo()
    importlib.reload(auth_session_settings)


def test_smallest_positive_session_cap_is_accepted(monkeypatch):
    monkeypatch.setenv("CUSTOMER_SESSION_MAX_AGE", "1")
    settings = importlib.reload(auth_session_settings).AuthSessionSettings

    assert timedelta(seconds=1) == settings.CUSTOMER_SESSION_MAX_AGE
    monkeypatch.undo()
    importlib.reload(auth_session_settings)
