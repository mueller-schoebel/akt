"""Service for the singleton demo organization's lookup/create/seed lifecycle."""

import secrets
import uuid
from datetime import UTC, datetime
from typing import cast

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.config.constants import DEMO_ROLE
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.demo_seed_data import (
    seed_demo_data,
)
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)

DEMO_ORG_PWA_DEFAULT_KEY = "demo_org_pwa_default_enabled"


class DemoOrgService:
    """Service for the singleton demo organization's lifecycle (AT-152).

    See ``Docs/documentation/specs/platform/demo-org.md`` §1-2 for the full design:
    at most one active (non-soft-deleted) demo org exists at any time,
    enforced at the database level by the ``ix_one_active_demo_org`` partial
    unique index (Task 1) rather than an application-level lock.
    """

    _MAX_RACE_RETRIES = 5

    @staticmethod
    def get_demo_user(organization: Organization) -> User:
        """Return the demo org's visitor user, never an org-admin row.

        Demo orgs created before the AT-152 hardening hold a ``role="admin"``
        user. Such a row is demoted to ``DEMO_ROLE`` here, and its
        ``token_version`` is bumped so every token it already issued
        (including long-lived refresh tokens) stops working.

        Args:
            organization: The active demo organization.

        Returns:
            User: The demo org's user, with role ``DEMO_ROLE``.

        Raises:
            RuntimeError: The demo org has no user at all (inconsistent state).
        """
        user = User.query.filter_by(organization_id=organization.id, role=DEMO_ROLE).first()
        if user is not None:
            return cast(User, user)
        legacy = User.query.filter_by(organization_id=organization.id).first()
        if legacy is None:
            raise RuntimeError("demo organization has no user")
        legacy.role = DEMO_ROLE
        legacy.token_version = (legacy.token_version or 0) + 1
        db.session.commit()
        return cast(User, legacy)

    @staticmethod
    def get_or_create_demo_org() -> Organization:
        """Get the active demo org, creating and seeding one if none exists.

        Thin wrapper bounding ``_attempt_get_or_create_demo_org``'s "rare
        double-race" retry to ``_MAX_RACE_RETRIES`` attempts. That retry was
        unbounded until a stale/duplicate ``is_demo`` row left behind by a
        failed caller elsewhere (e.g. a test whose own race-safety assertion
        failed, see ``demo_org_service_test.py``) turned "rare" into
        "every call, forever": each attempt found no winner, retried, found
        no winner again, recursing without end — CI observed this as an
        11-minute hang eating an entire job's timeout budget. See
        ``_attempt_get_or_create_demo_org`` for the actual logic.

        Returns:
            The active demo Organization, seeded with sample data if it was
            just created.
        """
        return DemoOrgService._attempt_get_or_create_demo_org(
            remaining_retries=DemoOrgService._MAX_RACE_RETRIES
        )

    @staticmethod
    def _attempt_get_or_create_demo_org(remaining_retries: int) -> Organization:
        """Get the active demo org, creating and seeding one if none exists.

        Race-safe by construction, not by assumption: if two callers both
        see no active demo org (``Organization.query.filter_by(is_demo=True,
        deleted_at=None).first()`` returns ``None`` for both) and both
        attempt to create one, the partial unique index on ``is_demo`` WHERE
        ``is_demo AND deleted_at IS NULL`` makes the second commit (setting
        ``is_demo=True``) raise ``IntegrityError``. That caller rolls back,
        then hard-deletes the org/schema/admin it just (successfully, per
        ``OrganizationService.create_organization``'s own commit)
        provisioned — otherwise the loser of the race would leave a real,
        fully-provisioned, ``is_demo=False`` organization behind forever,
        never cleaned up by anything. It then re-fetches and returns the
        winner's org instead of propagating the error — both callers end up
        with the SAME org, never a crash, never two demo orgs. See
        ``test_demo_org_service.py::test_concurrent_calls_produce_exactly_one_demo_org``
        for a concrete, barrier-synchronized proof (not just a code-review
        argument) that this actually holds under real concurrent access.

        Atomicity of org-creation-plus-seeding: if ``seed_demo_data`` raises
        partway through, the just-created Organization (and its schema, and
        its admin user) is hard-deleted before the exception is re-raised,
        rather than left behind half-seeded. This is a deliberately stricter
        contract than ``OrganizationService.create_organization`` itself
        applies to a normal org (whose docstring explicitly tolerates a
        schema-only orphan as "harmless" rather than rolling back): a demo
        org that occupies the one singleton slot but was never seeded would
        be a permanently broken, unrecoverable-except-by-a-human-noticing
        resource — nothing else in this codebase ever re-seeds an existing
        org, so it would sit there empty, indefinitely blocking every future
        visitor from getting the sample data the whole feature exists to
        showcase. Rolling back frees the slot immediately so the next
        request (or a retry) gets a real chance at a working, seeded demo.

        Args:
            remaining_retries: Retries left for the "double-race" branch
                below before giving up with a ``RuntimeError`` instead of
                recursing again — see ``get_or_create_demo_org``.

        Returns:
            The active demo Organization, seeded with sample data if it was
            just created.

        Raises:
            RuntimeError: The double-race retry budget was exhausted —
                something is persistently wrong (e.g. a stale ``is_demo``
                row left behind by another caller's failed cleanup), not a
                one-off collision worth retrying further.
        """
        existing = Organization.query.filter_by(is_demo=True, deleted_at=None).first()
        if existing is not None:
            return cast(Organization, existing)

        organization, demo_user = OrganizationService.create_organization(
            name="Demo Organisation",
            slug=f"demo-{uuid.uuid4().hex[:8]}",
            admin_username="demo-admin",
            admin_email="demo-admin@example.com",
            admin_password=secrets.token_urlsafe(24),
        )
        organization_id = organization.id

        try:
            organization.is_demo = True
            # The visitor principal is not an org admin: admin_required and the
            # admin bypass in feature_permission_required both check role == "admin",
            # so a demo token cannot reach admin routes (AT-152 hardening).
            demo_user.role = DEMO_ROLE
            # The demo org's whole purpose is to showcase the customer PWA
            # (HAP-49 introduced pwa_enabled as opt-in, defaulting to False),
            # so by default it starts enabled without a manual Super-Admin
            # toggle. The Super Admin can change that platform-wide start
            # value via the ``demo_org_pwa_default_enabled`` app setting
            # (AT-233); already-existing demo orgs are never touched.
            organization.pwa_enabled = AppSetting.get_bool(DEMO_ORG_PWA_DEFAULT_KEY, default=True)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            OrganizationDeletionService.hard_delete_organization(organization_id)
            winner = Organization.query.filter_by(is_demo=True, deleted_at=None).first()
            if winner is None:
                if remaining_retries <= 0:
                    raise RuntimeError(
                        "get_or_create_demo_org: exhausted retry budget "
                        "resolving the active demo org after repeated "
                        "create/delete races without ever finding a winner "
                        "— this is a persistent inconsistency (e.g. a stale "
                        "is_demo row), not the rare one-off collision this "
                        "retry exists for."
                    ) from None
                # Rare double-race: the org that won also got deleted in the
                # interim. Retry from scratch rather than violate this
                # method's non-Optional contract — matches this method's own
                # "race-safe by construction" design.
                return DemoOrgService._attempt_get_or_create_demo_org(
                    remaining_retries=remaining_retries - 1
                )
            return cast(Organization, winner)

        try:
            org_session = get_org_session(organization_id)
            try:
                seed_demo_data(org_session, datetime.now(UTC).year)
            finally:
                org_session.close()
        except Exception:
            OrganizationDeletionService.hard_delete_organization(organization_id)
            raise

        return organization
