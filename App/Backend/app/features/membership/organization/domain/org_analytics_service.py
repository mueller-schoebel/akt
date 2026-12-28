"""Live-computed org-admin analytics for the org dashboard (HAP-29)."""

from typing import Any

from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.features.membership.customer.domain.models import Customer
from app.features.membership.organization.domain.org_progress_service import (
    latest_draw_result_id,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult


class OrgAnalyticsService:
    """Computes an org's PWA-registration, fulfillment, and delivery-method breakdowns."""

    @staticmethod
    def get_dashboard_stats(session: Session, year: int | None = None) -> dict[str, Any]:
        """Compute the org-admin dashboard's aggregate breakdowns.

        The fulfillment and delivery-method breakdowns use the same figures as
        /progress and /delivery-by-day (#1097, #1098): units (``SUM(quantity)``)
        of the newest ``DrawResult`` per year, and only assignments with a winner.
        Superseded draws of a forced re-draw and no-winner assignments (nothing
        to hand out) are not counted. `pending_change_requests` counts the open
        change requests of the same newest draws (#1108): requests on the
        assignments of a superseded draw are not counted.

        Args:
            session: The current request's org-scoped session.
            year: If given, scopes the fulfillment, delivery-method and
                pending-change-request figures to the year's newest
                ``DrawResult`` (by ``DrawResult.year``). `None` (the default)
                includes every year, each through its own newest draw. The
                registration breakdown is never year-scoped — `Customer` has
                no year field, it's a per-org, not per-year, concept.

        Returns:
            A dict with `registration_breakdown` (`{pwa, paper}` counts),
            `fulfillment_breakdown` (units keyed by `DrawAssignment.status`),
            and `delivery_method_breakdown` (units keyed by
            `DrawAssignment.delivery_method` — never `NULL`, defaults to
            `"Versand"` at the column level), plus `pending_change_requests`
            (assignments of the newest draws with an open change request, one
            per assignment row) and `pending_contact_changes` (org-wide count of
            customers with an unresolved contact change) — HAP-44.
        """
        pwa_count = (
            session.query(Customer).filter(Customer.portal_account_id.isnot(None)).count()
        )
        paper_count = (
            session.query(Customer).filter(Customer.portal_account_id.is_(None)).count()
        )

        draw_ids = _latest_draw_result_ids(session, year)
        fulfillment_breakdown = _winner_units_by(session, draw_ids, DrawAssignment.status)
        delivery_method_breakdown = _winner_units_by(
            session, draw_ids, DrawAssignment.delivery_method
        )

        pending_change_requests = _pending_change_requests(session, draw_ids)
        pending_contact_changes = (
            session.query(Customer).filter(_is_set(Customer.pending_contact_change)).count()
        )

        return {
            "pending_change_requests": pending_change_requests,
            "pending_contact_changes": pending_contact_changes,
            "registration_breakdown": {"pwa": pwa_count, "paper": paper_count},
            "fulfillment_breakdown": fulfillment_breakdown,
            "delivery_method_breakdown": delivery_method_breakdown,
        }


def _latest_draw_result_ids(session: Session, year: int | None) -> list[int]:
    """Ids of the newest ``DrawResult`` of ``year``, or of each year when ``year`` is ``None``.

    Empty when the org has no draw (for the requested year).
    """
    years = (
        [year]
        if year is not None
        else list(session.execute(select(DrawResult.year).distinct()).scalars())
    )
    ids = (latest_draw_result_id(session, draw_year) for draw_year in years)
    return [draw_id for draw_id in ids if draw_id is not None]


def _winner_units_by(
    session: Session, draw_ids: list[int], column: InstrumentedAttribute[str]
) -> dict[str, int]:
    """Count units (``SUM(quantity)``) with a winner in ``draw_ids``, grouped by ``column``."""
    if not draw_ids:
        return {}
    rows = session.execute(
        select(column, func.sum(DrawAssignment.quantity))
        .where(
            DrawAssignment.draw_result_id.in_(draw_ids),
            DrawAssignment.winning_number.isnot(None),
        )
        .group_by(column)
    ).all()
    return {key: int(units) for key, units in rows}


def _pending_change_requests(session: Session, draw_ids: list[int]) -> int:
    """Count assignments in ``draw_ids`` whose change request is still open (one per row)."""
    if not draw_ids:
        return 0
    return (
        session.query(DrawAssignment)
        .filter(
            DrawAssignment.draw_result_id.in_(draw_ids),
            _is_set(DrawAssignment.pending_change_request),
        )
        .count()
    )


def _is_set(json_column):
    """Match rows whose JSON column holds a real value.

    Clearing a JSON attribute to `None` through the ORM stores a JSON
    `null` rather than SQL NULL (`sa.JSON`'s `none_as_null=False`
    default), so `IS NOT NULL` alone would still count resolved requests.
    """
    return json_column.isnot(None) & (cast(json_column, Text) != "null")
