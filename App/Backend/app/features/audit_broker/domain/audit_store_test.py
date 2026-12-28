"""Tests for the audit broker key/value store (AT-310)."""

from concurrent.futures import ThreadPoolExecutor

from app import db
from app.features.audit_broker.domain import audit_store as store


def test_increment_creates_and_counts(app):
    assert store.increment("audit_broker.failed:1.2.3.4") == 1
    assert store.increment("audit_broker.failed:1.2.3.4") == 2
    assert store.sum_prefix("audit_broker.failed:") == 2


def test_increment_is_atomic_under_concurrency(app):
    store.increment("audit_broker.failed:race")

    def bump(_):
        with app.app_context():
            try:
                return store.increment("audit_broker.failed:race")
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(bump, range(10)))
    assert sorted(results) == list(range(2, 12))


def test_delete_prefix_only_touches_prefix(app):
    store.set_value("audit_broker.failed:a", "3")
    store.set_value("audit_broker.window_until", "x")
    store.delete_prefix("audit_broker.failed:")
    db.session.commit()
    assert store.get_value("audit_broker.failed:a") is None
    assert store.get_value("audit_broker.window_until") == "x"


def test_org_registry(app):
    store.remember_audit_org("b")
    store.remember_audit_org("a")
    db.session.commit()
    assert store.audit_org_ids() == {"a", "b"}
