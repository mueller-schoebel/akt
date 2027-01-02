"""Tests for PlatformAnalyticsService.get_platform_stats."""

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.organization.domain.platform_analytics_service import (
    PlatformAnalyticsService,
)


class TestGetPlatformStats:
    """Test cases for PlatformAnalyticsService.get_platform_stats."""

    def test_counts_total_customer_accounts(self, app):
        """total_customer_accounts reflects the real global count."""
        with app.app_context():
            CustomerAccountService.register(email="a@example.com", password="SecurePass123!")
            CustomerAccountService.register(email="b@example.com", password="SecurePass123!")

            stats = PlatformAnalyticsService.get_platform_stats()

            assert stats["total_customer_accounts"] == 2

    def test_counts_active_web_push_subscribers(self, app):
        """active_web_push_subscribers reflects the real global count."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="a@example.com", password="SecurePass123!"
            )
            db.session.add(
                PushSubscription(
                    customer_account_id=account.id,
                    endpoint="https://push.example.com/1",
                    p256dh="key1",
                    auth="auth1",
                )
            )
            db.session.commit()

            stats = PlatformAnalyticsService.get_platform_stats()

            assert stats["active_web_push_subscribers"] == 1

    def test_cross_org_rate_counts_accounts_linked_in_multiple_orgs(self, app):
        """An account with Customer rows in two orgs counts toward the cross-org rate."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="a@example.com", password="SecurePass123!"
            )
            solo_account = CustomerAccountService.register(
                email="b@example.com", password="SecurePass123!"
            )

            org_a, _ = OrganizationService.create_organization(
                name="Org A",
                slug="org-a",
                admin_username="admin-a",
                admin_email="admin-a@test.example.com",
                admin_password="AdminPass123!",
            )
            org_b, _ = OrganizationService.create_organization(
                name="Org B",
                slug="org-b",
                admin_username="admin-b",
                admin_email="admin-b@test.example.com",
                admin_password="AdminPass123!",
            )

            session_a = get_org_session(org_a.id)
            session_a.add(
                Customer(first_name="A", last_name="A", portal_account_id=account.id)
            )
            session_a.commit()
            session_a.close()

            session_b = get_org_session(org_b.id)
            session_b.add(
                Customer(first_name="A", last_name="A", portal_account_id=account.id)
            )
            session_b.add(
                Customer(first_name="B", last_name="B", portal_account_id=solo_account.id)
            )
            session_b.commit()
            session_b.close()

            stats = PlatformAnalyticsService.get_platform_stats()

            assert stats["total_customer_accounts"] == 2
            # Only `account` appears in both org_a and org_b.
            assert stats["cross_org_customer_rate"] == 0.5

            self._cleanup_org(org_a)
            self._cleanup_org(org_b)

    def test_cross_org_rate_skips_demo_orgs(self, app):
        """A demo org's customers don't make an account cross-org (F1, #1099)."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="a@example.com", password="SecurePass123!"
            )
            orgs = []
            for slug in ("org-real", "org-demo"):
                org, _ = OrganizationService.create_organization(
                    name=slug,
                    slug=slug,
                    admin_username=f"admin-{slug}",
                    admin_email=f"admin-{slug}@test.example.com",
                    admin_password="AdminPass123!",
                )
                session = get_org_session(org.id)
                session.add(Customer(first_name="A", last_name="A", portal_account_id=account.id))
                session.commit()
                session.close()
                orgs.append(org)
            orgs[1].is_demo = True
            db.session.commit()

            stats = PlatformAnalyticsService.get_platform_stats()

            assert stats["total_customer_accounts"] == 1
            assert stats["cross_org_customer_rate"] == 0.0

            for org in orgs:
                self._cleanup_org(org)

    def test_zero_customer_accounts_returns_zero_rate(self, app):
        """No CustomerAccounts at all doesn't divide by zero."""
        with app.app_context():
            stats = PlatformAnalyticsService.get_platform_stats()

            assert stats["total_customer_accounts"] == 0
            assert stats["cross_org_customer_rate"] == 0.0

    @staticmethod
    def _cleanup_org(org):
        """Drop a test org's schema, dispose its engine, and delete its row."""
        from sqlalchemy import text

        schema_name = org.schema_name
        engine = get_org_engine(org.id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(org.id)
        User.query.filter_by(organization_id=org.id).delete()
        db.session.delete(org)
        db.session.commit()
