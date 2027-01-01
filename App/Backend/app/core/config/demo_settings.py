"""Demo-mode and reverse-proxy settings (AT-152 hardening).

Deployment configuration only. Values are read from ``current_app.config``
at request time (not captured at import), so tests can override them with
``monkeypatch.setitem(app.config, ...)`` on the session-scoped test app.
"""

import os


def _env_bool(name: str, default: bool) -> bool:
    """Parse a boolean environment variable; unset or empty yields ``default``."""
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


class DemoSettings:
    """Config mixin: demo master switch, demo token lifetime, demo start limits, trusted proxies."""

    # Deployment master switch. Default OFF: a deployment has to opt in.
    # The AppSetting ``demo_feature_enabled`` is a second, runtime switch;
    # POST /api/demo/start needs BOTH on (see demo_feature.is_demo_feature_enabled).
    DEMO_ENABLED = _env_bool("DEMO_ENABLED", False)

    # Lifetime of a demo session's access token, capped at the demo org's
    # remaining lifetime. Demo sessions get NO refresh token at all.
    DEMO_ACCESS_TOKEN_MINUTES = int(os.getenv("DEMO_ACCESS_TOKEN_MINUTES", "15"))

    # Flask-Limiter rate strings for POST /api/demo/start.
    # Per client: IPv4 address or IPv6 /64 (needs TRUSTED_PROXIES behind a reverse proxy) ...
    DEMO_START_RATE_PER_IP = os.getenv("DEMO_START_RATE_PER_IP", "10 per minute;30 per hour")
    # ... and one shared bucket for the successful starts of all callers. Keep it at
    # least ten times the hourly limit per client.
    DEMO_START_RATE_GLOBAL = os.getenv("DEMO_START_RATE_GLOBAL", "600 per hour")

    # Comma-separated IPs or CIDR networks of reverse proxies whose
    # X-Forwarded-For header is trusted. None when unset: production then
    # refuses to start (F-10, #1013); elsewhere nobody is trusted.
    # Explicitly empty trusts nobody. See app/core/shared/utils/trusted_proxy.py.
    TRUSTED_PROXIES = os.getenv("TRUSTED_PROXIES")
