"""In-process throttle for attacker-driven security log lines (#1076)."""

import threading

from app.features.membership.auth.domain.security_log_throttle import LogThrottle


class FakeClock:
    """A settable monotonic clock."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_one_event_per_key_and_window():
    clock = FakeClock()
    throttle = LogThrottle(window_seconds=60, clock=clock)

    assert throttle.allow(("192.0.2.1", "10/minute")) is True
    assert throttle.allow(("192.0.2.1", "10/minute")) is False
    assert throttle.allow(("192.0.2.2", "10/minute")) is True
    clock.now += 59.9
    assert throttle.allow(("192.0.2.1", "10/minute")) is False
    clock.now += 0.2
    assert throttle.allow(("192.0.2.1", "10/minute")) is True


def test_size_is_bounded_and_oldest_is_forgotten_first():
    clock = FakeClock()
    throttle = LogThrottle(window_seconds=60, max_keys=3, clock=clock)
    for key in ("a", "b", "c", "d"):
        assert throttle.allow(key) is True

    assert len(throttle._expires) == 3
    assert throttle.allow("a") is True  # evicted, so let through again
    assert throttle.allow("d") is False


def test_concurrent_callers_let_exactly_one_through():
    throttle = LogThrottle(window_seconds=60)
    results: list[bool] = []
    barrier = threading.Barrier(16)

    def hit() -> None:
        barrier.wait()
        results.append(throttle.allow("same-key"))

    threads = [threading.Thread(target=hit) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count(True) == 1


def test_clear_forgets_everything():
    throttle = LogThrottle()
    throttle.allow("k")
    throttle.clear()
    assert throttle.allow("k") is True
