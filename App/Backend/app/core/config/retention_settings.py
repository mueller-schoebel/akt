"""Switch for the daily retention run (see ``app/core/shared/jobs/apply_retention.py``)."""

import os


def retention_execute_enabled() -> bool:
    """Tell whether ``RETENTION_EXECUTE`` switches the daily run from counting to anonymizing.

    Returns:
        True only for the value ``true``. The run cannot be undone, so every
        other value, also ``1`` or a typo, keeps the dry run.
    """
    return os.getenv("RETENTION_EXECUTE", "").strip().lower() == "true"


class RetentionSettings:
    """Config mixin: dry run or real run of the daily retention job.

    An environment variable and not an ``app_settings`` row, because such a row
    would move to another environment with a database copy or a restored backup.
    """

    RETENTION_EXECUTE = retention_execute_enabled()
