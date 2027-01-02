"""In-process scheduled job: delete the files with full client IPs in time.

Runs inside APScheduler's BackgroundScheduler (registered in
app/core/config/app_factory_jobs.py), same mechanism as export_cleanup.py.
"""

from pathlib import Path

from flask import Flask

from app.core.shared.utils.client_ip_log_purge import purge_client_ip_logs


def run_purge_client_ip_logs(app: Flask) -> None:
    """Delete expired client IP files, if ``CLIENT_IP_LOG_DIR`` is set.

    Args:
        app: The Flask application, for its configuration and logger.
    """
    directory = app.config.get("CLIENT_IP_LOG_DIR")
    if not directory:
        return
    deleted = purge_client_ip_logs(Path(directory))
    if deleted:
        app.logger.info("Expired client IP log files deleted", extra={"deleted_files": deleted})
