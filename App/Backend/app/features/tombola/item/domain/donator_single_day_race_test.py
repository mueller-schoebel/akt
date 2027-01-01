"""The donor switch racing prize writes (#47), with real Postgres row locks.

Switching takes ``FOR UPDATE`` on the donor, prize writes take ``FOR SHARE``.
Without the locks, a prize without a common day, or a new block assignment,
could be saved while the switch goes on.
"""

import pytest
from sqlalchemy import select, text

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.api.year_guard_draw_race_test import (
    WAIT_SECONDS,
    _in_thread,
    _wait_until_blocked_by,
)
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_model import Item

YEAR = 2031
LOCK_TIMEOUT_MS = 300


@pytest.fixture
def ids(client, test_organization):
    """A donor (switch off) with one prize on days 1-5, and a block."""
    session = get_org_session(test_organization["id"])
    try:
        donator, block = Donator(name="Bakery"), Block(name="Week", start_day=1, end_day=5)
        session.add_all([donator, block])
        session.flush()
        item = Item(
            name="Prize", quantity=2, donator_id=donator.id, year=YEAR, unit_price=5,
            raffle_start_day=1, raffle_end_day=5,
        )
        session.add(item)
        session.commit()
        return {"donator": donator.id, "item": item.id, "block": block.id}
    finally:
        session.close()


def _create(client, headers, ids):
    body = {
        "name": "Late", "quantity": 1, "donator_id": ids["donator"], "unit_price": 1,
        "year": YEAR, "raffle_start_day": 6, "raffle_end_day": 9,
    }
    return client.post("/api/items", json=body, headers=headers)


def _edit(client, headers, ids):
    body = {"block_assignments": [{"block_id": ids["block"], "quantity": 1}]}
    return client.put(f"/api/items/{ids['item']}", json=body, headers=headers)


def _assign(client, headers, ids):
    body = {"block_id": ids["block"], "quantity": 1}
    return client.post(f"/api/items/{ids['item']}/blocks", json=body, headers=headers)


def _switch(client, headers, ids):
    body = {"raffle_items_on_single_day": True}
    return client.put(f"/api/donators/{ids['donator']}", json=body, headers=headers)


PRIZE_WRITES = [
    pytest.param(_create, "donator.single_day_no_common_day", id="create"),
    pytest.param(_edit, "donator.single_day_assignments_locked", id="edit"),
    pytest.param(_assign, "donator.single_day_assignments_locked", id="assign"),
]


@pytest.mark.parametrize(("write", "error_code"), PRIZE_WRITES)
def test_prize_write_waits_for_the_switch_and_sees_it(
    app, client, admin_auth_headers, test_organization, ids, write, error_code
):
    org_id = test_organization["id"]
    results = {}
    switching = get_org_session(org_id)
    try:
        donator = switching.execute(
            select(Donator).filter_by(id=ids["donator"]).with_for_update()
        ).scalar_one()
        donator.raffle_items_on_single_day = True
        switching.flush()
        holder = switching.execute(text("SELECT pg_backend_pid()")).scalar()
        thread = _in_thread(
            app, lambda: write(client, admin_auth_headers, ids), results, "response"
        )
        blocked = _wait_until_blocked_by(org_id, holder)
        switching.commit()
    finally:
        switching.close()
    thread.join(WAIT_SECONDS)

    assert blocked, f"the prize write did not wait for the switch: {results}"
    response = results["response"]
    assert response.status_code == 400, response.get_json()
    assert response.get_json()["error_code"] == error_code


def test_switch_waits_for_a_prize_write_and_checks_its_prize(
    app, client, admin_auth_headers, test_organization, ids
):
    org_id = test_organization["id"]
    results = {}
    writing = get_org_session(org_id)
    try:
        writing.execute(
            select(Donator).filter_by(id=ids["donator"]).with_for_update(read=True)
        ).scalar_one()
        writing.add(
            Item(
                name="Late", quantity=1, donator_id=ids["donator"], year=YEAR, unit_price=1,
                raffle_start_day=6, raffle_end_day=9,
            )
        )
        writing.flush()
        holder = writing.execute(text("SELECT pg_backend_pid()")).scalar()
        thread = _in_thread(
            app, lambda: _switch(client, admin_auth_headers, ids), results, "response"
        )
        blocked = _wait_until_blocked_by(org_id, holder)
        writing.commit()
    finally:
        writing.close()
    thread.join(WAIT_SECONDS)

    assert blocked, f"the switch did not wait for the prize write: {results}"
    response = results["response"]
    assert response.status_code == 400, response.get_json()
    assert response.get_json()["error_code"] == "donator.single_day_no_common_day"


@pytest.mark.parametrize(
    ("request_", "read"),
    [(_create, False), (_edit, False), (_assign, False), (_switch, True)],
    ids=["create", "edit", "assign", "switch"],
)
def test_wait_is_bounded(
    app, client, admin_auth_headers, monkeypatch, test_organization, ids, request_, read
):
    """A lock that is not released in time is answered with 409, not waited for."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", LOCK_TIMEOUT_MS)
    holder = get_org_session(test_organization["id"])
    try:
        holder.execute(
            select(Donator.id).filter_by(id=ids["donator"]).with_for_update(read=read)
        ).scalar_one()
        results = {}
        thread = _in_thread(
            app, lambda: request_(client, admin_auth_headers, ids), results, "response"
        )
        thread.join(5)
        still_waiting = thread.is_alive()
    finally:
        holder.rollback()
        holder.close()
    thread.join(WAIT_SECONDS)
    assert not still_waiting
    response = results["response"]
    assert response.status_code == 409, response.get_json()
    assert response.get_json()["error_code"] == "donator.busy"
