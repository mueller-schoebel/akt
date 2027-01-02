"""Audit log for super-admin actions on organizations (#1069, SD-07).

A taken-over super-admin account reaches every organization. Each lifecycle
action is written once, after it succeeded, as ``audit.super_admin_org_action``
with ids only: the acting super admin (``actor_id``), the affected
organization, the action and, for a new organization, the id of its first
admin. Switching the customer PWA on or off (``set_pwa_enabled``, #1076) or the
Excel-import override (``set_xlsx_import_override``, #48; None = follow the
global setting) adds the flag's ``previous_value`` and ``new_value``; it is
logged even when both are equal, so every use of the switch is visible. Organization names, slugs, usernames, emails and the temporary
password are never logged. Refused or failed requests log nothing new; they
stay visible as ``api.error`` and ``api.request``.
"""

from flask import current_app
from flask_jwt_extended import get_jwt

from app.core.config.constants import LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION
from app.features.membership.auth.domain.security_log_fields import (
    PRINCIPAL_SUPER_ADMIN,
    emit_safely,
)

ACTION_CREATE_ORGANIZATION = "create_organization"
ACTION_DELETE_ORGANIZATION = "delete_organization"
ACTION_RESTORE_ORGANIZATION = "restore_organization"
ACTION_SET_PWA_ENABLED = "set_pwa_enabled"
ACTION_SET_XLSX_IMPORT_OVERRIDE = "set_xlsx_import_override"


def log_super_admin_org_action(
    action: str,
    organization_id,
    admin_id: int | None = None,
    *,
    switch: tuple[bool | None, bool | None] | None = None,
) -> None:
    """Write one ``audit.super_admin_org_action`` event for the calling super admin.

    Must run inside a request whose JWT ``super_admin_required`` already verified.
    Never raises: the action is already committed, so a logging failure must not
    turn its response into an error.

    Args:
        action: One of the ``ACTION_*`` names of this module.
        organization_id: The affected organization's id (UUID).
        admin_id: The first admin's id when an organization was created, else None.
        switch: For a switch action, the flag's value before and after; else None (not logged).
    """
    emit_safely(
        lambda: _write(action, organization_id, admin_id, switch),
        LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION,
    )


def _write(
    action: str, organization_id, admin_id: int | None, switch: tuple[bool | None, bool | None] | None
) -> None:
    values = {} if switch is None else {"previous_value": switch[0], "new_value": switch[1]}
    current_app.logger.info(
        LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION,
        extra={
            "event": LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION,
            "actor_id": get_jwt().get("sub"),
            "principal_type": PRINCIPAL_SUPER_ADMIN,
            "organization_id": str(organization_id),
            "target_id": admin_id,
            "action": action,
            **values,
        },
    )


def organization_created(organization_id, admin_id: int) -> None:
    """Audit ``POST /organizations``: the new organization and the id of its first admin.

    Args:
        organization_id: The new organization's id.
        admin_id: The id of the organization's first admin.
    """
    log_super_admin_org_action(ACTION_CREATE_ORGANIZATION, organization_id, admin_id=admin_id)


def organization_deleted(organization_id) -> None:
    """Audit ``DELETE /organizations/<id>`` (soft delete, or hard delete of the demo org).

    Args:
        organization_id: The deleted organization's id.
    """
    log_super_admin_org_action(ACTION_DELETE_ORGANIZATION, organization_id)


def organization_restored(organization_id) -> None:
    """Audit ``POST /organizations/<id>/restore``.

    Args:
        organization_id: The restored organization's id.
    """
    log_super_admin_org_action(ACTION_RESTORE_ORGANIZATION, organization_id)


def pwa_enabled_set(organization_id, previous_value: bool, new_value: bool) -> None:
    """Audit ``PUT /organizations/<id>/pwa-enabled`` with the flag's old and new value.

    Args:
        organization_id: The organization whose customer PWA was switched.
        previous_value: ``pwa_enabled`` before the request.
        new_value: ``pwa_enabled`` after the request.
    """
    log_super_admin_org_action(
        ACTION_SET_PWA_ENABLED,
        organization_id,
        switch=(previous_value, new_value),
    )


def xlsx_import_override_set(organization_id, previous_value: bool | None, new_value: bool | None) -> None:
    """Audit ``PUT /organizations/<id>/xlsx-import`` with the old and new override.

    Args:
        organization_id: The organization whose override was switched.
        previous_value: The override before the request; None means the global setting applied.
        new_value: The override after the request; None means the global setting applies.
    """
    log_super_admin_org_action(
        ACTION_SET_XLSX_IMPORT_OVERRIDE,
        organization_id,
        switch=(previous_value, new_value),
    )
