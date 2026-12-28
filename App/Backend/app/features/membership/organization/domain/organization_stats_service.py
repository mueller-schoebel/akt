"""Live-computed, DSGVO-safe aggregate statistics for a single organization.

Per Docs/documentation/specs/platform/auth/super-admin-dashboard.md §1: stats are always
computed fresh, per request, via the app's normal privileged per-org
connection (get_org_engine) — never the restricted super_admin_app role,
which has zero grants on any org_<uuid> schema and could not even COUNT
rows there. The DSGVO boundary for THIS feature is enforced at the
application layer instead: every query below is a COUNT/SUM/aggregate —
never a row-level SELECT or ORM model instance.
"""

from collections.abc import Sequence

from sqlalchemy import text

from app.core.shared.db.org_engine import get_org_engine
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class OrganizationStatsService:
    """Service for computing an organization's aggregate dashboard stats."""

    @staticmethod
    def get_stats(organization: Organization) -> dict:
        """Compute live aggregate stats for one organization.

        Args:
            organization: The organization to compute stats for.

        Returns:
            A dict with user_count, item_count (distinct prizes), prize_units (individual prizes), donor_count, customer_count,
            total_item_value, and years (distinct Item.year values present).
        """
        user_count = User.query.filter_by(
            organization_id=organization.id
        ).count()

        engine = get_org_engine(organization.id)
        with engine.connect() as conn:
            item_count = conn.execute(text("SELECT COUNT(*) FROM items")).scalar()
            prize_units = conn.execute(
                text("SELECT COALESCE(SUM(quantity), 0) FROM items")
            ).scalar()
            donor_count = conn.execute(text("SELECT COUNT(*) FROM donators")).scalar()
            customer_count = conn.execute(text("SELECT COUNT(*) FROM customer")).scalar()
            total_item_value = conn.execute(
                text("SELECT COALESCE(SUM(unit_price * quantity), 0) FROM items")
            ).scalar()
            years: Sequence[int] = conn.execute(
                text("SELECT DISTINCT year FROM items ORDER BY year")
            ).scalars().all()

        return {
            "user_count": user_count,
            "item_count": item_count,
            "prize_units": int(prize_units or 0),
            "donor_count": donor_count,
            "customer_count": customer_count,
            "total_item_value": float(total_item_value or 0),
            "years": list(years),
        }
