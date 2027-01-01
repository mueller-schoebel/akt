"""Usage event of an export: one person-free count per organization, independent of the log line."""

from unittest import mock
from uuid import UUID

import pytest

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_EXPORT_CREATED,
    UsageEventService,
)
from app.features.tombola.export.domain import export_audit
from app.features.tombola.export.domain.export_audit import ExportSize


@pytest.fixture
def org_id(app):
    """A persisted organization's id."""
    with app.app_context():
        organization = Organization(name="Export Verein", slug="export-verein")
        db.session.add(organization)
        db.session.commit()
        return str(organization.id)


def _export(app, organization_id, export_type=export_audit.EXPORT_DRAW_SHEET, **kwargs):
    """Report one export and return the stored usage events as (type, org, year)."""
    claims = {"sub": "7", "organization_id": organization_id}
    with (
        app.test_request_context("/"),
        mock.patch.object(export_audit, "get_jwt", return_value=claims),
    ):
        export_audit.log_export_created(export_type, lambda: ExportSize(3, 5), **kwargs)
        return [
            (event.event_type, str(event.org_id), event.year)
            for event in db.session.query(UsageEvent).all()
        ]


def test_export_is_counted_with_organization_and_year(app, org_id):
    assert _export(app, org_id, year=2026) == [(EVENT_EXPORT_CREATED, org_id, 2026)]


def test_person_export_is_indistinguishable_from_other_exports(app, org_id):
    """Neither the export type nor the person reaches the usage event."""
    events = _export(
        app, org_id, export_audit.EXPORT_PERSON, subject_type="customer", subject_id=12
    )

    assert events == [(EVENT_EXPORT_CREATED, org_id, None)]


def test_inline_qr_preview_is_not_counted(app, org_id):
    """Showing a QR code on screen is not an export."""
    assert _export(app, org_id, export_audit.EXPORT_TICKET_QR_PREVIEW) == []


def test_export_without_an_organization_in_the_token_is_not_counted(app, org_id):
    """Super admins and customer accounts export across organizations."""
    assert _export(app, None, export_audit.EXPORT_CUSTOMER_ACCOUNT_ADMIN) == []


def test_export_is_counted_when_the_log_line_fails(app, org_id):
    with mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")):
        assert len(_export(app, org_id)) == 1


def test_failing_count_neither_raises_nor_drops_the_log_line(app, org_id, caplog):
    with (
        mock.patch.object(UsageEventService, "log", side_effect=RuntimeError("broken")),
        caplog.at_level("INFO"),
    ):
        assert _export(app, org_id) == []
        assert _export(app, "not-a-uuid") == []

    logged = [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]
    assert len(logged) == 2


def test_unknown_organization_is_swallowed(app):
    assert _export(app, str(UUID(int=1))) == []
