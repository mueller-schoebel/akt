"""Full client IPs live in short-lived files, every other log line has a masked one.

The container log (stdout) is rotated by size, not by age, so nothing that must
disappear after a fixed time may be written there. Security events with a
``client_ip`` therefore go to two places:

- stdout, with the address cut to its network (``MaskClientIpFilter``). The user
  id and all other fields stay.
- one file per UTC hour in ``CLIENT_IP_LOG_DIR``, with the full address
  (``ClientIpFileHandler``). ``purge_client_ip_logs`` deletes files by the hour
  in their name; ``core/shared/jobs/client_ip_log_retention.py`` runs it hourly.

The directory is a volume of its own: ``backend_data`` is part of the backups,
which are kept much longer. Docs:
Docs/documentation/ops/devops/docker-setup/operations/access-log.md
"""

import copy
import ipaddress
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# A full client IP may be kept for at most 7 days. The day in between covers the
# hour a file spans, the interval of the job and a restart of the container.
CLIENT_IP_LOG_KEEP = timedelta(days=6)

# Limit per hourly file, about 1.5 GB in total: some of the events need no login,
# so a client could otherwise fill the disk. stdout still gets the masked line.
MAX_FILE_BYTES = 10 * 1024 * 1024

_FILE_FORMAT = "client-ip-%Y-%m-%dT%H.jsonl"
_IPV4_PREFIX = 24
_IPV6_PREFIX = 48


def _utc_now() -> datetime:
    return datetime.now(UTC)


def mask_client_ip(value: object) -> str | None:
    """Cut an IP address to its network (IPv4 /24, IPv6 /48).

    Args:
        value: The address of a log record.

    Returns:
        str | None: The network address, or None if ``value`` is not an IP address.
    """
    try:
        address = ipaddress.ip_address(str(value).split("%", 1)[0])
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is None:
            return str(ipaddress.ip_network((address, _IPV6_PREFIX), strict=False).network_address)
        address = address.ipv4_mapped
    return str(ipaddress.ip_network((address, _IPV4_PREFIX), strict=False).network_address)


class MaskClientIpFilter(logging.Filter):
    """Handler filter: replace ``client_ip`` by its masked value.

    Works on a copy, because the same record also goes to ``ClientIpFileHandler``.
    """

    def filter(self, record: logging.LogRecord) -> logging.LogRecord:
        """Return the record, or a masked copy if it carries a client IP.

        Args:
            record: The log record about to be emitted.

        Returns:
            logging.LogRecord: The record to emit instead.
        """
        if record.__dict__.get("client_ip") is None:
            return record
        masked = copy.copy(record)
        masked.__dict__["client_ip"] = mask_client_ip(record.__dict__["client_ip"])
        return masked


class ClientIpFileHandler(logging.Handler):
    """Append every record that carries a ``client_ip`` to the file of the current UTC hour.

    Opens the file per record, so several gunicorn workers can append to the same
    file without a rollover they would have to agree on. A file that has reached
    ``MAX_FILE_BYTES`` gets no further lines.
    """

    def __init__(self, directory: Path, now: Callable[[], datetime] = _utc_now) -> None:
        """Create the directory if needed.

        Args:
            directory: Where the hourly files are written.
            now: Clock, replaceable in tests.

        Raises:
            OSError: If the directory cannot be created or written to.
        """
        super().__init__()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not os.access(directory, os.W_OK | os.X_OK):
            raise OSError(f"{directory} is not writable")
        self._directory = directory
        self._now = now

    def emit(self, record: logging.LogRecord) -> None:
        """Write one line; a failure is reported like in every other logging handler.

        Args:
            record: The log record.
        """
        if record.__dict__.get("client_ip") is None:
            return
        try:
            path = self._directory / self._now().strftime(_FILE_FORMAT)
            line = (self.format(record) + "\n").encode()
            descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                if os.fstat(descriptor).st_size < MAX_FILE_BYTES:
                    os.write(descriptor, line)
            finally:
                os.close(descriptor)
        except (OSError, TypeError, ValueError):  # disk full, value that cannot be serialized
            self.handleError(record)


def purge_client_ip_logs(directory: Path, now: datetime | None = None) -> int:
    """Delete every hourly file that is older than ``CLIENT_IP_LOG_KEEP``.

    The age comes from the hour in the file name, i.e. from the oldest possible line.
    Safe to run in several workers at once. A file that cannot be deleted is logged
    as an error and does not keep the others; the next run tries it again.

    Args:
        directory: The directory of ``ClientIpFileHandler``.
        now: Current time, replaceable in tests.

    Returns:
        int: The number of deleted files.
    """
    cutoff = (now or _utc_now()) - CLIENT_IP_LOG_KEEP
    deleted = 0
    for path in directory.glob("client-ip-*.jsonl"):
        try:
            hour = datetime.strptime(path.name, _FILE_FORMAT).replace(tzinfo=UTC)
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
