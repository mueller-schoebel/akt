"""Routes for the DSAR (data subject access request) export — self-service and Super-Admin (DSGVO-15-20-01/02).

Split out of routes.py to keep every file under this repo's 200-line
convention — the self-service route is registered on customer_account_ns
via the import at the bottom of routes.py, mirroring contact_routes.py.
The admin route lives on its own namespace, registered in
app_factory_helpers.py's register_namespaces.
"""

import uuid

from flask_restx import Namespace, Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
    super_admin_required,
)
from app.core.shared.utils.client_rate_limit_key import client_rate_limit_key
from app.features.membership.auth.api.rate_limited_response import (
    rate_limited_response,
)
from app.features.membership.customer_account.api.api_models import (
    customer_account_ns,
)
from app.features.membership.customer_account.domain.data_subject_access_service import (
    DataSubjectAccessService,
)
from app.features.tombola.export.api.export_rate_limit import EXPORT_RATE_LIMIT
from app.features.tombola.export.domain.export_audit import (
    EXPORT_CUSTOMER_ACCOUNT_ADMIN,
    EXPORT_CUSTOMER_ACCOUNT_SELF,
    ExportSize,
    count_account_records,
    log_export_created,
)

# One budget per client for both account exports.
_limit_account_exports = limiter.shared_limit(
    EXPORT_RATE_LIMIT,
    scope="customer-account-export",
    key_func=client_rate_limit_key,
    on_breach=rate_limited_response,
)

customer_account_admin_ns = Namespace(
    "customer-accounts", description="Super-Admin CustomerAccount data-subject-request support"
)


@customer_account_ns.route("/export-me")
class CustomerAccountExportMe(Resource):
    """Self-service export of the account's personal data (DSGVO-15-20-01, Art. 15/20 DSGVO)."""

    @customer_account_ns.doc("export_customer_account_data", security="jwt")
    @customer_account_ns.response(409, "An organization could not be read", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @customer_account_required
    @_limit_account_exports
    def get(self):
        """Return the personal data held for the calling account, as JSON."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        data, org_ids = DataSubjectAccessService.export_account_data_with_org_ids(
            customer_account_id
        )
        _log_export(EXPORT_CUSTOMER_ACCOUNT_SELF, data, org_ids, customer_account_id)
        return data, 200


@customer_account_admin_ns.route("/<uuid:customer_account_id>/export")
@customer_account_admin_ns.param("customer_account_id", "The CustomerAccount's UUID")
class CustomerAccountAdminExport(Resource):
    """Admin-supported DSAR export for one CustomerAccount (DSGVO-15-20-02).

    Lets a Super-Admin fulfill a data-subject-access request received
    through a non-technical channel (e.g. email) without needing direct
    database access.
    """

    @customer_account_admin_ns.doc("export_customer_account_data_admin", security="jwt")
    @customer_account_admin_ns.response(403, "Super admin access required", error_model)
    @customer_account_admin_ns.response(404, "Account not found", error_model)
    @customer_account_admin_ns.response(409, "An organization could not be read", error_model)
    @customer_account_admin_ns.response(429, "Rate limit exceeded", error_model)
    @super_admin_required
    @_limit_account_exports
    def get(self, customer_account_id):
        """Return the personal data held for the given account, as JSON."""
        data, org_ids = DataSubjectAccessService.export_account_data_with_org_ids(
            customer_account_id
        )
        _log_export(EXPORT_CUSTOMER_ACCOUNT_ADMIN, data, org_ids, customer_account_id)
        return data, 200


def _log_export(
    export_type: str, data: dict, org_ids: list[uuid.UUID], customer_account_id: uuid.UUID
) -> None:
    """Write ``export.created`` (#1084) with the ids of the organizations the export covers."""
    log_export_created(
        export_type,
        lambda: ExportSize(count_account_records(data), subject_organization_ids=org_ids),
        subject_type="customer_account",
        subject_id=customer_account_id,
    )
