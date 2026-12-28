"""Flask-RESTX ``Api`` that leaves JWT failures to the app-level JWT error handlers."""

from flask_jwt_extended.exceptions import JWTExtendedException
from flask_restx import Api
from jwt.exceptions import PyJWTError

# Everything flask-jwt-extended registers an app-level ``errorhandler`` for:
# its own exceptions plus the PyJWT ones (expired signature, decode errors, ...).
JWT_EXCEPTION_TYPES = (JWTExtendedException, PyJWTError)


class JWTAwareApi(Api):
    """``Api`` that hands JWT exceptions to Flask's app-level error handlers.

    Flask-RESTX's own ``handle_error`` only defers to the app handlers when
    ``PROPAGATE_EXCEPTIONS`` is on (debug/testing). In production (gunicorn,
    no debug) it instead turns every exception it has no ``Api`` handler for
    into a generic HTTP 500, so a missing/invalid/expired/revoked token never
    reached the ``auth.token_*`` callbacks in ``jwt_error_handlers.py`` and the
    frontend got 500 instead of 401 (AT-332).
    """

    def handle_error(self, e):
        """Route JWT exceptions to the app's registered handlers, everything else as usual.

        Args:
            e: The exception raised while handling a Flask-RESTX route.

        Returns:
            The regular Flask-RESTX error response for non-JWT exceptions.

        Raises:
            Exception: JWT exceptions are re-raised on purpose. ``Api.error_router``
                catches that and falls back to Flask's original
                ``handle_user_exception``, which runs the app-level handlers
                (calling ``current_app.handle_user_exception`` here instead
                would recurse, since Flask-RESTX wraps it with the router).
        """
        if isinstance(e, JWT_EXCEPTION_TYPES):
            raise e
        return super().handle_error(e)
