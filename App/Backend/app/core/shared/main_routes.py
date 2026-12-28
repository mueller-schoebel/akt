"""Main routes for the application using Flask-RESTX."""

from flask_restx import Namespace, Resource
from sqlalchemy import text

from app import db
from app.core.shared.common_models import health_response

# Create namespace
main_ns = Namespace("main", description="Main operations")


@main_ns.route("/health")
class HealthCheck(Resource):
    """Health check endpoint."""

    @main_ns.doc("health_check")
    @main_ns.response(200, "Service is healthy", health_response)
    @main_ns.response(503, "Service is unhealthy", health_response)
    @main_ns.marshal_with(health_response)
    def get(self):
        """Get health check status verifying database connectivity."""
        try:
            db.session.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001
            return {"status": "unhealthy"}, 503
        return {"status": "healthy"}, 200
