"""Tests for the PII-retention purge job wrapper (DSGVO-17-01)."""

import logging

from flask import current_app, has_app_context

from app.core.shared.jobs import pii_retention
from app.core.shared.jobs.pii_retention import run_purge_stale_pii
from app.features.tombola.draw.domain.pii_retention_service import PiiRetentionService


def _totals(orgs_failed: int) -> dict[str, int]:
    """Build a purge_all_orgs result with the given failure count."""
    return {
        "address_snapshots_cleared": 0,
        "pending_contact_changes_cleared": 0,
        "pending_change_requests_cleared": 0,
        "orgs_failed": orgs_failed,
    }


class TestRunPurgeStalePii:
    """Test cases for the run_purge_stale_pii scheduler job."""

    def test_runs_purge_inside_app_context(self, app, monkeypatch):
        """The job runs purge_all_orgs with an app context pushed for this app."""
        seen = {}

        def fake_purge_all_orgs():
            seen["has_context"] = has_app_context()
            seen["app_matches"] = has_app_context() and current_app._get_current_object() is app
            return _totals(orgs_failed=0)

        monkeypatch.setattr(PiiRetentionService, "purge_all_orgs", staticmethod(fake_purge_all_orgs))

        run_purge_stale_pii(app)

        assert seen == {"has_context": True, "app_matches": True}

    def test_logs_no_error_when_all_orgs_succeed(self, app, monkeypatch, caplog):
        """A clean run stays silent at ERROR level."""
        monkeypatch.setattr(
            PiiRetentionService, "purge_all_orgs", staticmethod(lambda: _totals(orgs_failed=0))
        )

        with caplog.at_level(logging.ERROR, logger=pii_retention.logger.name):
            run_purge_stale_pii(app)

        assert not [r for r in caplog.records if r.levelno >= logging.ERROR]

    def test_logs_error_when_orgs_failed(self, app, monkeypatch, caplog):
        """A non-zero orgs_failed is surfaced as an ERROR log naming the failure count."""
        monkeypatch.setattr(
            PiiRetentionService, "purge_all_orgs", staticmethod(lambda: _totals(orgs_failed=2))
        )

        with caplog.at_level(logging.ERROR, logger=pii_retention.logger.name):
            run_purge_stale_pii(app)

        error_records = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(error_records) == 1
        assert error_records[0].name == pii_retention.logger.name
        assert error_records[0].getMessage() == "PII retention purge incomplete: 2 org(s) failed"
