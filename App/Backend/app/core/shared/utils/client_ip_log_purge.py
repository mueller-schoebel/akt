"""Delete the hourly files of ``client_ip_log.py`` by the hour in their name."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.core.shared.utils.client_ip_log import (
    CLIENT_IP_FILE_FORMAT,
    SECURITY_FILE_FORMAT,
)

logger = logging.getLogger(__name__)

# A full client IP may be kept for at most 7 days. The day in between covers the
# hour a file spans, the interval of the job and a restart of the container.
CLIENT_IP_LOG_KEEP = timedelta(days=6)


def purge_client_ip_logs(directory: Path, now: datetime | None = None) -> int:
    """Delete every hourly file that is older than ``CLIENT_IP_LOG_KEEP``.

    The age comes from the hour in the file name, i.e. from the oldest possible line.
    Safe to run in several workers at once. A file that cannot be deleted is logged
    as an error and does not keep the others; the next run tries it again.

    Args:
        directory: The directory of ``ClientIpFileHandler`` and ``SecurityEventFileHandler``.
        now: Current time, replaceable in tests.

    Returns:
        int: The number of deleted files.
    """
    cutoff = (now or datetime.now(UTC)) - CLIENT_IP_LOG_KEEP
    deleted = 0
    for path in directory.glob("*.jsonl"):
        file_format = SECURITY_FILE_FORMAT if path.name.startswith("security-") else CLIENT_IP_FILE_FORMAT
        try:
            hour = datetime.strptime(path.name, file_format).replace(tzinfo=UTC)
        except ValueError:
            continue
        if hour > cutoff:
            continue
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Expired client IP log file %s could not be deleted", path.name)
        else:
            deleted += 1
    return deleted
