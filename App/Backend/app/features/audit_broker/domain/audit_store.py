"""Key/value persistence of the audit broker state in ``app_settings`` (AT-310).

Per database by design: mirroring production into the test database wipes
every key here, which closes the window and drops the broker key (fail closed).
"""

from sqlalchemy import text

from app import db
from app.features.membership.organization.domain.app_setting_model import AppSetting

ORG_IDS = "audit_broker.org_ids"
SUPER_ADMIN_ID = "audit_broker.super_admin_id"
CUSTOMER_ID = "audit_broker.customer_id"


def get_value(key: str) -> str | None:
    """Return the stored value of ``key`` or None."""
    setting = db.session.get(AppSetting, key)
    return setting.value if setting is not None else None


def set_value(key: str, value: str | None) -> None:
    """Store (or with None delete) ``key``; the caller commits."""
    setting = db.session.get(AppSetting, key)
    if value is None:
        if setting is not None:
            db.session.delete(setting)
        return
    if setting is None:
        db.session.add(AppSetting(key=key, value=value))
    else:
        setting.value = value


def increment(key: str) -> int:
    """Atomically add 1 to the integer stored under ``key`` (created as 1) and commit.

    A single ``INSERT ... ON CONFLICT DO UPDATE ... RETURNING`` statement, so
    concurrent requests can never lose an increment.
    """
    value: str = db.session.execute(
        text(
            "INSERT INTO app_settings (key, value) VALUES (:key, '1') "
            "ON CONFLICT (key) DO UPDATE SET value = "
            "(CAST(app_settings.value AS INTEGER) + 1)::text RETURNING value"
        ),
        {"key": key},
    ).scalar_one()
    db.session.commit()
    return int(value)


def delete_prefix(prefix: str) -> None:
    """Delete every key starting with ``prefix``; the caller commits."""
    AppSetting.query.filter(AppSetting.key.startswith(prefix, autoescape=True)).delete(
        synchronize_session=False
    )


def sum_prefix(prefix: str) -> int:
    """Return the sum of the integer values of all keys starting with ``prefix``."""
    rows = AppSetting.query.filter(AppSetting.key.startswith(prefix, autoescape=True)).all()
    return sum(int(row.value) for row in rows)


def audit_org_ids() -> set[str]:
    """Return the ids of the organizations ``provision`` created (as strings)."""
    raw = get_value(ORG_IDS)
    return set(raw.split(",")) if raw else set()


def remember_audit_org(org_id) -> None:
    """Record an organization created by ``provision``; the caller commits."""
    ids = audit_org_ids() | {str(org_id)}
    set_value(ORG_IDS, ",".join(sorted(ids)))


def remember_audit_principal(key: str, principal_id) -> None:
    """Record the id of the audit super admin/customer account (``SUPER_ADMIN_ID``/``CUSTOMER_ID``); the caller commits."""
    set_value(key, str(principal_id))


def is_audit_principal_id(key: str, principal_id) -> bool:
    """Return True if ``principal_id`` is the audit principal recorded under ``key``."""
    stored = get_value(key)
    return stored is not None and stored == str(principal_id)
