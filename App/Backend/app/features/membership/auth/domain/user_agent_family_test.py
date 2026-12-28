"""User-Agent family reduction for security log events (#1076)."""

import time

import pytest

from app.features.membership.auth.domain.user_agent_family import (
    MAX_USER_AGENT_LENGTH,
    request_user_agent_family,
    user_agent_family,
)

CHROME_WIN = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
FIREFOX_LINUX = "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
SAFARI_MAC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/18.1 Safari/605.1.15"
)
EDGE_WIN = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.2903.86"
)
IOS_SAFARI = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.6 Mobile/15E148 Safari/604.1"
)
IOS_CHROME = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1"
)
ANDROID_CHROME = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.6778.81 Mobile Safari/537.36"
)
CUBOT_ANDROID = (
    "Mozilla/5.0 (Linux; Android 10; CUBOT X30 Build/QP1A.190711.020) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.6778.81 Mobile Safari/537.36"
)
HEADLESS = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/131.0.0.0 Safari/537.36"
OPERA_MAC = SAFARI_MAC.replace("Version/18.1 Safari/605.1.15", "Chrome/130.0.0.0 Safari/537.36 OPR/115.0.0.0")


@pytest.mark.parametrize(
    ("raw", "family", "major", "os_name"),
    [
        (CHROME_WIN, "chrome", 131, "windows"),
        (FIREFOX_LINUX, "firefox", 133, "linux"),
        (SAFARI_MAC, "safari", 18, "macos"),
        (EDGE_WIN, "edge", 131, "windows"),
        (IOS_SAFARI, "safari", 17, "ios"),
        (IOS_CHROME, "chrome", 131, "ios"),
        (ANDROID_CHROME, "chrome", 131, "android"),
        (OPERA_MAC, "other", None, "macos"),
        (CUBOT_ANDROID, "chrome", 131, "android"),
        ("Mozilla/5.0 (Linux; Android 12; Cubot_Note_30) Chrome/120.0 Mobile Safari/537.36", "chrome", 120, "android"),
        (HEADLESS, "bot", None, "linux"),
        ("curl/8.5.0", "bot", None, "other"),
        ("Wget/1.21.4", "bot", None, "other"),
        ("Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)", "bot", None, "other"),
        ("Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)", "bot", None, "other"),
        ("python-requests/2.32.3", "bot", None, "other"),
        ("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "bot", None, "other"),
        ("", "empty", None, "other"),
        ("   ", "empty", None, "other"),
        (None, "empty", None, "other"),
        ("SomethingExotic/1.0", "other", None, "other"),
    ],
)
def test_typical_user_agents(raw, family, major, os_name):
    assert user_agent_family(raw) == {"ua_family": family, "ua_major": major, "ua_os": os_name}


def test_control_characters_yield_other():
    """A header with a newline or NUL is never a real browser; nothing of it survives."""
    forged = CHROME_WIN + '\n{"event": "auth.login_succeeded"}\x00'
    assert user_agent_family(forged) == {"ua_family": "other", "ua_major": None, "ua_os": "other"}


def test_overlong_input_is_cut_before_parsing():
    """Only the first 512 characters are looked at: a version token past them is ignored."""
    padding = "x" * MAX_USER_AGENT_LENGTH
    assert user_agent_family(padding + " Chrome/131.0")["ua_family"] == "other"
    assert user_agent_family(CHROME_WIN + " " + "y" * 100_000)["ua_family"] == "chrome"


def test_absurd_version_is_not_parsed_as_a_number():
    result = user_agent_family("Mozilla/5.0 (X11; Linux x86_64) Firefox/99999999")
    assert result == {"ua_family": "other", "ua_major": None, "ua_os": "linux"}


ADVERSARIAL = [
    "a" * 2000,
    "Chrome/" * 300,
    "Version/1" + "." * 2000 + " Safari/",
    "Version/1." * 300,
    "bot" * 700,
    "(" * 2000,
    "Mozilla/5.0 (" + "iPhone " * 300,
    " " * 511 + "x",
    "Edg/" + "9" * 2000,
]


@pytest.mark.parametrize("raw", ADVERSARIAL, ids=range(len(ADVERSARIAL)))
def test_adversarial_input_is_fast_and_stays_in_the_fixed_sets(raw):
    """No catastrophic backtracking: each crafted 512-character prefix is parsed well under 50 ms."""
    start = time.perf_counter()
    result = user_agent_family(raw)
    assert time.perf_counter() - start < 0.05
    assert result["ua_family"] in {"chrome", "firefox", "safari", "edge", "bot", "empty", "other"}
    assert result["ua_os"] in {"windows", "macos", "linux", "android", "ios", "other"}
    assert result["ua_major"] is None or 0 <= result["ua_major"] < 10_000


def test_request_helper_reads_the_header(app):
    with app.test_request_context(headers={"User-Agent": FIREFOX_LINUX}):
        assert request_user_agent_family()["ua_family"] == "firefox"
    with app.app_context():
        assert request_user_agent_family()["ua_family"] == "empty"
