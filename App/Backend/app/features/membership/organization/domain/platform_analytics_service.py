"""Live-computed, aggregate-only platform-wide analytics for the Super Admin dashboard (HAP-30).

Per Docs/documentation/specs/platform/auth/super-admin-dashboard.md §1: stats
are always computed fresh, per request, via the app's normal privileged
per-org connection (`get_org_engine`) — never the restricted
`super_admin_app` role, which has zero grants on any `org_<uuid>` schema.
The DSGVO boundary is enforced at the application layer: cross-org
correlation touches `portal_account_id` values internally (the only way to
tell whether the same account appears in more than one org), but the
response returned to the client is always a single aggregate rate, never a
row-level list of accounts or which orgs they're in.
"""

from collections import Counter
from collections.abc import Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.core.shared.db.org_engine import get_org_engine
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class PlatformAnalyticsService:
    """Computes platform-wide dashboard stats across every active organization."""

    @staticmethod
    def get_platform_stats() -> dict[str, Any]:
        """Compute live platform-wide aggregate stats.

        Returns:
            A dict with `total_customer_accounts` (global `CustomerAccount`
            count), `cross_org_customer_rate` (fraction, 0-1, of accounts
            linked to a `Customer` row in more than one live non-demo
            organization; demo organizations are skipped, F1 / #1099), and `active_web_push_subscribers` (global
            `PushSubscription` count — there is no separate mobile-push
            subscriber pool: Web Push delivered via the PWA's service
            worker is this product's only push mechanism).
        """
        total_customer_accounts = CustomerAccount.query.count()
        active_web_push_subscribers = PushSubscription.query.count()

        org_counts_per_account: Counter[str] = Counter()
        active_organizations = Organization.query.filter_by(deleted_at=None, is_demo=False).all()
        for organization in active_organizations:
            engine = get_org_engine(organization.id)
            try:
                with engine.connect() as conn:
                    account_ids: Sequence[Any] = (
                        conn.execute(
                            text(
                                "SELECT DISTINCT portal_account_id FROM customer "
                                "WHERE portal_account_id IS NOT NULL"
                            )
                        )
                        .scalars()
                        .all()
                    )
            except ProgrammingError:
                # This org's schema hasn't been migrated yet (e.g. the
                # app-factory's auto-bootstrapped default org, or a brand
                # new org mid-provisioning) — no customers to count there
                # yet, not a real error.
                continue
            org_counts_per_account.update(str(account_id) for account_id in account_ids)

        cross_org_accounts = sum(1 for count in org_counts_per_account.values() if count > 1)
        cross_org_customer_rate = (
            cross_org_accounts / total_customer_accounts if total_customer_accounts else 0.0
        )

        return {
            "total_customer_accounts": total_customer_accounts,
            "cross_org_customer_rate": cross_org_customer_rate,
            "active_web_push_subscribers": active_web_push_subscribers,
        }
