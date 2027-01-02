"""Scheduled job: remove expired token records (see ``daily_jobs`` in app_factory_jobs.py)."""

from flask import Flask

from app.core.shared.utils.cleanup import cleanup_expired_tokens


def run_purge_expired_tokens(app: Flask) -> None:
    """Delete the blacklist rows of tokens that expired more than a day ago.

    Args:
        app: The Flask application (needed for an app context, since this runs
            outside any request).
    """
    with app.app_context():
        cleanup_expired_tokens()
