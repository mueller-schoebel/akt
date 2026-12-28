"""Flask-Babel configuration and initialization for i18n support.

This module sets up the localization infrastructure for the application:
- Initializes Flask-Babel extension
- Configures supported locales and default locale
"""

from flask import request
from flask_babel import Babel

# Supported locales
SUPPORTED_LOCALES = ["de", "en"]
DEFAULT_LOCALE = "de"


def get_locale() -> str:
    """Determine the best match for supported languages from request headers or query params.

    Returns:
        Best match language code or default locale.
    """
    lang = request.args.get("lang") or request.args.get("locale")
    if lang in SUPPORTED_LOCALES:
        return lang
    return request.accept_languages.best_match(SUPPORTED_LOCALES) or DEFAULT_LOCALE


babel = Babel(locale_selector=get_locale)


def init_babel(app) -> None:
    """Initialize Flask-Babel with the application.

    Args:
        app: Flask application instance
    """
    app.config["BABEL_DEFAULT_LOCALE"] = DEFAULT_LOCALE
    app.config["BABEL_SUPPORTED_LOCALES"] = SUPPORTED_LOCALES
    babel.init_app(app)
