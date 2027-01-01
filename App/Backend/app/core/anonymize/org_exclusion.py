"""Remove organizations that are not mirrored (D17) from a staging database."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.anonymize import config

# Tables referencing an organization, children first. Extend when a new
# public table references organizations (see the how-to doc).
_ORG_REFERENCES = (
    "DELETE FROM user_permissions WHERE user_id IN "
    '(SELECT id FROM "user" WHERE organization_id = :o)',
    'DELETE FROM "user" WHERE organization_id = :o',
    "DELETE FROM customer_account_org_link WHERE organization_id = :o",
    "DELETE FROM usage_events WHERE org_id = :o",
    # Flag overrides, keyed "<flag>:<organization id>" (org_feature_flag.py).
    "DELETE FROM app_settings WHERE split_part(key, ':', 2) = :o",
    "DELETE FROM organizations WHERE id = :o",
)


def excluded_org_ids(conn: Connection) -> list[str]:
    """Return ids of organizations the configuration says must not be mirrored."""
    rows = conn.execute(text("SELECT id, deleted_at, is_demo FROM organizations"))
    return [
        str(org_id)
        for org_id, deleted_at, is_demo in rows
        if (deleted_at is not None and not config.MIRROR_SOFT_DELETED_ORGS)
        or (is_demo and not config.MIRROR_DEMO_ORGS)
    ]


def remove_organizations(conn: Connection, org_ids: list[str]) -> None:
    """Drop the schemas and delete all shared-table rows of the given organizations."""
    for org_id in org_ids:
        schema = "org_" + org_id.replace("-", "_")
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        for statement in _ORG_REFERENCES:
            conn.execute(text(statement), {"o": org_id})
