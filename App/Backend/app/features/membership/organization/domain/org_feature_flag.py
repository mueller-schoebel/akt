"""Per-organization override of a global feature flag (#48).

Each overridable flag is a boolean ``app_settings`` row (the global value). One
more row per organization, keyed ``<flag>:<organization id>``, overrides it in
either direction; without that row the organization follows the global value.
So a feature can be piloted with single organizations while the global flag is
off, and switched off for one organization while it is on.

Rollout strategy: ``Docs/documentation/strategy/process/workflows/feature-rollout.md``. The
customer PWA is not listed here: ``organizations.pwa_enabled`` already is its
switch per organization.
"""

import uuid

from app import db
from app.features.membership.organization.domain.app_setting_model import AppSetting

XLSX_IMPORT_FLAG = "xlsx_import_enabled"

# Overridable flags with the value that applies while no global row exists.
# A new flag also belongs in APP_SETTINGS_ORG_OVERRIDE_FLAGS of the anonymizer
# (app/core/anonymize/config.py) and in the PII inventory.
ORG_FLAG_DEFAULTS: dict[str, bool] = {XLSX_IMPORT_FLAG: False}


def override_key(flag: str, organization_id: uuid.UUID | str) -> str:
    """Return the ``app_settings`` key of one organization's override.

    Args:
        flag: The global flag's key.
        organization_id: The organization's UUID.

    Returns:
        ``<flag>:<organization id>``.
    """
    return f"{flag}:{organization_id}"


class OrgFeatureFlag:
    """Reads and writes feature flags that an organization may override."""

    @staticmethod
    def is_enabled(flag: str, organization_id: uuid.UUID) -> bool:
        """Return whether a feature is on for an organization.

        Args:
            flag: A key of ``ORG_FLAG_DEFAULTS``.
            organization_id: The organization's UUID.

        Returns:
            The organization's override, else the global value.

        Raises:
            KeyError: If the flag is not overridable.
        """
        default = ORG_FLAG_DEFAULTS[flag]
        override = db.session.get(AppSetting, override_key(flag, organization_id))
        if override is None:
            return AppSetting.get_bool(flag, default=default)
        return _as_bool(override)

    @staticmethod
    def overrides(flag: str) -> dict[uuid.UUID, bool]:
        """Return every stored override of a flag, read with one query.

        Args:
            flag: The global flag's key.

        Returns:
            The override per organization id; organizations that follow the
            global value are missing.
        """
        prefix = override_key(flag, "")
        rows = AppSetting.query.filter(AppSetting.key.startswith(prefix, autoescape=True)).all()
        return {uuid.UUID(row.key.removeprefix(prefix)): _as_bool(row) for row in rows}

    @staticmethod
    def set_override(flag: str, organization_id: uuid.UUID, value: bool | None) -> bool | None:
        """Set or clear an organization's override and commit.

        Args:
            flag: A key of ``ORG_FLAG_DEFAULTS``.
            organization_id: The organization's UUID; the caller checks that it exists.
            value: The override, or None to follow the global value again.

        Returns:
            The previous override (None if there was none), for the audit log.

        Raises:
            KeyError: If the flag is not overridable.
        """
        if flag not in ORG_FLAG_DEFAULTS:
            raise KeyError(flag)
        key = override_key(flag, organization_id)
        row = db.session.get(AppSetting, key)
        previous = None if row is None else _as_bool(row)
        if value is not None:
            AppSetting.set_bool(key, value)
        elif row is not None:
            db.session.delete(row)
            db.session.commit()
        return previous

    @staticmethod
    def delete_overrides(organization_id: uuid.UUID) -> None:
        """Delete all overrides of an organization without committing.

        ``app_settings`` has no foreign key to ``organizations``, so the hard
        delete calls this in the transaction that removes the organization row.

        Args:
            organization_id: The organization's UUID.
        """
        keys = [override_key(flag, organization_id) for flag in ORG_FLAG_DEFAULTS]
        AppSetting.query.filter(AppSetting.key.in_(keys)).delete(synchronize_session=False)


def _as_bool(row: AppSetting) -> bool:
    return bool(row.value.lower() == "true")
