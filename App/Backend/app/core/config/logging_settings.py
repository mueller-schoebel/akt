"""Settings of the structured logging (see ``app/core/config/logging.py``)."""

import os


class LoggingSettings:
    """Config mixin: level, format and the files for security events.

    ``LOG_FORMAT`` is ``json`` (for log aggregation) or ``console`` (plain text for
    local development). The last two belong to ``app/core/shared/utils/client_ip_log.py``.
    """

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "json")
    CLIENT_IP_LOG_DIR = os.getenv("CLIENT_IP_LOG_DIR", "")
    SECURITY_EVENT_LOG = os.getenv("SECURITY_EVENT_LOG", "").strip().lower() == "true"
