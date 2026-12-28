"""Effective demo-feature switch: deployment flag AND runtime AppSetting (AT-152 hardening).

Two independent switches must both be on before any demo session can start:

1. ``DEMO_ENABLED`` (environment, default off). A deployment must opt in, so a
   fresh production database with no ``app_settings`` row can never expose the
   demo, and a database restore cannot re-enable it.
2. ``AppSetting`` ``demo_feature_enabled`` (runtime, Super Admin toggle,
   default on when no row exists). Lets an operator switch the demo off
   without a redeploy.

``GET /api/demo/status`` and ``POST /api/demo/start`` both use this function,
so the login-screen button and the server-side gate can never disagree.
"""

import uuid

from flask import current_app

from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import Organization


def is_demo_org(org_id: uuid.UUID) -> bool:
    """Return whether an organization is the demo org (its outbound effects are always suppressed).

    Args:
        org_id: The organization's UUID.

    Returns:
        bool: True if the organization exists and is a demo org.
    """
    from app import db

    return bool(db.session.query(Organization.is_demo).filter(Organization.id == org_id).scalar())


def is_demo_feature_enabled() -> bool:
    """Return True only if the deployment flag and the runtime setting are both on.

    Returns:
        bool: Whether a demo session may be started right now.
    """
    if not current_app.config.get("DEMO_ENABLED", False):
        return False
    return AppSetting.get_bool("demo_feature_enabled", default=True)
