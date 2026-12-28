"""Bound the volume of security log lines an attacker can trigger (#1076).

A rate-limit breach is attacker-driven: every request over the limit would
otherwise write one line. ``LogThrottle`` lets one line per key (e.g. client IP
plus limit) through per window. It is a small in-process TTL cache guarded by a
lock and capped in size; with several Gunicorn workers each worker keeps its
own cache, so a burst yields at most one line per key, window and worker.
"""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable


class LogThrottle:
    """Allow one event per key and window; thread-safe, bounded in memory."""

    def __init__(
        self, window_seconds: float = 60.0, max_keys: int = 4096, clock: Callable[[], float] = time.monotonic
    ) -> None:
        """Create an empty throttle.

        Args:
            window_seconds: How long a key stays silenced after it was let through.
            max_keys: Most keys remembered; the oldest is forgotten first when full.
            clock: Monotonic time source (injectable for tests).
        """
        self._window = window_seconds
        self._max_keys = max_keys
        self._clock = clock
        self._lock = threading.Lock()
        self._expires: OrderedDict[Hashable, float] = OrderedDict()

    def allow(self, key: Hashable) -> bool:
        """Return True if ``key`` was not let through within the window, and remember it.

        Args:
            key: Identifies the event source, e.g. ``(client_ip, limit)``.

        Returns:
            bool: True for the first event of ``key`` in the window, else False.
        """
        now = self._clock()
        with self._lock:
            expires = self._expires.get(key)
            if expires is not None and expires > now:
                return False
            self._expires.pop(key, None)
            self._expires[key] = now + self._window
            while len(self._expires) > self._max_keys:
                self._expires.popitem(last=False)
            return True

    def clear(self) -> None:
        """Forget every key (tests)."""
        with self._lock:
            self._expires.clear()
