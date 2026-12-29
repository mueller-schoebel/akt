"""``POST /api/demo/start`` — the demo-org "try it now" route (AT-152 Task 5, hardened).

This is the single deliberately unauthenticated, state-changing route in
this codebase (see ``Docs/documentation/specs/platform/demo-org.md`` §1/§8): no
JWT decorator guards it, because the click itself is the authentication.
Hardening (AT-152, see the demo-org spec's security notes):

- Off by default: needs ``DEMO_ENABLED`` (environment) AND the
  ``demo_feature_enabled`` AppSetting (see ``demo_feature.py``).
- The visitor gets the ``demo`` role, never ``admin``. Demo actions are limited
  to an explicit allowlist (``app/core/shared/utils/demo_access.py``).
- The access token is short-lived (capped at the demo org's remaining lifetime)
  and no refresh token is issued.
- Two rate limits, both configurable: per client (IPv4 address or IPv6 /64) and
  one global bucket, which counts successful starts only.
  Client IPs come from the socket peer, or from ``X-Forwarded-For`` only when
  the peer is in ``TRUSTED_PROXIES``.
- Every start, rejection and rate-limit hit is logged with client IP, org and outcome.
"""

from datetime import UTC, datetime, timedelta

from flask import current_app, request
from flask_restx import Namespace, Resource, fields

from app import api, limiter
from app.core.config.constants import (
    LOG_EVENT_DEMO_START,
    LOG_EVENT_DEMO_START_REJECTED,
)
from app.core.shared.common_models import error_model
from app.core.shared.exceptions import PermissionError
from app.core.shared.jobs.demo_org_expiry import DEFAULT_DEMO_ORG_LIFETIME_MINUTES
from app.core.shared.utils.client_rate_limit_key import client_rate_limit_key
from app.features.membership.auth.api.user_api_models import user_model
from app.features.membership.auth.domain.demo_token import mint_demo_access_token
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.demo_feature import (
    is_demo_feature_enabled,
)
from app.features.membership.organization.domain.demo_org_service import (
    DemoOrgService,
)

demo_ns = Namespace("demo", description="Unauthenticated demo-org access (AT-152)")

demo_start_response = api.model(
    "DemoStartResponse",
    {
        "message": fields.String(
            description="Success message", example="Demo session started"
        ),
        "access_token": fields.String(
            description="JWT access token (short-lived, no refresh token for demo sessions)"
        ),
        "user": fields.Nested(user_model),
        "demo_expires_at": fields.String(
            description=(
                "ISO timestamp of when the shared demo org is automatically "
                "hard-deleted (created_at + the configured "
                "demo_org_lifetime_minutes AppSetting) — used by the "
                "frontend's countdown banner."
            )
        ),
    },
)


demo_status_response = api.model(
    "DemoStatusResponse",
    {
        "enabled": fields.Boolean(
            description="Whether the demo feature is currently enabled"
        ),
    },
)


@demo_ns.route("/status")
class DemoStatus(Resource):
    """Publicly readable demo-feature toggle state (unauthenticated)."""

    @demo_ns.doc("get_demo_status")
    @demo_ns.response(200, "Demo feature status", demo_status_response)
    def get(self):
        """Return whether the demo feature is enabled (deployment flag AND runtime setting).

        Deliberately unauthenticated, unlike the Super-Admin-only
        ``GET /api/admin/settings/demo-feature`` — the login screen needs
        to know whether to show its "Demo ausprobieren" button BEFORE any
        user is authenticated, and a plain on/off flag is not sensitive
        information. ``POST /api/demo/start`` applies the same check itself.
        """
        return {"enabled": is_demo_feature_enabled()}, 200


@demo_ns.route("/start")
class StartDemo(Resource):
    """Log an anonymous visitor into the shared, singleton demo org as the restricted demo role."""

    @demo_ns.doc("start_demo")
    @demo_ns.response(200, "Demo session started", demo_start_response)
    @demo_ns.response(403, "Demo feature disabled", error_model)
    @demo_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit(
        lambda: current_app.config["DEMO_START_RATE_PER_IP"],
        key_func=client_rate_limit_key,
    )
    @limiter.limit(
        lambda: current_app.config["DEMO_START_RATE_GLOBAL"],
        key_func=lambda: "demo-start-global",
        deduct_when=lambda response: response.status_code == 200,
    )
    def post(self):
        """Get or create the singleton demo org and log the caller in as its demo user.

        No credentials are involved. The feature check comes first, before any
        org lookup or creation. The org's visitor user (role ``demo``, never
        an admin) gets a short-lived access token with no refresh token.

        Returns:
            tuple: JSON body with ``message``, ``access_token``, ``user`` and
            ``demo_expires_at``, and HTTP 200.

        Raises:
            PermissionError: The demo feature is off (error_code ``demo.feature_disabled``).
        """
        client_ip = request.remote_addr
        if not is_demo_feature_enabled():
            current_app.logger.warning(
                "Demo start rejected: feature disabled",
                extra={
                    "event": LOG_EVENT_DEMO_START_REJECTED,
                    "client_ip": client_ip,
                    "outcome": "disabled",
                },
            )
            raise PermissionError("Demo feature is disabled", error_code="demo.feature_disabled")

        organization = DemoOrgService.get_or_create_demo_org()
        user = DemoOrgService.get_demo_user(organization)

        lifetime_minutes = AppSetting.get_int(
            "demo_org_lifetime_minutes", default=DEFAULT_DEMO_ORG_LIFETIME_MINUTES
        )
        # organization.created_at is a naive datetime but always holds a UTC
        # value (datetime.now(UTC), round-tripped through Postgres without
        # tzinfo) — attach UTC explicitly so the serialized ISO string
        # carries a +00:00 offset, or a JS `new Date(...)` on the frontend
        # would misparse it as local time (a real bug found during review).
        demo_expires_at = organization.created_at.replace(tzinfo=UTC) + timedelta(
            minutes=lifetime_minutes
        )
        remaining = demo_expires_at - datetime.now(UTC)
        access_lifetime = min(
            timedelta(minutes=current_app.config["DEMO_ACCESS_TOKEN_MINUTES"]),
            max(remaining, timedelta(minutes=1)),
        )
        access_token = mint_demo_access_token(user, access_lifetime)

        current_app.logger.info(
            "Demo session started",
            extra={
                "event": LOG_EVENT_DEMO_START,
                "client_ip": client_ip,
                "org_id": str(organization.id),
                "outcome": "ok",
            },
        )

        body = {
            "message": "Demo session started",
            "access_token": access_token,
            "user": {
                **user.to_dict(),
                "is_demo_org": user.is_in_demo_org(),
                "currency": user.get_currency(),
                "pwa_enabled": user.is_pwa_enabled(),
            },
            "demo_expires_at": demo_expires_at.isoformat(),
        }
        return body, 200
