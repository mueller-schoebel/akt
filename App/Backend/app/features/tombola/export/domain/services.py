"""Export service to generate Excel reports from draw results."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.shared.db.org_context import get_current_org_session
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.export.domain.claim_url import require_public_base_url
from app.features.tombola.export.domain.export_file import ExportFile
from app.features.tombola.export.domain.export_generators import (
    export_ordnungsamt_nacher,
    export_ordnungsamt_vorher,
    export_print_shop_list,
    export_tuerchen_list,
)
from app.features.tombola.export.domain.export_generators_layout import (
    export_druck_layout,
)
from app.features.tombola.export.domain.shipping_generator import export_shipping_list


def get_assignments_for_year(year: int) -> list[DrawAssignment]:
    """Helper to retrieve all draw assignments for a specific year context."""
    draw = cast(
        DrawResult,
        get_current_org_session()
        .query(DrawResult)
        .filter_by(year=year)
        .order_by(DrawResult.draw_at.desc())
        .first(),
    )
    if not draw:
        raise ValueError(f"No draw result found for year {year}. Cannot export.")

    stmt = (
        select(DrawAssignment)
        .join(DrawResult)
        .where(DrawAssignment.draw_result_id == draw.id)
        .options(joinedload(DrawAssignment.item))
        .order_by(DrawAssignment.draw_date.asc())
    )
    return cast(
        list[DrawAssignment],
        get_current_org_session().execute(stmt).scalars().all(),
    )


def get_output_dir() -> str:
    """Helper to resolve the instance exports directory."""
    try:
        from flask import current_app

        instance_path = current_app.instance_path
    except (ImportError, RuntimeError):
        instance_path = os.path.join(os.getcwd(), "instance")

    out_dir = os.path.join(instance_path, "exports")
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def purge_stale_export_files(max_age_hours: int = 24) -> int:
    """Delete generated export files older than `max_age_hours` (DSGVO-17-02).

    HTTP export routes build their workbooks in memory and never write here
    (AT-372); only the `export-draws` CLI command still saves files to
    `get_output_dir()`, and files left behind by older versions may remain.
    This purge keeps that directory from accumulating personal data.

    Args:
        max_age_hours: Age threshold in hours; a file's last-modified time
            older than this is deleted.

    Returns:
        The number of files deleted.
    """
    out_dir = get_output_dir()
    cutoff = datetime.now(UTC).timestamp() - max_age_hours * 3600
    deleted = 0
    for name in os.listdir(out_dir):
        path = os.path.join(out_dir, name)
        if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
            os.remove(path)
            deleted += 1
    return deleted


def write_export_files(files: list[ExportFile], out_dir: str | None = None) -> list[str]:
    """Save in-memory exports to disk — for the `export-draws` CLI only.

    HTTP routes must stream `ExportFile.content` instead: a shared directory
    with fixed file names lets concurrent exports of different organizations
    overwrite each other (AT-372).

    Args:
        files: The exports to save.
        out_dir: Target directory; defaults to `get_output_dir()`.

    Returns:
        The written file paths, in the order of `files`.
    """
    target_dir = out_dir or get_output_dir()
    os.makedirs(target_dir, exist_ok=True)
    paths = []
    for export_file in files:
        path = os.path.join(target_dir, export_file.filename)
        with open(path, "wb") as fh:
            fh.write(export_file.content)
        paths.append(path)
    return paths


def export_draws_to_excel(year: int | None = None, currency: str = "EUR") -> list[ExportFile]:
    """Build all draw sheets for the given year in memory.

    Args:
        year: Tombola year to export; defaults to the current year.
        currency: ISO currency code used to format monetary columns.
            Callers with an HTTP request context should resolve this from
            `get_current_organization().currency` themselves and pass it in
            (see `export/api/routes.py`); this function stays HTTP-agnostic
            so non-request callers (e.g. the `export-draws` CLI command)
            can call it without a JWT/organization context.

    Returns:
        Türchen-Liste, Ordnungsamt-vorher, Ordnungsamt-Nacher, Druck-Layout
        and Versandliste, in that order.
    """
    if year is None:
        year = datetime.now(UTC).year

    assignments = get_assignments_for_year(year)

    return [
        export_tuerchen_list(assignments, year),
        export_ordnungsamt_vorher(year, currency=currency),
        export_ordnungsamt_nacher(assignments, year, currency=currency),
        export_druck_layout(assignments, year),
        export_shipping_list(assignments, year),
    ]


# The sheet ids `export_single_draw_to_excel` dispatches on; also the only
# `variant` values the `export.created` event logs (#1084).
DRAW_SHEET_TYPES: frozenset[str] = frozenset(
    {"tuerchen", "ordnungsamt_vorher", "ordnungsamt_nacher", "druck_layout", "shipping"}
)


def export_single_draw_to_excel(
    year: int, export_type: str, currency: str = "EUR"
) -> ExportFile:
    """Build a single draw sheet by type (e.g. tuerchen, shipping, ordnungsamt_vorher) in memory.

    Args:
        year: Tombola year to export.
        export_type: Which sheet to generate.
        currency: ISO currency code used to format monetary columns. Callers
            with an HTTP request context should resolve this from
            `get_current_organization().currency` (see `export/api/routes.py`)
            so this function itself stays HTTP-agnostic.

    Raises:
        ValueError: If `export_type` is unknown or no draw exists for `year`.
    """
    if export_type == "ordnungsamt_vorher":
        # Does not require assignments loaded (queries items directly)
        return export_ordnungsamt_vorher(year, currency=currency)

    assignments = get_assignments_for_year(year)

    if export_type == "tuerchen":
        return export_tuerchen_list(assignments, year)
    elif export_type == "ordnungsamt_nacher":
        return export_ordnungsamt_nacher(assignments, year, currency=currency)
    elif export_type == "druck_layout":
        return export_druck_layout(assignments, year)
    elif export_type == "shipping":
        return export_shipping_list(assignments, year)
    else:
        raise ValueError(f"Unknown export type: {export_type}")


def export_print_shop_to_excel(year: int, org_slug: str) -> ExportFile:
    """Build the print-shop list of all winning numbers for `year` (blank or claimed) in memory.

    HAP-25: `(winning_number, claim_secret, qr_code_url)` for every ticket
    number, so the print shop can encode a QR code and print the number
    onto each physical calendar before any customer is linked. The sheet
    holds every ticket's claim secret, so it is never written to disk
    (AT-372).

    Raises:
        ValidationError: If `PUBLIC_APP_BASE_URL` is unset or still points at
            localhost outside of DEBUG config
            (`error_code="export.public_base_url_not_configured"`)
            — every QR code in this export would otherwise be dead, and
            that's only discoverable after printing onto physical tickets.
    """
    require_public_base_url()

    winning_numbers = cast(
        list[WinningNumber],
        get_current_org_session().query(WinningNumber).filter_by(year=year).all(),
    )
    return export_print_shop_list(winning_numbers, year, org_slug)
