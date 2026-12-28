"""Donator logo upload/download/delete routes."""

import uuid

from flask import request, send_file
from flask_jwt_extended import get_jwt
from flask_restx import Resource

from app.core.config.constants import MULTIPART_OVERHEAD_BYTES
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.feature_permission import feature_permission_required
from app.core.shared.utils.request_body_limit import request_body_limit
from app.features.membership.donator.api.api_models import donator_response
from app.features.membership.donator.api.routes import donator_ns
from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.membership.donator.domain.logo_validation import MAX_LOGO_SIZE_BYTES

_LOGO_MIMETYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "svg": "image/svg+xml"}


@donator_ns.route("/<int:donator_id>/logo", strict_slashes=False)
@donator_ns.param("donator_id", "The donator identifier")
class DonatorLogo(Resource):
    """Upload, retrieve, or delete a donator's logo."""

    @donator_ns.doc("upload_donator_logo", security="jwt")
    @request_body_limit(MAX_LOGO_SIZE_BYTES + MULTIPART_OVERHEAD_BYTES)
    @donator_ns.marshal_with(donator_response)
    @feature_permission_required("donors")
    def post(self, donator_id):
        """Upload (or replace) a donator's logo."""
        file_storage = request.files.get("file")
        if file_storage is None:
            raise ValidationError("No file provided", error_code="donator.logo_invalid_format")
        organization_id = uuid.UUID(get_jwt()["organization_id"])
        return DonatorLogoService.upload_logo(donator_id, file_storage, organization_id)

    @donator_ns.doc("get_donator_logo", security="jwt")
    @feature_permission_required("donors")
    def get(self, donator_id):
        """Download a donator's logo file.

        Two layers of mitigation against a validated-but-still-scriptable
        SVG (see `DonatorLogoService.get_logo_path`'s docstring — format
        validation alone doesn't guarantee an SVG is free of `<script>`/
        `<foreignObject>`/`javascript:` content):

        1. SVG logos are always served with `as_attachment=True`, which
           stops a browser from rendering the SVG when this URL is opened
           directly (e.g. pasted into the address bar, or a future
           `window.open(logoUrl)`/download link). Raster formats (PNG/
           JPEG) can't carry active content, so they stay inline for the
           UI's `<img>`-style thumbnails.
        2. Every response (SVG and raster alike) carries a restrictive
           `Content-Security-Policy: default-src 'none'; sandbox` and
           `X-Content-Type-Options: nosniff`. `Content-Disposition` only
           matters for a direct browser navigation to this URL — it's
           silently discarded by the frontend's actual consumption path
           (`useDonatorLogo` fetches the bytes as a `Blob` via `fetch`/
           `axios` and renders them through `URL.createObjectURL` into an
           `<img src>`, which never executes SVG script regardless of
           headers). These headers are defense in depth for any *future*
           call site that renders the fetched bytes via `<object>`/
           `<embed>`/`window.open` instead of the current `<img>`-only
           pattern — without them, that future change would silently
           reintroduce stored XSS on this origin.
        """
        path = DonatorLogoService.get_logo_path(donator_id)
        ext = path.rsplit(".", 1)[-1].lower()
        response = send_file(
            path,
            mimetype=_LOGO_MIMETYPES.get(ext, "application/octet-stream"),
            as_attachment=(ext == "svg"),
        )
        response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @donator_ns.doc("delete_donator_logo", security="jwt")
    @donator_ns.response(204, "Logo deleted")
    @feature_permission_required("donors")
    def delete(self, donator_id):
        """Delete a donator's logo."""
        DonatorLogoService.delete_logo(donator_id)
        return "", 204
