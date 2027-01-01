"""Field rules of ``export.created`` (#1084): fixed variants, validated IP, counts, never raises."""

from unittest import mock
from uuid import UUID

from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.features.tombola.export.domain import export_audit
from app.features.tombola.export.domain.export_audit import ExportSize

ORG = "0b6c0e8e-0000-4000-8000-000000000001"


def _record(caplog):
    [record] = [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]
    return record


def _log(app, remote_addr, size=lambda: ExportSize(3, 5), **kwargs):
    claims = {"sub": "7", "organization_id": ORG}
    with (
        app.test_request_context("/", environ_base={"REMOTE_ADDR": remote_addr}),
        mock.patch.object(export_audit, "get_jwt", return_value=claims),
    ):
        export_audit.log_export_created(export_audit.EXPORT_DRAW_SHEET, size, year=2026, **kwargs)


def test_known_variant_and_valid_ip_are_logged(app, caplog):
    with caplog.at_level("INFO"):
        _log(app, "203.0.113.9", variant="shipping")

    record = _record(caplog)
    assert (record.variant, record.client_ip) == ("shipping", "203.0.113.9")
    assert (record.record_count, record.row_count) == (3, 5)
    assert (record.actor_id, record.principal_type, record.organization_id) == ("7", "user", ORG)
    assert record.subject_organization_ids is None


def test_unknown_variant_and_invalid_ip_are_dropped(app, caplog):
    """Values from the URL or a misconfigured proxy never reach the log line as free text."""
    with caplog.at_level("INFO"):
        _log(app, "evil\nhost", variant="../../etc/passwd\nfake=1")

    record = _record(caplog)
    assert record.variant is None
    assert record.client_ip is None


def test_subject_organization_ids_are_logged_as_strings(app, caplog):
    org_id = UUID(ORG)
    with caplog.at_level("INFO"):
        _log(app, "127.0.0.1", size=lambda: ExportSize(1, subject_organization_ids=[org_id]))

    assert _record(caplog).subject_organization_ids == [ORG]


def test_failure_while_counting_or_building_is_swallowed(app, caplog):
    def broken_count():
        raise TypeError("payload changed shape")

    with caplog.at_level("INFO"):
        _log(app, "127.0.0.1", size=broken_count)
        with (
            app.test_request_context("/"),
            mock.patch.object(export_audit, "get_jwt", side_effect=RuntimeError("no jwt")),
        ):
            export_audit.log_export_created(export_audit.EXPORT_PERSON, lambda: ExportSize(1))

    failed = [r for r in caplog.records if getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED]
    assert len(failed) == 2
    assert not [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


def test_person_and_account_counts_use_the_same_record_kinds():
    """Person record, its winning numbers, assignments and push subscriptions count alike in both JSON exports."""
    person = {
        "customer": {"first_name": "x"},
        "winning_numbers": [{}, {}],
        "draw_assignments": [{}],
        "portal_account": {"push_subscriptions": [{}]},
    }
    account = {
        "account": {},
        "organizations": [
            {"customer": {"winning_numbers": [{}, {}], "draw_assignments": [{}]}},
            {"customer": None},
        ],
        "push_subscriptions": [{}],
    }
    assert export_audit.count_person_records(person) == 1 + 2 + 1 + 1 + 1
    assert export_audit.count_account_records(account) == 1 + 1 + 1 + 2 + 1
    assert export_audit.count_person_records({"donor": {}, "items": []}) == 1
