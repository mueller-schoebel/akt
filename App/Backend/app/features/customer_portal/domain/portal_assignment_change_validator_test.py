"""Tests for portal_assignment_change_validator."""

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.domain.portal_assignment_change_validator import (
    extract_submitted_fields,
    validate_submitted_fields,
)
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


class TestExtractSubmittedFields:
    """Test cases for extract_submitted_fields."""

    def test_whitelists_known_fields_only(self):
        """Unknown keys in the payload are dropped."""
        result = extract_submitted_fields(
            {"delivery_method": "Versand", "status": "verteilt", "other": "x"}
        )

        assert result == {"delivery_method": "Versand"}

    def test_drops_falsy_values(self):
        """Empty strings and None are dropped, not treated as an intentional clear."""
        result = extract_submitted_fields({"street": "", "city": None, "postal_code": "12345"})

        assert result == {"postal_code": "12345"}


class TestValidateSubmittedFields:
    """Test cases for validate_submitted_fields."""

    def test_rejects_empty_submission(self, app, test_organization):
        """No recognized field raises draw_assignment.no_changes."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                validate_submitted_fields(session, 2026, {})

            assert exc_info.value.error_code == "draw_assignment.no_changes"
            session.close()

    def test_rejects_overlong_field(self, app, test_organization):
        """A field exceeding its column length raises draw_assignment.value_too_long."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                validate_submitted_fields(session, 2026, {"city": "x" * 101})

            assert exc_info.value.error_code == "draw_assignment.value_too_long"
            session.close()

    def test_rejects_unconfigured_delivery_method(self, app, test_organization):
        """A delivery_method not configured for the year is rejected."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                validate_submitted_fields(
                    session, 2026, {"delivery_method": "Not A Real Method"}
                )

            assert (
                exc_info.value.error_code == "draw_assignment.delivery_method_invalid"
            )
            session.close()

    def test_accepts_a_configured_delivery_method(self, app, test_organization):
        """A configured delivery_method passes validation without raising."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            session.add(DeliveryMethod(year=2026, name="Versand", is_default=True))
            session.commit()

            validate_submitted_fields(session, 2026, {"delivery_method": "Versand"})

            session.close()
