"""Export schema for the per-person GDPR export (AT-207, Art. 15/20 DSGVO).

Each table that holds personal data about a customer or donor is listed once
with the columns that go into the export and the columns that are
deliberately left out (with the reason). `person_export_schema_test.py` fails
when a model column is in neither list, so a new (possibly personal) column
forces a conscious decision. The PII inventory under
`Docs/documentation/ops/security/pii-inventory/` is the reference for which
columns carry personal data.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.item.domain.item_model import Item

# 2: timestamps carry their UTC offset.
# 3: a customer export holds no organizer notes and only assignments of current draws.
EXPORT_SCHEMA_VERSION = 3


@dataclass(frozen=True)
class PersonExportTable:
    """Export decision for one table.

    Attributes:
        model: The SQLAlchemy model of the table.
        exported: Column keys included in the export, in output order.
        excluded: Column keys left out, mapped to the reason.
    """

    model: Any
    exported: tuple[str, ...]
    excluded: Mapping[str, str]


CUSTOMER = PersonExportTable(
    model=Customer,
    exported=(
        "id",
        "first_name",
        "last_name",
        "email",
        "phone",
        "street",
        "city",
        "postal_code",
        "pending_contact_change",
        "preferred_delivery_method",
        "data_origin",
        "created_at",
        "updated_at",
    ),
    excluded={
        "notes": "internal note of the organizer, not handed out",
        "portal_account_id": "technical link; exported as the portal_account section",
    },
)

DONATOR = PersonExportTable(
    model=Donator,
    exported=(
        "id",
        "name",
        "street",
        "house_number",
        "city",
        "postal_code",
        "phone",
        "email",
        "notes",
        "website_url",
        "raffle_items_on_single_day",
        "created_at",
        "updated_at",
    ),
    excluded={
        "logo_path": "server file path; only has_logo is exported, the file is not included"
    },
)

WINNING_NUMBER = PersonExportTable(
    model=WinningNumber,
    exported=("id", "number", "year", "created_at", "late_claimed_at"),
    excluded={
        "customer_id": "parent reference, implied by the export subject",
        "claim_secret_encrypted": "secret, never exported",  # nosec B105 - column name, not a credential
        "claim_secret_lookup_hash": "secret-derived, never exported",  # nosec B105 - column name, not a credential
    },
)

DRAW_ASSIGNMENT = PersonExportTable(
    model=DrawAssignment,
    exported=(
        "id",
        "draw_date",
        "winning_number",
        "quantity",
        "status",
        "delivery_method",
        "pending_change_request",
        "address_snapshot",
        "created_at",
    ),
    excluded={
        "draw_result_id": "technical key without personal meaning",
        "item_id": "technical key; the item name is exported instead",
        "block_id": "technical key; draw-time grouping only",
        "notes": "internal note of the organizer, not handed out",
    },
)

ITEM = PersonExportTable(
    model=Item,
    exported=(
        "id",
        "name",
        "quantity",
        "year",
        "unit_price",
        "raffle_start_day",
        "raffle_end_day",
        "raffle_as_single_block",
        "notes",
        "created_at",
        "updated_at",
    ),
    excluded={"donator_id": "parent reference, implied by the export subject"},
)

CUSTOMER_ACCOUNT = PersonExportTable(
    model=CustomerAccount,
    exported=(
        "id",
        "email",
        "first_name",
        "last_name",
        "notify_on_win",
        "notify_on_door_open",
        "created_at",
        "updated_at",
    ),
    excluded={
        "password_hash": "credential, never exported",  # nosec B105 - column name, not a credential
        "token_version": "session revocation counter (AT-348), no personal data",
    },
)

PUSH_SUBSCRIPTION = PersonExportTable(
    model=PushSubscription,
    exported=("user_agent", "created_at", "consent_timestamp"),
    excluded={
        "id": "technical key",
        "customer_account_id": "parent reference, implied by the export subject",
        "endpoint": "capability URL (secret), never exported",
        "p256dh": "encryption key, never exported",
        "auth": "encryption secret, never exported",
    },
)

PERSON_EXPORT_TABLES: tuple[PersonExportTable, ...] = (
    CUSTOMER,
    DONATOR,
    WINNING_NUMBER,
    DRAW_ASSIGNMENT,
    ITEM,
    CUSTOMER_ACCOUNT,
    PUSH_SUBSCRIPTION,
)
