"""Reduce a User-Agent header to a coarse family for security log events (#1076).

The raw User-Agent is a fingerprinting aid and is never logged. Security
events carry only three coarse values (decision template B, "User-Agent nur
als Familie"):

- ``ua_family``: ``chrome``, ``firefox``, ``safari``, ``edge``, ``bot``,
  ``empty`` or ``other``,
- ``ua_major``: the browser's major version as an int, or None,
- ``ua_os``: ``windows``, ``macos``, ``linux``, ``android``, ``ios`` or ``other``.

The parser is a small allowlist of anchored, non-nested regexes on input cut
to 512 characters. Every output comes from the fixed sets above, so a forged
header can never put its own text into a log line. Anything unexpected,
including control characters, yields ``other``.
"""

import re

from flask import has_request_context, request

MAX_USER_AGENT_LENGTH = 512

FAMILY_EMPTY = "empty"
FAMILY_OTHER = "other"
FAMILY_BOT = "bot"
OS_OTHER = "other"

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
# Bot markers as tokens, not substrings: "bot" only as a product token with a
# version ("Googlebot/2.1", "bingbot/2.0") or as a word of its own ("bot.html"),
# so device names like "CUBOT X30" stay browsers.
_BOT = re.compile(
    r"bot/\d|\bbot\b|crawler|spider|slurp|\bcurl/|\bwget/|python-requests|python-urllib|aiohttp/|"
    r"httpie/|go-http-client|okhttp/|\bjava/|libwww|scrapy|headlesschrome|phantomjs|postmanruntime",
    re.IGNORECASE,
)
# Browsers that embed a Chrome or Safari token but are not those browsers.
_OTHER_BROWSER = re.compile(r"OPR/|Opera|SamsungBrowser/|YaBrowser/|Vivaldi/|UCBrowser/|MSIE |Trident/")
# Checked in order: Edge and the iOS variants carry "Chrome"/"Safari" tokens too.
_FAMILIES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("edge", re.compile(r"\bEdg(?:e|A|iOS)?/(\d{1,4})(?!\d)")),
    ("firefox", re.compile(r"\b(?:Firefox|FxiOS)/(\d{1,4})(?!\d)")),
    ("chrome", re.compile(r"\b(?:Chrome|CriOS)/(\d{1,4})(?!\d)")),
    ("safari", re.compile(r"\bVersion/(\d{1,4})(?!\d)[.\d]{0,12} (?:Mobile/\w{1,16} )?Safari/")),
)
# Checked in order: iOS says "like Mac OS X", Android says "Linux".
_OPERATING_SYSTEMS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ios", re.compile(r"\((?:iPhone|iPad|iPod)\b")),
    ("android", re.compile(r"\bAndroid\b")),
    ("windows", re.compile(r"\bWindows\b")),
    ("macos", re.compile(r"\bMacintosh\b|\bMac OS X\b")),
    ("linux", re.compile(r"\bLinux\b|\bX11\b")),
)


def user_agent_family(raw: str | None) -> dict[str, str | int | None]:
    """Reduce a raw User-Agent to ``ua_family``, ``ua_major`` and ``ua_os``.

    Pure function: no request access, never raises for a string or None.

    Args:
        raw: The User-Agent header value, or None if absent.

    Returns:
        dict: ``{"ua_family": str, "ua_major": int | None, "ua_os": str}``,
            every value from the fixed sets in the module docstring.
    """
    value = (raw or "")[:MAX_USER_AGENT_LENGTH]
    if not value.strip():
        return _fields(FAMILY_EMPTY, None, OS_OTHER)
    if _CONTROL_CHARS.search(value):
        return _fields(FAMILY_OTHER, None, OS_OTHER)
    os_name = next((name for name, pattern in _OPERATING_SYSTEMS if pattern.search(value)), OS_OTHER)
    if _BOT.search(value):
        return _fields(FAMILY_BOT, None, os_name)
    if _OTHER_BROWSER.search(value):
        return _fields(FAMILY_OTHER, None, os_name)
    for family, pattern in _FAMILIES:
        match = pattern.search(value)
        if match:
            return _fields(family, int(match.group(1)), os_name)
    return _fields(FAMILY_OTHER, None, os_name)


def request_user_agent_family() -> dict[str, str | int | None]:
    """Return the UA family fields of the current request (``empty`` outside a request).

    Returns:
        dict: The fields of :func:`user_agent_family` for the request's User-Agent.
    """
    if not has_request_context():
        return user_agent_family(None)
    return user_agent_family(request.headers.get("User-Agent"))


def _fields(family: str, major: int | None, os_name: str) -> dict[str, str | int | None]:
    return {"ua_family": family, "ua_major": major, "ua_os": os_name}
