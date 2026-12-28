"""Tests for the cache-control helpers."""

from flask import Response

from app.core.shared.utils.http_cache import NO_STORE_HEADERS, no_store


def test_no_store_sets_private_no_store_and_returns_the_response():
    """The helper overrides any existing Cache-Control and returns the same object."""
    response = Response("secret", headers={"Cache-Control": "public, max-age=3600"})

    assert no_store(response) is response
    assert response.headers["Cache-Control"] == "private, no-store"


def test_no_store_headers_match_the_helper():
    """Tuple-returning routes and the helper send the same header."""
    assert NO_STORE_HEADERS == {"Cache-Control": "private, no-store"}
