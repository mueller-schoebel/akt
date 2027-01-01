"""Security event ``export.created`` for every successful export (#1084, SD-08).

A taken-over or malicious account pulls data out through the export routes.
Each successful export writes one ``export.created`` line, with ids and
counts only, as the signal for an outflow threshold:

- ``export_type``: one of the ``EXPORT_*`` names below (never URL text).
- ``record_count``: domain records that left the system, comparable across
  types: draw assignments, items or tickets of a sheet, QR codes, or the
  person, account, org-customer, winning-number, draw-assignment, item and
  push-subscription records of a JSON export. An empty export counts 0. The
  ticket list counts the rows of the returned page, not all matching tickets.
- ``row_count``: raw spreadsheet rows (header, title and total rows
  included; an empty sheet counts 1); None for non-spreadsheet exports.
- ``year``, ``variant``, ``subject_type``, ``subject_id``: optional context
  (the export's year, the draw-sheet type, the exported person's id).
- ``subject_organization_ids``: for account exports (no org in the JWT),
  the ids of the organizations whose data the export holds.
- ``actor_id``, ``principal_type``, ``organization_id``: from the verified
  JWT; ``organization_id`` is None for super admins and customer accounts.
- ``page``, ``per_page``, ``has_search``, ``has_status_filter``: only for the
  ticket list: the requested page and whether a filter was set, never its text.
- ``client_ip``: validated as in #1069 (``security_log_fields.client_ip``).

Screen views (``ticket_list``, ``ticket_qr_preview``) repeat the same records
during normal work, e.g. on every page change or search. They need a threshold
of their own: never add their ``record_count`` to that of the file exports.

Names, emails, slugs, winning numbers, claim secrets and download file
names are never logged. The route calls ``log_export_created`` after the
file or payload was built, so a refused or failed export logs nothing new
(it stays visible as ``api.error``/``api.request``). Counting, building
and writing the event all run inside ``emit_safely`` (the counts come in
as a callable): a logging failure never changes the response.

Independently of the log line, the export is counted as one person-free
usage event (organization, year, time) for the Super-Admin metrics page. The
export type and the exported person are deliberately not stored there. Not
counted: the ticket list and the QR preview (shown on screen, not exported), and exports by
super admins and customer accounts, which belong to no organization.
"""

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import UUID

from flask import current_app
from flask_jwt_extended import get_jwt

from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.features.membership.auth.domain.security_log_fields import (
    client_ip,
    emit_safely,
    principal_type_of,
)
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_EXPORT_CREATED,
    UsageEventService,
)
from app.features.tombola.export.domain.list_view import ListView
from app.features.tombola.export.domain.services import DRAW_SHEET_TYPES

EXPORT_DRAWS_ZIP = "draws_zip"
EXPORT_DRAW_SHEET = "draw_sheet"
EXPORT_PRINT_SHOP = "print_shop"
EXPORT_PRINT_SHOP_QR_ZIP = "print_shop_qr_zip"
EXPORT_TICKET_QR = "ticket_qr"
EXPORT_TICKET_QR_PREVIEW = "ticket_qr_preview"
EXPORT_TICKET_LIST = "ticket_list"
EXPORT_PERSON = "person"
EXPORT_CUSTOMER_ACCOUNT_SELF = "customer_account_self"
EXPORT_CUSTOMER_ACCOUNT_ADMIN = "customer_account_admin"

# Shown on screen: no usage event, and a threshold of their own (see module docstring).
_SCREEN_VIEWS = frozenset({EXPORT_TICKET_LIST, EXPORT_TICKET_QR_PREVIEW})


@dataclass(frozen=True)
class ExportSize:
    """How much an export holds; built lazily inside ``emit_safely``.

    Attributes:
        record_count: Domain records (see module docstring).
        row_count: Raw spreadsheet rows, or None.
        subject_organization_ids: Organizations an account export covers.
    """

    record_count: int
    row_count: int | None = None
    subject_organization_ids: Sequence[UUID] = field(default_factory=tuple)


def count_person_records(payload: dict[str, Any]) -> int:
    """Count the records of a per-person export (``PersonExportService``).

    Args:
        payload: The customer or donor export.

    Returns:
        int: The person, their winning numbers, draw assignments and items,
            and a linked portal account with its push subscriptions.
    """
    lists = ("winning_numbers", "draw_assignments", "items")
    count = 1 + sum(len(payload.get(key) or []) for key in lists)
    account = payload.get("portal_account")
    if account:
        count += 1 + len(account.get("push_subscriptions") or [])
    return count


def count_account_records(data: dict[str, Any]) -> int:
    """Count the records of a DSAR export (``DataSubjectAccessService``).

    Args:
        data: The account export.

    Returns:
        int: The account, its push subscriptions, and per organization the
            customer record with its winning numbers and draw assignments.
    """
    count = 1 + len(data["push_subscriptions"])
    for entry in data["organizations"]:
        customer = entry["customer"]
        if customer:
            count += 1 + len(customer.get("winning_numbers") or [])
            count += len(customer.get("draw_assignments") or [])
    return count


def log_export_created(
    export_type: str,
    size: Callable[[], ExportSize],
    *,
    year: int | None = None,
    variant: str | None = None,
    subject_type: str | None = None,
    subject_id: int | str | UUID | None = None,
    list_view: ListView | None = None,
) -> None:
    """Log and count one export of the calling principal; never raises.

    Must run inside a request whose JWT the route's auth decorator verified,
    after the export was built.

    Args:
        export_type: One of the ``EXPORT_*`` names of this module.
        size: Returns the export's counts; called inside ``emit_safely``.
        year: The exported tombola year, if the export is per year.
        variant: The draw-sheet id for ``draw_sheet``; dropped if unknown.
        subject_type: ``customer``, ``donor``, ``winning_number`` or ``customer_account``.
        subject_id: The exported person's, ticket's or account's id.
        list_view: The shown part of the list, for ``ticket_list``.
    """
    emit_safely(
        lambda: _write(export_type, size(), year, variant, subject_type, subject_id, list_view),
        LOG_EVENT_EXPORT_CREATED,
    )
    if export_type not in _SCREEN_VIEWS:
        emit_safely(lambda: _count(year), "usage_event")


def _count(year: int | None) -> None:
    """Store the usage event if the caller belongs to an organization."""
    organization_id = get_jwt().get("organization_id")
    if organization_id is not None:
        UsageEventService.log(EVENT_EXPORT_CREATED, UUID(str(organization_id)), year=year)


def _write(
    export_type: str,
    size: ExportSize,
    year: int | None,
    variant: str | None,
    subject_type: str | None,
    subject_id: int | str | UUID | None,
    list_view: ListView | None,
) -> None:
    claims = get_jwt()
    organization_id = claims.get("organization_id")
    current_app.logger.info(
        LOG_EVENT_EXPORT_CREATED,
        extra={
            "event": LOG_EVENT_EXPORT_CREATED,
            "export_type": export_type,
            "record_count": int(size.record_count),
            "row_count": None if size.row_count is None else int(size.row_count),
            "year": year,
            "variant": variant if variant in DRAW_SHEET_TYPES else None,
            "subject_type": subject_type,
            "subject_id": None if subject_id is None else str(subject_id),
            "subject_organization_ids": [str(i) for i in size.subject_organization_ids]
            or None,
            "actor_id": claims.get("sub"),
            "principal_type": principal_type_of(claims),
            "organization_id": None if organization_id is None else str(organization_id),
            "client_ip": client_ip(),
            **(asdict(list_view) if list_view else {}),
        },
    )
