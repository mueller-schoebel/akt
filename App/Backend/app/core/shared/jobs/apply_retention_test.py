"""Tests for the daily customer and donor retention run (dry run unless switched on)."""

import logging
from datetime import datetime
from pathlib import Path

import pytest
from flask import current_app
from sqlalchemy import text

from app import db
from app.core.config.app_factory_jobs import daily_jobs
from app.core.config.config import TestingConfig
from app.core.config.constants import RETENTION_AUDIT_LOGGER
from app.core.config.retention_settings import retention_execute_enabled
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.jobs.daily_job import last_success_key, run_daily_job
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain import retention_service
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)

JOB_ID = "apply_retention"
SWITCH = "RETENTION_EXECUTE"
OLD = datetime(2015, 1, 1)
PERSONAL_DATA = ("Erika", "Muster", "Bäckerei", "example.org")


@pytest.fixture
def org_id(test_organization):
    return test_organization["id"]


@pytest.fixture
def account_id(org_id, tmp_path, monkeypatch):
    """One expired customer with a portal account and one expired donor with a logo file."""
    monkeypatch.setattr(DonatorLogoService, "resolve_logo_path", staticmethod(lambda path: str(tmp_path / path)))
    logo = f"org_{org_id}/logo.png"
    (tmp_path / logo).parent.mkdir()
    (tmp_path / logo).write_bytes(b"png")

    account = CustomerAccount()
    account.email = "kunde@example.org"
    account.set_password("geheim-12345")
    db.session.add(account)
    db.session.flush()
    db.session.add(CustomerAccountOrgLink(customer_account_id=account.id, organization_id=org_id))
    db.session.commit()
    result = account.id

    session = get_org_session(org_id)
    session.add(Customer(first_name="Erika", last_name="Muster", portal_account_id=result, updated_at=OLD))
    session.add(Donator(name="Bäckerei Muster", logo_path=logo, updated_at=OLD))
    session.commit()
    session.close()
    return result


@pytest.fixture
def records():
    """Every record of the app and audit loggers; they do not propagate, so caplog can miss them."""
    collected: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = collected.append
    loggers = [logging.getLogger("app"), logging.getLogger(RETENTION_AUDIT_LOGGER)]
    levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    yield collected
    for logger, level in zip(loggers, levels, strict=True):
        logger.removeHandler(handler)
        logger.setLevel(level)


def _run() -> None:
    run_daily_job(current_app._get_current_object(), JOB_ID, daily_jobs()[JOB_ID])
    db.session.rollback()
    db.session.expire_all()


def _success_recorded() -> bool:
    return AppSetting.get_int(last_success_key(JOB_ID), default=0) > 0


def _names(org_id) -> tuple[str, str]:
    session = get_org_session(org_id)
    try:
        return session.query(Customer).one().first_name, session.query(Donator).one().name
    finally:
        session.close()


def _org_lines(records) -> dict[object, logging.LogRecord]:
    return {r.organization_id: r for r in records if r.getMessage() == "Retention run"}


def test_tests_never_run_with_the_switch_of_a_local_env_file():
    assert vars(TestingConfig)[SWITCH] is False


def test_switched_off_only_counts(org_id, account_id, records, tmp_path):
    _run()

    assert _names(org_id) == ("Erika", "Bäckerei Muster")
    assert db.session.get(CustomerAccount, account_id) is not None
    assert CustomerAccountOrgLink.query.count() == 1
    assert Path(tmp_path / f"org_{org_id}/logo.png").exists()
    line = _org_lines(records)[str(org_id)]
    assert (line.levelno, line.mode, line.customers, line.donators) == (logging.INFO, "dry-run", 1, 1)
    assert (line.customers_blocked_open_prize, line.portal_links_removed, line.portal_accounts_deleted) == (0, 1, 1)
    assert "retention applied" not in [r.getMessage() for r in records]
    assert _success_recorded()


def test_dry_run_logs_no_personal_data(org_id, account_id, records):
    """Only the organization and counts, no name, address or id of a person."""
    _run()

    output = " ".join(str(r.__dict__) for r in records)
    assert str(org_id) in output
    for value in (*PERSONAL_DATA, str(account_id)):
        assert value not in output


def test_switched_on_anonymizes_and_writes_the_audit_event(app, org_id, account_id, records, monkeypatch, tmp_path):
    monkeypatch.setitem(app.config, SWITCH, True)

    _run()

    assert _names(org_id) == (ANONYMIZED_PLACEHOLDER, ANONYMIZED_PLACEHOLDER)
    assert db.session.get(CustomerAccount, account_id) is None
    assert not Path(tmp_path / f"org_{org_id}/logo.png").exists()
    [audit] = [r for r in records if r.getMessage() == "retention applied"]
    assert (audit.name, audit.organization_id) == (RETENTION_AUDIT_LOGGER, str(org_id))
    assert len(audit.customer_ids) == len(audit.donator_ids) == 1
    line = _org_lines(records)[str(org_id)]
    assert (line.mode, line.customers, line.donators) == ("execute", 1, 1)
    assert _success_recorded()


def test_unfinished_cleanup_is_a_warning(app, org_id, account_id, records, monkeypatch, tmp_path):
    """An organization that cannot be checked keeps the account, a directory cannot be deleted as a file."""
    monkeypatch.setitem(app.config, SWITCH, True)
    logo = tmp_path / f"org_{org_id}/logo.png"
    logo.unlink()
    logo.mkdir()
    db.session.add(Organization(name="Ohne Schema", slug="ohne-schema", is_demo=True))
    db.session.commit()

    _run()

    line = _org_lines(records)[str(org_id)]
    assert (line.levelno, line.portal_accounts_unchecked, line.logo_files_failed) == (logging.WARNING, 1, 1)
    assert db.session.get(CustomerAccount, account_id) is not None


@pytest.mark.parametrize("execute", [False, True])
def test_failing_org_does_not_stop_the_others(app, org_id, account_id, records, monkeypatch, execute):
    """Also if the failure leaves the shared database session in a failed transaction."""
    monkeypatch.setitem(app.config, SWITCH, execute)
    for slug in ("verein-a", "verein-b"):  # their failures surround the working one, whatever the order
        db.session.add(Organization(name=slug, slug=slug))
    db.session.commit()
    original = retention_service.effective_months

    def fail_for_others(organization):
        if organization.id != org_id:
            db.session.execute(text("SELECT 1/0"))
        return original(organization)

    monkeypatch.setattr(retention_service, "effective_months", fail_for_others)

    _run()

    assert list(_org_lines(records)) == [str(org_id)]
    assert _names(org_id)[0] == (ANONYMIZED_PLACEHOLDER if execute else "Erika")
    assert [r.failed_organizations for r in records if r.getMessage() == "Retention run incomplete"] == [2]
    assert not _success_recorded()


@pytest.mark.parametrize("value", [None, "", " ", "false", "0", "1", "yes", "on", "ture", "execute"])
def test_only_true_switches_the_run_on(monkeypatch, value):
    """The run cannot be undone, so anything but the documented value stays a dry run."""
    if value is None:
        monkeypatch.delenv(SWITCH, raising=False)
    else:
        monkeypatch.setenv(SWITCH, value)
    assert retention_execute_enabled() is False


@pytest.mark.parametrize("value", ["true", "TRUE", " true "])
def test_true_switches_the_run_on(monkeypatch, value):
    monkeypatch.setenv(SWITCH, value)
    assert retention_execute_enabled() is True
