# Test cases for tenant-route-without-guard (run: semgrep --test .semgrep/).
from flask_jwt_extended import jwt_required
from flask_restx import Resource

from app.core.shared.utils.auth import admin_required, login_required, super_admin_required
from app.core.shared.utils.customer_account_auth import customer_account_required
from app.core.shared.utils.feature_permission import feature_permission_required


@item_ns.route("/items")
class ItemList(Resource):
    # ruleid: tenant-route-without-guard
    @item_ns.doc("list_items")
    def get(self):
        return []

    # ok: tenant-route-without-guard
    @item_ns.doc("create_item")
    @feature_permission_required("items")
    def post(self):
        return {}

    # ok: tenant-route-without-guard
    @login_required
    @item_ns.response(200, "ok")
    def put(self):
        return {}

    # ok: tenant-route-without-guard
    def _helper(self):
        return None


@settings_ns.route("/settings")
class Settings(Resource):
    # ok: tenant-route-without-guard
    @admin_required
    def get(self):
        return {}

    # ok: tenant-route-without-guard
    @super_admin_required
    def delete(self):
        return {}

    # ruleid: tenant-route-without-guard
    def patch(self):
        return {}


@customer_account_ns.route("/me")
class Me(Resource):
    # ok: tenant-route-without-guard
    @customer_account_required
    def get(self):
        return {}


@auth_ns.route("/refresh")
class Refresh(Resource):
    # ok: tenant-route-without-guard
    @jwt_required(refresh=True)
    def post(self):
        return {}


@auth_ns.route("/login")
class Login(Resource):
    # ok: tenant-route-without-guard
    def post(self):
        return {}


# Same path as an allowlisted route, but a different namespace: not public.
@item_ns.route("/login")
class NotReallyLogin(Resource):
    # ruleid: tenant-route-without-guard
    def post(self):
        return {}


@customer_portal_ns.route("/calendar/<string:org_slug>")
class PublicCalendar(Resource):
    # ok: tenant-route-without-guard
    def get(self, org_slug):
        return {}


@customer_portal_ns.route("/winning-numbers/<string:org_slug>")
class PortalNumbers(Resource):
    # ruleid: tenant-route-without-guard
    def get(self, org_slug):
        return {}


def register(app):
    # ok: tenant-route-without-guard
    @app.route("/health")
    def health():
        return {}

    # ruleid: tenant-route-without-guard
    @app.route("/debug/dump")
    def dump():
        return {}
