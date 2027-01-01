"""Donor switch ``raffle_items_on_single_day`` for donors and their items (#47).

While the switch is on, all items of the donor are drawn on one common day per
year: manual block assignments are locked, and the raffle periods of the items
of one year must share at least one day.
"""

from itertools import groupby

from sqlalchemy import select

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_donator_day import has_common_day
from app.features.tombola.draw.domain.year_lock import year_has_draw_locked
from app.features.tombola.item.domain.item_model import Item


def _raise_if_no_common_day(ranges: list[tuple[int, int]]) -> None:
    if not has_common_day(ranges):
        raise ValidationError(
            "The raffle periods of this donator's items share no day.",
            error_code="donator.single_day_no_common_day",
        )


def switch_donator_single_day(donator: Donator, flag: bool | None) -> int:
    """Set the donor's switch and return how many block assignments were removed.

    Only switching it on has an effect on items: the periods are checked per
    year, then the manual block assignments are removed. Years that already have
    a draw are frozen and stay as they are. The caller commits.

    Args:
        donator: The donor to change.
        flag: The new value, or ``None`` to keep the current one.

    Raises:
        ValidationError: ``donator.single_day_no_common_day``; nothing is changed then.
    """
    if flag is None or flag == donator.raffle_items_on_single_day:
        return 0
    removed = 0
    if flag:
        session = get_current_org_session()
        items = session.scalars(
            select(Item).filter_by(donator_id=donator.id).order_by(Item.year, Item.id)
        ).all()
        open_items: list[Item] = []
        for year, group in groupby(items, key=lambda item: item.year):
            if year_has_draw_locked(year, session):
                continue
            year_items = list(group)
            _raise_if_no_common_day([(i.raffle_start_day, i.raffle_end_day) for i in year_items])
            open_items += year_items
        for item in open_items:
            removed += len(item.block_assignments)
            item.block_assignments.clear()
    donator.raffle_items_on_single_day = flag
    return removed


def set_item_donator(item: Item, donator: Donator) -> None:
    """Move an item to a donor; a switched donor removes its manual block assignments."""
    item.donator = donator
    item.donator_id = donator.id
    if donator.raffle_items_on_single_day:
        item.block_assignments.clear()


def validate_item_for_donator_day(item: Item) -> None:
    """Raise if the donor's switch is on and the item shares no day with its other items.

    Args:
        item: The flushed or persistent item with its new donor and period set.

    Raises:
        ValidationError: ``donator.single_day_no_common_day``.
    """
    if not item.donator.raffle_items_on_single_day:
        return
    others = get_current_org_session().execute(
        select(Item.raffle_start_day, Item.raffle_end_day).where(
            Item.donator_id == item.donator_id, Item.year == item.year, Item.id != item.id
        )
    )
    _raise_if_no_common_day(
        [(item.raffle_start_day, item.raffle_end_day), *((start, end) for start, end in others)]
    )
