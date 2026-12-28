"""Super-Admin-only platform settings API routes.

Separate from ``routes.py``'s organization lifecycle routes — these guard
platform-level feature toggles (demo mode, Excel import, ...) rather than
individual organizations, but share the same ``super_admin_required`` gate
and error-handling pattern.
"""

from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.core.shared.jobs.demo_org_expiry import DEFAULT_DEMO_ORG_LIFETIME_MINUTES
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.demo_org_service import (
    DEMO_ORG_PWA_DEFAULT_KEY,
)

settings_ns = Namespace(
    "admin-settings", description="Super-Admin platform settings (demo feature toggle, etc.)"
)


@settings_ns.route("/demo-feature")
class DemoFeatureSetting(Resource):
    """Get and set the demo feature toggle (Super Admin only)."""

    @settings_ns.doc("get_demo_feature_setting", security="jwt")
    @settings_ns.response(200, "Demo feature setting retrieved")
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get the current demo feature toggle state.

        Returns the value of the ``demo_feature_enabled`` app setting,
        defaulting to ``True`` if never explicitly set.
        """
        demo_feature_enabled = AppSetting.get_bool("demo_feature_enabled", default=True)
        return {"demo_feature_enabled": demo_feature_enabled}, 200

    @settings_ns.doc("put_demo_feature_setting", security="jwt")
    @settings_ns.expect({"enabled": {"type": "boolean"}})
    @settings_ns.response(200, "Demo feature setting updated")
    @settings_ns.response(400, "Validation error", error_model)
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the demo feature toggle state.

        Accepts a JSON body with an ``enabled`` boolean field, updates
        the ``demo_feature_enabled`` app setting, and returns the new value.

        Raises:
            ValidationError: If ``enabled`` is missing or not a real
                boolean — ``expect()`` above is Swagger documentation only,
                Flask-RESTX does not enforce it at runtime, so a missing or
                malformed field must be checked explicitly rather than
                silently defaulting (a real gap found during AT-152's
                whole-branch review).
        """
        data = settings_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool):
            raise ValidationError("'enabled' must be a boolean", error_code="demo.enabled_field_invalid")  # noqa: TRY003
        enabled = data["enabled"]
        AppSetting.set_bool("demo_feature_enabled", enabled)
        return {"demo_feature_enabled": enabled}, 200


@settings_ns.route("/demo-org-lifetime")
class DemoOrgLifetimeSetting(Resource):
    """Get and set the demo org's expiry lifetime in minutes (Super Admin only)."""

    @settings_ns.doc("get_demo_org_lifetime_setting", security="jwt")
    @settings_ns.response(200, "Demo org lifetime setting retrieved")
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get the current demo org lifetime, in minutes.

        Returns the value of the ``demo_org_lifetime_minutes`` app setting,
        defaulting to 60 (the prior hardcoded 1h) if never explicitly set.
        """
        demo_org_lifetime_minutes = AppSetting.get_int(
            "demo_org_lifetime_minutes", default=DEFAULT_DEMO_ORG_LIFETIME_MINUTES
        )
        return {"demo_org_lifetime_minutes": demo_org_lifetime_minutes}, 200

    @settings_ns.doc("put_demo_org_lifetime_setting", security="jwt")
    @settings_ns.expect({"demo_org_lifetime_minutes": {"type": "integer"}})
    @settings_ns.response(200, "Demo org lifetime setting updated")
    @settings_ns.response(400, "Validation error", error_model)
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the demo org lifetime, in minutes.

        Accepts a JSON body with a ``demo_org_lifetime_minutes`` positive
        integer field, updates the setting, and returns the new value.

        Raises:
            ValidationError: If ``demo_org_lifetime_minutes`` is missing,
                not an int, or not positive — the expire-demo-org job
                (``app/core/shared/jobs/demo_org_expiry.py``) still only
                polls every 5 minutes, so a very short lifetime can leave a
                demo org live up to ~5 extra minutes past its nominal expiry.
        """
        data = settings_ns.payload or {}
        value = data.get("demo_org_lifetime_minutes")
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValidationError(  # noqa: TRY003
                "'demo_org_lifetime_minutes' must be a positive integer",
                error_code="demo_org_lifetime.minutes_field_invalid",
            )
        AppSetting.set_int("demo_org_lifetime_minutes", value)
        return {"demo_org_lifetime_minutes": value}, 200


@settings_ns.route("/demo-org-pwa-default")
class DemoOrgPwaDefaultSetting(Resource):
    """Get and set the start value of ``pwa_enabled`` for new demo orgs (Super Admin only)."""

    @settings_ns.doc("get_demo_org_pwa_default_setting", security="jwt")
    @settings_ns.response(200, "Demo org PWA default retrieved")
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get whether newly created demo orgs start with the customer PWA enabled.

        Returns the ``demo_org_pwa_default_enabled`` app setting, defaulting
        to ``True`` (the prior hardcoded behavior) if never explicitly set.
        """
        enabled = AppSetting.get_bool(DEMO_ORG_PWA_DEFAULT_KEY, default=True)
        return {"demo_org_pwa_default_enabled": enabled}, 200

    @settings_ns.doc("put_demo_org_pwa_default_setting", security="jwt")
    @settings_ns.expect({"enabled": {"type": "boolean"}})
    @settings_ns.response(200, "Demo org PWA default updated")
    @settings_ns.response(400, "Validation error", error_model)
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the start value of ``pwa_enabled`` for newly created demo orgs.

        Only affects demo orgs created afterwards; existing ones are unchanged.

        Raises:
            ValidationError: If ``enabled`` is missing or not a real boolean.
        """
        data = settings_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool):
            raise ValidationError(  # noqa: TRY003
                "'enabled' must be a boolean",
                error_code="demo_org_pwa_default.enabled_field_invalid",
            )
        enabled = data["enabled"]
        AppSetting.set_bool(DEMO_ORG_PWA_DEFAULT_KEY, enabled)
        return {"demo_org_pwa_default_enabled": enabled}, 200


@settings_ns.route("/xlsx-import")
class XlsxImportFeatureSetting(Resource):
    """Get and set the Excel donator-import feature toggle (Super Admin only)."""

    @settings_ns.doc("get_xlsx_import_setting", security="jwt")
    @settings_ns.response(200, "Xlsx import setting retrieved")
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get the current xlsx-import toggle state.

        Returns the value of the ``xlsx_import_enabled`` app setting,
        defaulting to ``False`` if never explicitly set.
        """
        xlsx_import_enabled = AppSetting.get_bool("xlsx_import_enabled", default=False)
        return {"xlsx_import_enabled": xlsx_import_enabled}, 200

    @settings_ns.doc("put_xlsx_import_setting", security="jwt")
    @settings_ns.expect({"enabled": {"type": "boolean"}})
    @settings_ns.response(200, "Xlsx import setting updated")
    @settings_ns.response(400, "Validation error", error_model)
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the xlsx-import toggle state.

        Accepts a JSON body with an ``enabled`` boolean field, updates
        the ``xlsx_import_enabled`` app setting, and returns the new value.
        """
        data = settings_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool):
            raise ValidationError("'enabled' must be a boolean", error_code="xlsx_import.enabled_field_invalid")  # noqa: TRY003
        enabled = data["enabled"]
        AppSetting.set_bool("xlsx_import_enabled", enabled)
        return {"xlsx_import_enabled": enabled}, 200
