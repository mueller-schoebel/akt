# ruff: noqa: E402
"""Public routes for customer-account registration, login, and winning-number claims."""

import uuid

from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.customer_portal.domain.delivery_preference_service import (
    DeliveryPreferenceService,
)
from app.features.customer_portal.domain.portal_assignment_service import (
    PortalAssignmentService,
)
from app.features.membership.customer_account.api.api_models import (
    assignment_change_model,
    assignment_response,
    auth_tokens_response,
    claim_model,
    claim_response,
    customer_account_ns,
    login_model,
    register_model,
)
from app.features.membership.customer_account.api.claim_validation import (
    validate_claim,
)
from app.features.membership.customer_account.api.customer_auth_cookies import (
    start_customer_session,
)
from app.features.membership.customer_account.api.registration_validation import (
    validate_registration,
)
from app.features.membership.customer_account.domain.claim_logging import (
    claim_failures_logged,
    log_claim_rate_limited,
)
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.customer_login_logging import (
    authenticate_customer_and_log,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


@customer_account_ns.route("/register")
class CustomerAccountRegister(Resource):
    """Register a new customer PWA account."""

    @customer_account_ns.doc("customer_account_register")
    @customer_account_ns.expect(register_model, validate=True)
    @customer_account_ns.response(201, "Account created", auth_tokens_response)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_ns.response(409, "Email already registered", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit("10 per minute")
    def post(self):
        """Register a new customer PWA account; access token in the body, refresh token as cookie."""
        data = customer_account_ns.payload or {}
        password = data.get("password", "")
        email = validate_registration(data.get("email", ""), password)

        account = CustomerAccountService.register(
            email=email,
            password=password,
            first_name=data.get("first_name"),
            last_name=data.get("last_name"),
        )
        return start_customer_session(account, 201)


@customer_account_ns.route("/login")
class CustomerAccountLogin(Resource):
    """Log in to an existing customer PWA account."""

    @customer_account_ns.doc("customer_account_login")
    @customer_account_ns.expect(login_model, validate=True)
    @customer_account_ns.response(200, "Login successful", auth_tokens_response)
    @customer_account_ns.response(401, "Invalid credentials", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit("10 per minute")
    def post(self):
        """Authenticate; access token in the body, refresh token as HttpOnly cookie (#996)."""
        data = customer_account_ns.payload or {}
        account = authenticate_customer_and_log(
            email=data.get("email", ""), password=data.get("password", "")
        )
        return start_customer_session(account, 200)


@customer_account_ns.route("/claim/<string:org_slug>")
@customer_account_ns.param("org_slug", "The organization's public slug")
class CustomerAccountClaim(Resource):
    """Link a winning number to the calling account via its claim_secret."""

    @customer_account_ns.doc("customer_account_claim", security="jwt")
    @customer_account_ns.expect(claim_model, validate=True)
    @customer_account_ns.response(200, "Claimed", claim_response)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_ns.response(404, "Not found", error_model)
    @customer_account_ns.response(409, "Already claimed", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @customer_account_required
    @limiter.limit("10 per minute", on_breach=log_claim_rate_limited)
    def post(self, org_slug: str):
        """Claim a winning number for the calling account.

        Body: `{"claim_secret": "<uuid>", "winning_number": <int>}` — both
        fields are required (HAP-22): the org comes from the URL, never a
        form field (see the design spec's usability decision). Optional
        `preferred_delivery_method` (HAP-44) is validated before the claim.
        Domain refusals and rate-limit hits log ``customer_claim.failed``
        (#1076); bodies refused by the schema validation above do not. The
        preference is saved after the claim, outside the logged block, so a
        failure there is never reported as a failed claim.
        """
        data = customer_account_ns.payload or {}
        preferred = data.get("preferred_delivery_method")
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        with claim_failures_logged(org_slug):
            claim_secret, raw_number = validate_claim(data)
            if preferred:
                DeliveryPreferenceService.validate(org_slug, preferred)
            wn = WinningNumberClaimService.claim_winning_number(
                customer_account_id=customer_account_id,
                org_slug=org_slug,
                claim_secret=str(claim_secret),
                expected_number=raw_number,
            )
        if preferred:
            DeliveryPreferenceService.set_preference(customer_account_id, org_slug, preferred)
        return {"number": wn.number, "year": wn.year}, 200


@customer_account_ns.route("/assignments/<string:org_slug>")
@customer_account_ns.param("org_slug", "The organization's public slug")
class CustomerAccountAssignments(Resource):
    """List the calling account's own prize assignments in one org."""

    @customer_account_ns.doc("customer_account_assignments", security="jwt")
    @customer_account_ns.marshal_list_with(assignment_response)
    @customer_account_required
    def get(self, org_slug: str):
        """Return every DrawAssignment linked to the calling account.

        Args:
            org_slug: The organization's public slug.
        """
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return PortalAssignmentService.list_my_assignments(
            customer_account_id=customer_account_id, org_slug=org_slug
        )


@customer_account_ns.route("/assignments/<string:org_slug>/<int:assignment_id>")
@customer_account_ns.param("org_slug", "The organization's public slug")
@customer_account_ns.param("assignment_id", "The DrawAssignment's id")
class CustomerAccountAssignmentChange(Resource):
    """Propose or apply a delivery-method/address change on one assignment."""

    @customer_account_ns.doc("customer_account_assignment_change", security="jwt")
    @customer_account_ns.expect(assignment_change_model, validate=True)
    @customer_account_ns.marshal_with(assignment_response)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_ns.response(404, "Not found", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def put(self, org_slug: str, assignment_id: int):
        """Apply the delivery-method change directly, or store it for review.

        See PortalAssignmentService.propose_change's docstring for the
        direct-edit-vs-pending-approval rule (delivery_method applies while
        "offen"; address changes always go through organizer review).
        """
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        changes = customer_account_ns.payload or {}
        return PortalAssignmentService.propose_change(
            customer_account_id=customer_account_id,
            org_slug=org_slug,
            assignment_id=assignment_id,
            changes=changes,
        )


# Import contact_routes, notification_preferences_routes, and
# cross_org_assignments_routes to register the Konto self-service /
# cross-org endpoints on this same namespace — split into their own files
# purely to keep every file under this repo's 200-line convention. The
# HAP-44 delivery routes live in customer_portal/api (see AB-2).
from app.features.customer_portal.api import account_delivery_routes  # noqa: F401, E402
from app.features.membership.customer_account.api import (  # noqa: F401
    account_deletion_routes,  # noqa: F401
    contact_routes,  # noqa: F401
    cross_org_assignments_routes,  # noqa: F401
    customer_session_routes,  # noqa: F401
    dsar_routes,  # noqa: F401
    logout_routes,  # noqa: F401
    notification_preferences_routes,  # noqa: F401
    organizations_routes,
)
