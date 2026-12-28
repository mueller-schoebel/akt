"""Error-response hardening settings (F-8 of the 2026-12-05 security audit)."""


class ErrorResponseSettings:
    """Config mixin: what error responses may reveal."""

    # Flask-RESTX appends "did you mean ..." route templates to every 404 by
    # default, also to domain 404s (NotFoundError) on existing routes. That
    # leaks the route inventory even with Swagger off, so it is off in every
    # environment, production included.
    RESTX_ERROR_404_HELP = False
