"""Fallback secrets for local development and tests only (#1141).

Kept out of ``Config`` because ``ProductionConfig`` inherits that class.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# config.py imports this module before its own load_dotenv() call runs.
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent.parent.parent / ".env")


class LocalSecretDefaults:
    """Config mixin: publicly known fallbacks. Must never be a base of ProductionConfig."""

    SECRET_KEY: str | None = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    JWT_SECRET_KEY: str | None = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    CLAIM_SECRET_ENCRYPTION_KEY: str | None = os.getenv(
        "CLAIM_SECRET_ENCRYPTION_KEY", "YvHnIjPjws4JwKwx1hY_oPCgoPpiyON6rv9Oy4g-wPw="
    )
