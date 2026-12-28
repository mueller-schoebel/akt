"""Pytest configuration for donator_import domain tests.

These tests are pure Python (no Flask/DB dependency), so we override
the global autouse fixture that would otherwise try to connect to the database.
"""

import pytest


@pytest.fixture(scope="function", autouse=True)
def cleanup_database():
    """
    Override the global autouse cleanup_database fixture.

    This fixture does nothing — it exists only to prevent the global
    cleanup_database fixture from running for pure parser tests that
    have no database dependency. By redefining it here with the same name,
    we shadow the global fixture.
    """
    yield
    # No cleanup needed for pure Python tests
