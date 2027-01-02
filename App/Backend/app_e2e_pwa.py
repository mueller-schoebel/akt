"""E2E Test Entry Point for the Customer PWA (HAP-37).

Sibling to `app_e2e.py` (the mainline Frontend's E2E entry point), kept as a
separate script rather than a shared parameter so the two apps' seed data
never has to agree on demo-clock state or CORS origins. Frontend's own E2E
suite (`App/Frontend`, port 5179) keeps using `app_e2e.py` untouched.

Does everything `app_e2e.py` does (recreate schema, seed default org +
admin, seed the full demo dataset for the current year into that org's schema), plus two
things the CustomerPWA's public-facing screens need that Frontend's admin
screens don't:

1. Marks the seeded org `is_demo=True` and pins its calendar-clock override
   to 10 December of the
   current year (`DemoCalendarClockService`) so `PublicCalendarScreen`'s
   door grid has a deterministic mix of open (days 1-10) and locked (11-24)
   doors regardless of the real wall-clock date the suite happens to run on.
2. Seeds one additional *unclaimed* (not part of the realistic 1-100 pool
   `seed_winning_numbers` generates, but within the year's highest number)
   WinningNumber with a fixed, known `claim_secret` — the CustomerPWA has no
   admin UI to generate/read a claim_secret, so `ClaimScreen`'s e2e spec
   needs one baked in at seed time to exercise the real claim flow.
"""
import os
from datetime import date

from app import create_app, db, limiter
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.organization.domain.demo_seed_data import seed_demo_data
from app.features.membership.organization.domain.organization_model import Organization
from scripts.seed import seed_admin

# Force testing configuration
os.environ['FLASK_ENV'] = 'testing'
# Whitelist the CustomerPWA E2E dev server origin for CORS (distinct port
# from Frontend's 5179 so both suites' `webServer`s can run independently).
os.environ['CORS_ORIGINS'] = os.getenv('CORS_ORIGINS', '') + ',http://localhost:5180,http://127.0.0.1:5180'
app = create_app('testing')
# See app_e2e.py's comment: rate limits (login, customer-account register/
# login, etc.) are meant for production, not a whole Playwright run sharing
# one in-memory bucket across every spec file in this one long-lived
# process. Set directly on `limiter` since `create_app()` already ran
# `limiter.init_app(app)`, which fixes `self.enabled` from config at that
# point — setting the config key afterward has no effect.
limiter.enabled = False

# Above the 1-100 range `seed_demo_data`'s `seed_winning_numbers` fills for the
# demo customers, so it can never collide with one of those (each
# `(number, year)` pair is unique), and at most the demo year's
# `highest_ticket_number` (200), because higher numbers can't be claimed.
E2E_CLAIM_NUMBER = 199
# Must be a valid UUID string — the claim endpoint parses it with
# `uuid.UUID(...)` before doing the hash lookup (`error_code=
# "winning_number.invalid_claim_secret"` otherwise).
E2E_CLAIM_SECRET = 'e2e00000-0000-0000-0000-000000000001'
# Mid-December: leaves both an "open" range (days 1-10) and a "locked" one
# (11-24) for PublicCalendarScreen's e2e spec to assert against.
# The app shows the current year, so data and clock follow it.
E2E_YEAR = date.today().year
E2E_SIMULATED_DATE = date(E2E_YEAR, 12, 10)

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

    # AC #1 of the demo calendar-clock feature restricts the override to the
    # singleton demo org (see admin_routes.py's `_require_demo_org`) — the
    # CustomerPWA doesn't call that admin endpoint at all (it has no admin
    # UI), but the underlying service enforces no such restriction, so
    # marking this org demo here is only to keep the two flags consistent
    # with what a real deployment would look like, not a functional
    # requirement for the override write below.
    default_org.is_demo = True
    db.session.commit()

    # Provision the org's dedicated Postgres schema (org_<uuid>) and seed the
    # full tombola dataset for the current year into it through an org-scoped session —
    # same sequence as DemoOrgService/`seed_demo_data`.
    apply_org_migrations(default_org.id)
    org_session = get_org_session(default_org.id)
    try:
        seed_demo_data(org_session, E2E_YEAR)

        org_session.add(
            WinningNumber(
                number=E2E_CLAIM_NUMBER,
                year=E2E_YEAR,
                customer_id=None,
                claim_secret=E2E_CLAIM_SECRET,
            )
        )
        org_session.commit()

        DemoCalendarClockService.set_simulated_date(org_session, E2E_SIMULATED_DATE)
    finally:
        org_session.close()
    print("E2E database seeded successfully with full dataset (CustomerPWA).")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
