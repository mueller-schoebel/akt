"""Cache-control helpers for responses that carry secrets or personal data."""

from flask import Response

NO_STORE_HEADERS: dict[str, str] = {"Cache-Control": "private, no-store"}
"""Headers forbidding any cache (browser or shared proxy) from keeping a response.

Pass as the third element of a Flask-RESTX ``(body, status, headers)``
tuple when the route returns a plain dict instead of a ``Response``.
"""


def no_store(response: Response) -> Response:
    """Mark `response` as never cacheable and return it.

    Use on every response that embeds a ticket's claim secret (claim URL,
    QR code, print-shop sheet): holding the secret lets anyone claim a
    still-blank ticket in the CustomerPWA.

    Args:
        response: The response to mark, typically from ``send_file``.

    Returns:
        The same response, with ``Cache-Control: private, no-store`` set.
    """
    response.headers.update(NO_STORE_HEADERS)
    return response
