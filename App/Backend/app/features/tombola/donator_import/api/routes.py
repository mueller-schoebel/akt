"""Routes for the donator/item Excel import feature."""

from dataclasses import asdict
from uuid import UUID

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Namespace, Resource

from app.core.config.constants import MULTIPART_OVERHEAD_BYTES
from app.core.shared.exceptions import PermissionError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.request_body_limit import request_body_limit
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.tombola.donator_import.api.api_models import (
    import_commit_response,
    import_preview_response,
    import_status_response,
)
from app.features.tombola.donator_import.domain.import_service import ImportService
from app.features.tombola.donator_import.domain.xlsx_parser import (
    DraftDonator,
    DraftItem,
)

donator_import_ns = Namespace("donator-import", description="Donator/item Excel import")

# Hard cap on the uploaded workbook's size. An xlsx is a zip archive, so an
# unbounded read is a decompression-bomb vector; 10 MB is generously above any
# realistic donor spreadsheet. The global MAX_CONTENT_LENGTH (1 MiB) stays in
# force for every other route; preview and commit raise it for themselves
# with @request_body_limit (F-5). Werkzeug refuses a body above
# IMPORT_BODY_LIMIT_BYTES with 413 request.too_large; _read_upload checks the
# file itself against MAX_UPLOAD_BYTES (import.invalid_file).
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
IMPORT_BODY_LIMIT_BYTES = MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD_BYTES


def _is_feature_enabled() -> bool:
    """Return whether the import is on for the caller's organization (its override, else the global flag)."""
    return OrgFeatureFlag.is_enabled(XLSX_IMPORT_FLAG, UUID(get_jwt()["organization_id"]))


def _require_feature_enabled() -> None:
    """Raise PermissionError with error_code=import.feature_disabled unless the flag is on.

    Re-checked independently in both preview and commit — the frontend
    hiding the import button is a convenience, not the enforcement point.
    """
    if not _is_feature_enabled():
        raise PermissionError(  # noqa: TRY003
            "Excel import feature is disabled", error_code="import.feature_disabled"
        )


def _drafts_from_payload(donors_payload: list[dict]) -> list[DraftDonator]:
    """Rebuild DraftDonator/DraftItem objects from the commit request's JSON body.

    The payload is client-supplied (the preview response, after the admin's
    edits/deselections), so every shape assumption below can fail. Any
    structural problem — a missing key, a wrongly-typed number — is turned
    into the translated ``import.invalid_payload`` ValidationError instead of
    escaping as an untranslated 500.

    Raises:
        ValidationError: ``import.invalid_payload`` if the payload's shape or
            field types don't match the draft structure.
    """
    try:
        return [
            DraftDonator(
                name=str(d["name"]),
                email=d.get("email"),
                notes=d.get("notes"),
                items=[
                    DraftItem(
                        name=str(i["name"]),
                        quantity=int(i["quantity"]),
                        unit_price=float(i["unit_price"]),
                        notes=i.get("notes", ""),
                        raffle_start_day=int(i.get("raffle_start_day", 1)),
                        raffle_end_day=int(i.get("raffle_end_day", 24)),
                        value_missing=bool(i.get("value_missing", False)),
                        quantity_missing=bool(i.get("quantity_missing", False)),
                        merged_row_count=int(i.get("merged_row_count", 1)),
                        range_invalid=bool(i.get("range_invalid", False)),
                        name_too_long=bool(i.get("name_too_long", False)),
                    )
                    for i in d.get("items", [])
                ],
                name_too_long=bool(d.get("name_too_long", False)),
            )
            for d in donors_payload
        ]
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ValidationError("Malformed donor/item payload", error_code="import.invalid_payload") from e  # noqa: TRY003


def _read_upload() -> bytes:
    """Read the uploaded workbook, enforcing the extension and size limits.

    Raises:
        ValidationError: ``import.invalid_file`` if no file was sent, it isn't
            an ``.xlsx`` file, or it exceeds ``MAX_UPLOAD_BYTES``.
    """
    if "file" not in request.files:
        raise ValidationError("No file uploaded", error_code="import.invalid_file")  # noqa: TRY003

    upload = request.files["file"]
    filename = (upload.filename or "").lower()
    if not filename.endswith(".xlsx"):
        # The frontend's `accept='.xlsx'` is a convenience, not enforcement —
        # the spec lists a wrong extension as an `import.invalid_file` case.
        raise ValidationError("Uploaded file must be an .xlsx workbook", error_code="import.invalid_file")  # noqa: TRY003

    # The whole body is already bounded by @request_body_limit. Read one byte
    # past the cap to check the file alone: Content-Length would also count
    # the multipart boundaries and reject a file of exactly the cap.
    file_bytes: bytes = upload.read(MAX_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise ValidationError("Uploaded file is too large", error_code="import.invalid_file")  # noqa: TRY003
    return file_bytes


@donator_import_ns.route("/status", strict_slashes=False)
class DonatorImportStatus(Resource):
    """Org-readable state of the Super-Admin-owned xlsx-import feature flag."""

    @donator_import_ns.doc("get_donator_import_status", security="jwt")
    @donator_import_ns.response(200, "Import feature status", import_status_response)
    @feature_permission_required("donors")
    def get(self):
        """Return whether the Excel import feature is enabled for the caller's organization.

        Deliberately gated by the ``donors`` feature permission rather than
        ``@super_admin_required`` (which guards the
        ``GET/PUT /api/admin/settings/xlsx-import`` toggle): an org-admin needs
        to know whether to render the import button, and a plain on/off flag
        is not sensitive. The preview/commit routes re-check the same setting
        themselves, so this route is never the enforcement point.

        Returns:
            tuple: A JSON body with ``enabled``, and the HTTP status code 200.
        """
        return {"enabled": _is_feature_enabled()}, 200


@donator_import_ns.route("/preview", strict_slashes=False)
class DonatorImportPreview(Resource):
    """Parses an uploaded xlsx workbook without writing anything."""

    @donator_import_ns.doc("preview_donator_import", security="jwt")
    @request_body_limit(IMPORT_BODY_LIMIT_BYTES)
    @donator_import_ns.marshal_with(import_preview_response)
    @feature_permission_required("donors")
    def post(self):
        """Parse the uploaded workbook and return draft donors/items."""
        _require_feature_enabled()

        file_bytes = _read_upload()
        parsed = ImportService.preview(file_bytes)
        return {"donors": [asdict(d) for d in parsed.donors]}


@donator_import_ns.route("/commit", strict_slashes=False)
class DonatorImportCommit(Resource):
    """Writes a (possibly admin-edited) set of draft donors/items to the database."""

    @donator_import_ns.doc("commit_donator_import", security="jwt")
    @request_body_limit(IMPORT_BODY_LIMIT_BYTES)
    @donator_import_ns.marshal_with(import_commit_response)
    @feature_permission_required("donors")
    def post(self):
        """Commit the given draft donors/items for the given year."""
        _require_feature_enabled()

        data = request.json or {}
        donors_payload = data.get("donors")
        year = data.get("year")
        if not isinstance(donors_payload, list) or not donors_payload:
            raise ValidationError(  # noqa: TRY003
                "'donors' must be a non-empty list", error_code="import.invalid_payload"
            )
        if not isinstance(year, int):
            raise ValidationError(  # noqa: TRY003
                "'year' must be an integer", error_code="import.invalid_payload"
            )

        drafts = _drafts_from_payload(donors_payload)
        result = ImportService.commit(drafts, year=year)
        return {
            "donators_created": result.donators_created,
            "items_created": result.items_created,
        }
