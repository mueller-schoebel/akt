"""Tests for WinningNumberBulkGenerationService."""

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import AlreadyExistsError, ValidationError
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)


class TestGenerateBlankNumbers:
    """Test cases for WinningNumberBulkGenerationService.generate_blank_numbers."""

    def test_creates_count_rows_with_sequential_numbers(self, app, test_organization):
        """Generates rows numbered 1..count for the given year."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            rows = WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=5
            )

            assert [row.number for row in rows] == [1, 2, 3, 4, 5]
            session.close()

    def test_created_rows_have_no_customer(self, app, test_organization):
        """Blank numbers have customer_id=None until claimed."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            rows = WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=3
            )

            assert all(row.customer_id is None for row in rows)
            session.close()

    def test_created_rows_have_unique_claim_secrets(self, app, test_organization):
        """Each generated row gets its own, distinct claim_secret."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            rows = WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=10
            )

            secrets = {row.claim_secret for row in rows}
            assert len(secrets) == 10
            assert all(secret is not None for secret in secrets)
            session.close()

    def test_rejects_count_below_one(self, app, test_organization):
        """count must be a positive integer."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                WinningNumberBulkGenerationService.generate_blank_numbers(
                    session, year=2026, count=0
                )

            assert exc_info.value.error_code == "winning_number.bulk_count_invalid"
            session.close()

    def test_rejects_a_rerun_that_collides_with_existing_numbers(
        self, app, test_organization
    ):
        """Running generation twice for the same year raises, rather than silently skipping."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=5
            )

            with pytest.raises(AlreadyExistsError) as exc_info:
                WinningNumberBulkGenerationService.generate_blank_numbers(
                    session, year=2026, count=5
                )

            assert (
                exc_info.value.error_code
                == "winning_number.bulk_already_generated"
            )
            session.close()

    def test_different_years_do_not_collide(self, app, test_organization):
        """Generating for a second year works even after a first year is populated."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=5
            )

            rows_2027 = WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2027, count=5
            )

            assert [row.number for row in rows_2027] == [1, 2, 3, 4, 5]
            session.close()

    def test_rows_are_actually_persisted(self, app, test_organization):
        """Generated rows are committed, not just returned in-memory."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=2026, count=4
            )
            session.close()

            verify_session = get_org_session(test_organization["id"])
            count = (
                verify_session.query(WinningNumber).filter_by(year=2026).count()
            )
            assert count == 4
            verify_session.close()

    def test_rejects_a_drawn_year(self, app, test_organization, mark_year_drawn):
        """A drawn year gets no new blank numbers (#965), checked on the passed session."""
        mark_year_drawn(2026)
        with app.app_context():
            session = get_org_session(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                WinningNumberBulkGenerationService.generate_blank_numbers(
                    session, year=2026, count=3
                )

            assert exc_info.value.error_code == "winning_number.add_locked_after_draw"
            assert session.query(WinningNumber).filter_by(year=2026).count() == 0
            session.close()
