"""Service for an organization's deletion/retention lifecycle.

Split out of ``organization_service.py`` (which keeps creation/listing) to
stay under this project's 200-line-per-file convention — the two are
still one conceptual "organization lifecycle" area, just separated by
create vs. delete/retain to keep each file a manageable size.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy import select, text

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_version import revoke_org_user_tokens
from app.features.membership.auth.domain.user_model import User
from app.features.membership.donator.domain.logo_cleanup import remove_org_logos
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.org_feature_flag import OrgFeatureFlag
from app.features.membership.organization.domain.organization_model import (
    Organization,
)

DEFAULT_ORG_RETENTION_DAYS = 30


class OrganizationDeletionService:
    """Service class for organization soft/hard-delete and retention lookups."""

    @staticmethod
    def soft_delete_organization(organization_id: uuid.UUID) -> Organization:
        """Soft-delete an organization: sets deleted_at, leaves its schema untouched.

        Args:
            organization_id: The organization's UUID.

        Returns:
            The updated Organization.

        Raises:
            NotFoundError: If no organization with this id exists.
            ValidationError: If the organization is already soft-deleted —
                re-deleting would silently reset the 30-day restore window,
                which is never the intent of a repeated delete click.
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")
        if organization.deleted_at is not None:
            raise ValidationError("Organization is already deleted", error_code="organization.already_deleted")

        organization.deleted_at = datetime.now(UTC).replace(tzinfo=None)
        revoke_org_user_tokens(organization.id)  # AT-348: a restore must not revive old sessions
        db.session.commit()
        return organization

    @staticmethod
    def restore_organization(organization_id: uuid.UUID) -> Organization:
        """Restore a soft-deleted organization, if still within the 30-day window.

        Args:
            organization_id: The organization's UUID.

        Returns:
            The updated Organization.

        Raises:
            NotFoundError: If no organization with this id exists.
            ValidationError: If the organization isn't currently deleted, or
                the retention window (Super-Admin-configurable, AT-216) has
                already elapsed (checked here at restore time — not solely
                relied upon via scheduler timing, since the scheduler may
                not have run yet).
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")
        if organization.deleted_at is None:
            raise ValidationError("Organization is not deleted", error_code="organization.not_deleted")
        retention_days = AppSetting.get_int("org_retention_days", default=DEFAULT_ORG_RETENTION_DAYS)
        if datetime.now(UTC).replace(tzinfo=None) - organization.deleted_at > timedelta(days=retention_days):
            raise ValidationError("Restore window has expired", error_code="organization.restore_window_expired")

        organization.deleted_at = None
        db.session.commit()
        return organization

    @staticmethod
    def delete_organization(organization_id: uuid.UUID) -> dict:
        """Delete an organization via the Super Admin's manual delete action.

        The demo org (AT-152) is hard-deleted immediately rather than
        soft-deleted — there is nothing in disposable demo/sample data
        worth a 30-day review window, and immediate hard-delete matches
        the policy the 24h auto-expiry job already applies (see
        ``app/core/shared/jobs/demo_org_expiry.py``), so manual and
        automatic demo-org deletion now behave identically. Every other
        organization still goes through the standard soft-delete
        lifecycle (30-day restore window, unchanged).

        Args:
            organization_id: The organization's UUID.

        Returns:
            A plain dict describing the deleted organization. For a
            hard-deleted demo org this is a snapshot taken BEFORE
            deletion (the row no longer exists to serialize afterward);
            for a regular org it's the now-soft-deleted Organization's
            ``to_dict()``.

        Raises:
            NotFoundError: If no organization with this id exists.
            ValidationError: If a non-demo organization is already
                soft-deleted (see ``soft_delete_organization``).
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")

        if organization.is_demo:
            # Capture the snapshot BEFORE hard-deleting: once the row is
            # gone, this ORM object may be expired/detached and unsafe to
            # read from further.
            snapshot = organization.to_dict()
            OrganizationDeletionService.hard_delete_organization(organization_id)
            return snapshot

        return OrganizationDeletionService.soft_delete_organization(organization_id).to_dict()

    @staticmethod
    def hard_delete_organization(organization_id: uuid.UUID) -> None:
        """Permanently delete an organization: its users, logo files, schema and rows.

        Ordered so a failure at any step leaves the organization row in place
        and the call safe to repeat (the expiry/retention jobs retry it):
        (1) users and their revoked tokens, commit; (2) logo folder; (3) schema
        (``IF EXISTS``); (4) organization row and flag overrides, commit. A schema dropped earlier
        leaves a schema-less shell on failure (reused by ``/api/demo/start``).

        Idempotent: if another gunicorn worker's scheduler already deleted the
        organization this is a silent no-op, not coordinated via a lock.

        Args:
            organization_id: The organization's UUID.

        Note:
            ``user.organization_id`` and ``token_blacklist.user_id`` have no
            ``ON DELETE CASCADE`` (verified against real Postgres).
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            return

        stored_id, schema_name = organization.id, organization.schema_name
        org_user_ids = select(User.id).where(User.organization_id == organization_id)
        try:
            TokenBlacklist.query.filter(TokenBlacklist.user_id.in_(org_user_ids)).delete(
                synchronize_session=False
            )
            User.query.filter_by(organization_id=organization_id).delete()
            db.session.commit()
            remove_org_logos(stored_id)
            try:
                with get_org_engine(organization_id).connect() as conn:
                    conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
                    conn.commit()
            finally:
                dispose_org_engine(organization_id)
            OrgFeatureFlag.delete_overrides(stored_id)
            db.session.delete(organization)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    @staticmethod
    def find_organizations_pending_hard_delete(retention_days: int | None = None) -> list[Organization]:
        """Return soft-deleted organizations whose retention window has elapsed.

        Args:
            retention_days: Overrides the configured window, for the preview (AT-216).

        Returns:
            Organizations with deleted_at set more than ``org_retention_days``
            (AT-216, default 30) days ago — consumed by the APScheduler job.
        """
        if retention_days is None:
            retention_days = AppSetting.get_int("org_retention_days", default=DEFAULT_ORG_RETENTION_DAYS)
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=retention_days)
        return cast(
            "list[Organization]",
            Organization.query.filter(
                Organization.deleted_at.isnot(None),
                Organization.deleted_at < cutoff,
            ).all(),
        )
