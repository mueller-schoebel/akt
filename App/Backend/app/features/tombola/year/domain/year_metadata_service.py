"""Year Metadata Service - Business logic for managing year tombola configuration."""

from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def _validate_non_negative_int(
    data: dict[str, Any], field_name: str, errors: dict[str, str]
) -> None:
    """Validate a field is a non-negative integer."""
    val = data.get(field_name)
    if val is None:
        errors[field_name] = "Field is required"
    elif not isinstance(val, int):
        errors[field_name] = "Must be an integer"
    elif val < 0:
        errors[field_name] = "Must be >= 0"


def _validation_error(errors: dict[str, str]) -> ValidationError:
    """Build the error for ``validate_metadata``'s result, naming the known reason."""
    if "highest_existing_number" in errors:
        return ValidationError(
            "The highest number is below an existing winning number",
            fields=errors,
            error_code="year_metadata.highest_below_existing",
        )
    return ValidationError(
        "Validation failed", fields=errors, error_code="year_metadata.validation_failed"
    )


class YearMetadataService:
    """Service for managing year metadata (tombola configuration per year)."""

    @staticmethod
    def validate_metadata(
        data: dict[str, Any], year: int | None = None
    ) -> dict[str, str]:
        """Validate metadata fields and return validation errors dictionary.

        ``highest_existing_number`` is added if the highest number is below
        an existing winning number; the frontend shows it in the message.
        """
        errors: dict[str, str] = {}

        _validate_non_negative_int(data, "highest_ticket_number", errors)
        _validate_non_negative_int(data, "max_double_winners", errors)
        _validate_non_negative_int(data, "max_triple_winners", errors)

        highest_ticket_number = data.get("highest_ticket_number")
        if (
            year
            and isinstance(highest_ticket_number, int)
            and highest_ticket_number >= 0
        ):
            try:
                max_existing_number = (
                    get_current_org_session()
                    .query(db.func.max(WinningNumber.number))
                    .filter(WinningNumber.year == year)
                    .scalar()
                )

                if max_existing_number and max_existing_number > highest_ticket_number:
                    errors["highest_ticket_number"] = (
                        f"Must be >= {max_existing_number} (highest existing winning number in this year)"
                    )
                    errors["highest_existing_number"] = str(max_existing_number)
            except (ValueError, AttributeError):
                pass

        return errors

    @staticmethod
    def get_metadata(year: int) -> YearMetadata | None:
        """Get metadata for a specific year, returning None if not found."""
        return cast(
            YearMetadata,
            get_current_org_session().query(YearMetadata).filter_by(year=year).first(),
        )

    @staticmethod
    def create_metadata(year: int, data: dict[str, Any]) -> YearMetadata:
        """Create metadata for a specific year, auto-generating its winning numbers.

        Raises ValidationError or AlreadyExistsError.

        Setting up a new year's `highest_ticket_number` also bulk-generates
        that many blank winning numbers (each with its own claim_secret)
        for the year, via `WinningNumberBulkGenerationService` — a
        clean-state raffle no longer needs a separate manual bulk-generate
        step before the print-shop export can run.
        """
        if year < 2020 or year > 2100:
            raise ValidationError("Year must be between 2020 and 2100", error_code="year_metadata.invalid_year_range")

        existing = YearMetadataService.get_metadata(year)
        if existing:
            raise AlreadyExistsError(
                "Metadata for this year already exists. Use update instead.",
                error_code="year_metadata.already_exists",
            )

        errors = YearMetadataService.validate_metadata(data, year=year)
        if errors:
            raise _validation_error(errors)

        metadata = YearMetadata(
            year=year,
            highest_ticket_number=data["highest_ticket_number"],
            max_double_winners=data["max_double_winners"],
            max_triple_winners=data["max_triple_winners"],
        )

        session = get_current_org_session()
        try:
            session.add(metadata)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error creating metadata", error_code="year_metadata.create_failed") from e

        if metadata.highest_ticket_number > 0:
            WinningNumberBulkGenerationService.generate_blank_numbers(
                session, year=year, count=metadata.highest_ticket_number
            )

        return metadata

    @staticmethod
    def update_metadata(year: int, data: dict[str, Any]) -> YearMetadata:
        """Update metadata for a specific year. Raises ValidationError or NotFoundError.

        Locks the row before validating, so no number above the new highest
        number can be assigned meanwhile (see ``raise_if_above_highest``);
        raises LockTimeoutError ``year_metadata.busy`` if that takes too long.
        """
        session = get_current_org_session()
        rows = lock_rows(
            session,
            select(YearMetadata)
            .where(YearMetadata.year == year)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True),
            error_code="year_metadata.busy",
            message="The year settings are in use by another request.",
        )
        metadata: YearMetadata | None = rows[0] if rows else None
        if not metadata:
            raise NotFoundError(
                "Metadata for this year does not exist. Use create instead.",
                error_code="year_metadata.not_found",
            )

        errors = YearMetadataService.validate_metadata(data, year=year)
        if errors:
            raise _validation_error(errors)

        metadata.highest_ticket_number = data["highest_ticket_number"]
        metadata.max_double_winners = data["max_double_winners"]
        metadata.max_triple_winners = data["max_triple_winners"]

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error updating metadata", error_code="year_metadata.update_failed") from e
        else:
            return metadata

    @staticmethod
    def delete_metadata(year: int) -> bool:
        """Delete metadata for a specific year. Raises NotFoundError or DatabaseError."""
        metadata = YearMetadataService.get_metadata(year)
        if not metadata:
            raise NotFoundError("Metadata for this year not found", error_code="year_metadata.not_found")

        session = get_current_org_session()
        try:
            session.delete(metadata)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error deleting metadata", error_code="year_metadata.delete_failed") from e
        else:
            return True
