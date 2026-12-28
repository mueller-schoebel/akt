"""Organization state counts for the Super-Admin platform panel (#1099, spec P1).

Counts only rows of the shared ``organizations`` table and the shared
``usage_events`` table: no org schema is opened and no tenant data is read.
Every figure is a platform-wide count of organizations, never a per-org value.

Demo organizations (``is_demo``) are counted on their own and left out of every
other figure (maintainer decision F1, 2026-12-09), so the main numbers show only
real customers of the platform. ``non_demo_org_ids`` is the shared filter for
the usage-event aggregates.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select

from app import db
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent


def non_demo_org_ids() -> Select[Any]:
    """Return a subquery of every non-demo organization id, live or soft-deleted.

    Returns:
        A ``SELECT organizations.id`` usable in ``UsageEvent.org_id.in_(...)``.
    """
    return select(Organization.id).where(Organization.is_demo.is_(False))


def count_organization_states(cutoff: datetime) -> dict[str, int]:
    """Count organizations per state.

    Args:
        cutoff: Start of the usage window; an organization with at least one
            usage event at or after it counts as active.

    Returns:
        A dict with ``created`` (non-demo organizations that exist, live or
        soft-deleted; hard-deleted ones are gone), ``active`` (live non-demo
        organizations with a usage event since ``cutoff``), ``soft_deleted``
        (non-demo organizations in the 30-day restore window) and ``demo``
        (demo organizations, counted only here).
    """
    created = _count(Organization.is_demo.is_(False))
    soft_deleted = _count(Organization.is_demo.is_(False), Organization.deleted_at.is_not(None))
    demo = _count(Organization.is_demo.is_(True))

    active = db.session.execute(
        select(func.count(func.distinct(UsageEvent.org_id)))
        .join(Organization, Organization.id == UsageEvent.org_id)
        .where(
            UsageEvent.created_at >= cutoff,
            Organization.is_demo.is_(False),
            Organization.deleted_at.is_(None),
        )
    ).scalar_one()

    return {"created": created, "active": active, "soft_deleted": soft_deleted, "demo": demo}


def _count(*conditions: Any) -> int:
    """Count organizations matching every condition.

    Args:
        *conditions: SQLAlchemy filter expressions on ``Organization``.

    Returns:
        The number of matching rows.
    """
    return db.session.execute(
        select(func.count()).select_from(Organization).where(*conditions)
    ).scalar_one()
