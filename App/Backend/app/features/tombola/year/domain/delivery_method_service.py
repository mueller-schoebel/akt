"""DeliveryMethod Service Layer."""

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.tombola.draw.domain.year_lock import delivery_method_used_in_draw
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


class DeliveryMethodService:
    """Service for managing delivery methods."""

    @staticmethod
    def get_all_for_year(year: int) -> list[dict]:
        """Get all delivery methods for a year. Ensures defaults exist."""
        DeliveryMethod.ensure_defaults_exist(year)

        methods = DeliveryMethod.get_all_for_year(year)
        return [m.to_dict() for m in methods]

    @staticmethod
    def create_custom_method(year: int, name: str) -> dict:
        """Create a new custom delivery method. Raises ValidationError."""
        session = get_current_org_session()

        name = name.strip()
        if not name:
            raise ValidationError("Name cannot be empty", error_code="delivery_method.name_required")

        if len(name) > 100:
            raise ValidationError("Name too long (max 100 characters)", error_code="delivery_method.name_too_long")

        existing = (
            session.query(DeliveryMethod).filter_by(year=year, name=name).first()
        )
        if existing:
            raise ValidationError(
                f"Delivery method '{name}' already exists for year {year}",
                error_code="delivery_method.already_exists",
            )

        method = DeliveryMethod(year=year, name=name, is_default=False)
        session.add(method)
        session.commit()

        return method.to_dict()

    @staticmethod
    def delete_custom_method(method_id: int) -> None:
        """Delete a custom delivery method no draw assignment of its year uses. Default methods cannot be deleted."""
        session = get_current_org_session()
        method = session.get(DeliveryMethod, method_id)
        if not method:
            raise NotFoundError(f"Delivery method {method_id} not found", error_code="delivery_method.not_found")

        if method.is_default:
            raise ValidationError("Default delivery methods cannot be deleted", error_code="delivery_method.default_undeletable")

        # Creating stays open after the draw (prizes are delivered afterwards),
        # and so does deleting an unused method such as a typo. Only a method
        # a draw assignment of its year names is kept, since assignments
        # store the method by name (#965).
        if delivery_method_used_in_draw(method.year, method.name):
            raise ValidationError(
                f"Delivery method '{method.name}' is used by the draw of year "
                f"{method.year} and can no longer be deleted.",
                error_code="delivery_method.in_use_by_draw",
            )

        session.delete(method)
        session.commit()
