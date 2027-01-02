"""Failure-injection tests: one failing organization must not stop the others."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from flask import Flask

from app import db
from app.core.shared.jobs import org_hard_delete
from app.core.shared.jobs.demo_org_expiry import run_expire_demo_org
from app.core.shared.jobs.org_retention import run_hard_delete_expired_organizations
from app.features.membership.organization.domain import organization_deletion_service
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)


def _expired_org(slug: str, is_demo: bool) -> str:
    org, _ = OrganizationService.create_organization(
        name=slug,
        slug=slug,
        admin_username="admin",
        admin_email="admin@test.example.com",
        admin_password="TestPass123!",
    )
    long_ago = datetime.now(UTC) - timedelta(days=31)
    org.is_demo = is_demo
    if is_demo:
        org.created_at = long_ago
    else:
        org.deleted_at = long_ago
    db.session.commit()
    return str(org.id)


def _remaining() -> set[str]:
    db.session.rollback()
    db.session.expire_all()
    return {str(org.id) for org in Organization.query.all()}


@pytest.mark.parametrize(
    ("run_job", "is_demo", "org_count"),
    [
        (run_hard_delete_expired_organizations, False, 3),
        (run_expire_demo_org, True, 1),  # the database allows one active demo org
    ],
)
def test_one_failing_org_does_not_stop_the_others(
    app, monkeypatch, caplog, run_job: Callable[[Flask], None], is_demo: bool, org_count: int
):
    """The first deletion fails midway; the rest are deleted, and the next run catches up."""
    org_ids = {_expired_org(f"isolation-{n}", is_demo) for n in range(org_count)}
    real_remove = organization_deletion_service.remove_org_logos
    failed: list[str] = []

    def fail_once(org_id):
        if not failed:
            failed.append(str(org_id))
            raise OSError("injected")
        real_remove(org_id)

    monkeypatch.setattr(organization_deletion_service, "remove_org_logos", fail_once)

    with caplog.at_level(logging.ERROR, logger=org_hard_delete.logger.name):
        run_job(app)

    assert _remaining() & org_ids == set(failed)
    errors = [r for r in caplog.records if r.name == org_hard_delete.logger.name]
    assert [getattr(r, "organization_id", None) for r in errors] == [failed[0], None]
    assert f"1 of {org_count} org" in errors[1].getMessage()

    run_job(app)
    assert not _remaining() & org_ids


@pytest.mark.parametrize(
    ("run_job", "is_demo"),
    [(run_hard_delete_expired_organizations, False), (run_expire_demo_org, True)],
)
def test_second_worker_during_a_deletion_causes_no_failure(
    app, monkeypatch, caplog, run_job: Callable[[Flask], None], is_demo: bool
):
    """The second worker starts after the first commit of the running deletion and skips."""
    org_id = _expired_org("two-workers", is_demo)
    real_remove = organization_deletion_service.remove_org_logos
    calls: list[str] = []

    def remove_while_second_worker_runs(organization_id):
        calls.append(str(organization_id))
        if len(calls) == 1:
            with ThreadPoolExecutor(1) as second_worker:
                second_worker.submit(run_job, app).result(timeout=60)
        real_remove(organization_id)

    monkeypatch.setattr(
        organization_deletion_service, "remove_org_logos", remove_while_second_worker_runs
    )

    with caplog.at_level(logging.ERROR, logger=org_hard_delete.logger.name):
        run_job(app)

    assert calls == [org_id]
    assert org_id not in _remaining()
    assert not caplog.records
