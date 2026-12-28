"""In-process scheduled job: delete stale generated export files (DSGVO-17-02).

Runs inside APScheduler's BackgroundScheduler (registered in
app/__init__.py's create_app()), same mechanism as org_retention.py/
pii_retention.py.
"""

from flask import Flask

from app.features.tombola.export.domain.services import purge_stale_export_files


def run_purge_stale_export_files(app: Flask) -> None:
    """Delete every generated export file older than 24 hours.

    Args:
        app: The Flask application (needed for an app context — this runs
            outside any request).
    """
    with app.app_context():
        purge_stale_export_files()
