"""System-health routes: upload capabilities and Super Admin ClamAV control."""

import logging

from flask_jwt_extended import get_jwt_identity
from flask_restx import Namespace, Resource, fields

from app import api, limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import login_required, super_admin_required
from app.features.system_health.domain.clamav_status import ClamavStatusService

logger = logging.getLogger(__name__)

system_ns = Namespace("system", description="System capabilities")
platform_clamav_ns = Namespace(
    "platform-clamav", description="ClamAV control (Super Admin)"
)

capabilities_response = api.model(
    "SystemCapabilities",
    {
        "logo_upload": fields.Boolean(
            description="Whether donator logo uploads can be virus-scanned right now"
        )
    },
)
clamav_status_response = api.model(
    "ClamavStatus",
    {
        "state": fields.String(description="ok | starting | down | unknown"),
        "reason": fields.String(
            description=(
                "container_missing | container_stopped | unhealthy | "
                "scanner_unreachable | docker_unavailable | null"
            )
        ),
    },
)


@system_ns.route("/capabilities")
class SystemCapabilities(Resource):
    """What the app can currently do (drives UI gating)."""

    @system_ns.doc("get_system_capabilities", security="jwt")
    @system_ns.response(200, "Capabilities", capabilities_response)
    @login_required
    def get(self):
        """Return feature availability for the current moment."""
        return {"logo_upload": ClamavStatusService.get_status().available}, 200


@platform_clamav_ns.route("", strict_slashes=False)
class ClamavStatusResource(Resource):
    """Current ClamAV status (Super Admin only)."""

    @platform_clamav_ns.doc("get_clamav_status", security="jwt")
    @platform_clamav_ns.response(200, "ClamAV status", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return state and diagnosed reason."""
        return ClamavStatusService.get_status(force=True).to_dict(), 200


def _log_action(action: str) -> None:
    logger.info("clamav %s requested by super admin %s", action, get_jwt_identity())


@platform_clamav_ns.route("/start")
class ClamavStart(Resource):
    """Start the ClamAV container (Super Admin only)."""

    @platform_clamav_ns.doc("start_clamav", security="jwt")
    @platform_clamav_ns.response(202, "Start requested", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @platform_clamav_ns.response(429, "Rate limit exceeded", error_model)
    @super_admin_required
    @limiter.limit("5 per minute")
    def post(self):
        """Start the container; returns the fresh status."""
        _log_action("start")
        return ClamavStatusService.start().to_dict(), 202


@platform_clamav_ns.route("/restart")
class ClamavRestart(Resource):
    """Restart the ClamAV container (Super Admin only)."""

    @platform_clamav_ns.doc("restart_clamav", security="jwt")
    @platform_clamav_ns.response(202, "Restart requested", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @platform_clamav_ns.response(429, "Rate limit exceeded", error_model)
    @super_admin_required
    @limiter.limit("5 per minute")
    def post(self):
        """Restart the container; returns the fresh status."""
        _log_action("restart")
        return ClamavStatusService.restart().to_dict(), 202
