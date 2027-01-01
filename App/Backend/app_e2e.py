"""E2E Test Entry Point for the Flask application.

Recreates the schema, seeds the default org + admin in the shared schema, then
provisions that org's dedicated Postgres schema and seeds the full business
dataset INTO it via an org-scoped session — exactly how the app serves
org-scoped requests. Seeding into the shared ``db.session`` (public schema)
would leave the per-org schema empty and every org-scoped read would 404.
"""
import os
from datetime import date

from app import create_app, db, limiter
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.membership.organization.domain.demo_seed_data import seed_demo_data
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
from scripts.seed import seed_admin

# Force testing configuration
os.environ['FLASK_ENV'] = 'testing'
# Whitelist E2E frontend origins for CORS
os.environ['CORS_ORIGINS'] = os.getenv('CORS_ORIGINS', '') + ',http://localhost:5179,http://127.0.0.1:5179'
app = create_app('testing')
# The login rate limit (DSGVO-32-03, "5 per 15 minutes") is meant to slow
# down brute-forcing in production, not to survive a whole Playwright run:
# every spec file's admin login shares one in-memory bucket for this one
# long-lived process, so later spec files start getting 429'd once earlier
# ones exhaust it. Pytest's own rate-limit tests (e.g. demo_routes_test.py)
# still run against `TestingConfig` with limiting enabled — this only
# disables it for the standalone E2E server. Set directly on the shared
# `limiter` rather than via app.config: `create_app()` already called
# `limiter.init_app(app)`, which reads (and fixes) `self.enabled` from
# config at that point — setting the config key afterward has no effect.
limiter.enabled = False

with app.app_context():
    # Recreate the shared schema (org/user metadata lives here).
    db.drop_all()
    db.create_all()

    # Admin + default org in the shared schema. Seeding failures run unguarded
    # on purpose: a failure must crash startup loudly so the E2E suite never
    # runs against a silently half-seeded database. Org must exist first —
    # seed_admin(organization) needs it to scope the admin user's org_id.
    default_org = Organization.get_or_create_default()
    seed_admin(default_org)

    # AT-304: a super admin so the a11y smoke can scan the Super Admin screen.
    # Same disposable per-run password as the org admin (see playwright.config.ts).
    super_admin = SuperAdmin(username="superadmin", email="superadmin@e2e.invalid")
    super_admin.set_password(os.environ["ADMIN_PASSWORD"])
    db.session.add(super_admin)
    db.session.commit()

    # Provision the org's dedicated Postgres schema (org_<uuid>) and seed the
    # full tombola dataset for the current year (the
    # year the app selects by default) into it through an org-scoped session —
    # same sequence as DemoOrgService/`seed_demo_data`.
    apply_org_migrations(default_org.id)
    org_session = get_org_session(default_org.id)
    try:
        seed_demo_data(org_session, date.today().year)
    finally:
        org_session.close()
    print("E2E database seeded successfully with full dataset.")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
