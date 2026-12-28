"""Year-lock guards racing a draw for the same year (#1048).

Winning numbers, items, block assignments and blocks of a year with a draw
are locked (#965, AT-146). The guards checked ``year_has_draw`` without the
draw's ``year_metadata`` lock, so a draw could commit between the check and
the guarded write. They now take ``FOR KEY SHARE`` on that row first
(``year_has_draw_locked``), as the customer deletion does (#1043).

Both orders are forced deterministically with real Postgres row locks, as in
``customer_deletion_draw_race_test`` and ``draw_double_submit_race_test``:
the second party starts only once the first holds its lock, and the first
commits only once the second is seen blocked on it (``pg_blocking_pids``).
"""

import threading
import time
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, func, select, text

from app import db
from app.core.shared.db.org_engine import get_org_engine, get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

# The block guard checks the calendar year (blocks have no year), so every
# case runs in the current year.
YEAR = datetime.now(UTC).year
WAIT_SECONDS = 15
# Lock timeout for the #1049 tests, and how long they wait for the request to
# give up: well below the 10 s default, so they fail without the setting.
LOCK_TIMEOUT_MS = 300
GIVE_UP_SECONDS = 5


def _seed(org_id):
    """Year metadata, a customer with number 7, a prize assigned to a block; no draw."""
    org = db.session.get(Organization, org_id)
    org.pwa_enabled = True  # bulk generation refuses a disabled PWA (AT-235)
    db.session.commit()

    session = get_org_session(org_id)
    try:
        customer = Customer(first_name="Erika", last_name="Muster")
        donator = Donator(name="Bäckerei")
        block = Block(name="Woche 1")
        session.add_all(
            [customer, donator, block, YearMetadata(year=YEAR, highest_ticket_number=100)]
        )
        session.flush()
        number = WinningNumber(customer_id=customer.id, number=7, year=YEAR)
        item = Item(name="Preis", quantity=2, donator_id=donator.id, year=YEAR, unit_price=5)
        session.add_all([number, item])
        session.flush()
        assignment = ItemBlockAssignment(item_id=item.id, block_id=block.id, quantity=1)
        session.add(assignment)
        session.commit()
        return {
            "customer": customer.id,
            "donator": donator.id,
            "block": block.id,
            "number": number.id,
            "item": item.id,
            "assignment": assignment.id,
        }
    finally:
        session.close()


# (id, method, url, json body, error code); url and body are filled from the seeded ids.
GUARDED_WRITES = [
    ("add_number", "post", "/api/customers/{customer}/winning-numbers",
     {"number": 8, "year": YEAR}, "winning_number.add_locked_after_draw"),
    ("bulk_numbers", "post", "/api/customers/winning-numbers/bulk",
     {"year": YEAR, "count": 3}, "winning_number.add_locked_after_draw"),
    ("remove_number", "delete", "/api/customers/winning-numbers/{number}",
     None, "winning_number.locked_after_draw"),
    ("create_item", "post", "/api/items",
     {"name": "Neu", "quantity": 1, "donator_id": "{donator}", "unit_price": 1, "year": YEAR,
      "raffle_start_day": 1, "raffle_end_day": 24},
     "item.locked_after_draw"),
    ("edit_item", "put", "/api/items/{item}", {"name": "Umbenannt"}, "item.locked_after_draw"),
    ("delete_item", "delete", "/api/items/{item}", None, "item.locked_after_draw"),
    ("add_assignment", "post", "/api/items/{item}/blocks",
     {"block_id": "{block}", "quantity": 1}, "block_assignment.locked_after_draw"),
    ("remove_assignment", "delete", "/api/items/blocks/{assignment}",
     None, "block_assignment.locked_after_draw"),
    ("create_block", "post", "/api/blocks", {"name": "Woche 2", "start_day": 1, "end_day": 24},
     "block.locked_after_draw"),
    ("edit_block", "put", "/api/blocks/{block}", {"name": "Woche 3"}, "block.locked_after_draw"),
    ("delete_block", "delete", "/api/blocks/{block}", None, "block.locked_after_draw"),
]


def _fill(value, ids):
    """Replace ``"{name}"`` placeholders in a url or body with the seeded ids."""
    if isinstance(value, dict):
        return {key: _fill(val, ids) for key, val in value.items()}
    if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
        return ids[value[1:-1]]
    if isinstance(value, str):
        return value.format(**ids)
    return value


def _request(client, headers, case, ids):
    _, method, url, body, _ = case
    kwargs = {"headers": headers}
    if body is not None:
        kwargs["json"] = _fill(body, ids)
    return getattr(client, method)(_fill(url, ids), **kwargs)


def _wait_until_blocked_by(org_id, holder_pid):
    """Return True once another backend waits for a lock held by ``holder_pid``."""
    session = get_org_session(org_id)
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < deadline:
            waiting = session.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE :holder = ANY(pg_blocking_pids(pid))"
                ),
                {"holder": holder_pid},
            ).scalar()
            # pg_stat_activity is a per-transaction snapshot: end it to re-read.
            session.rollback()
            if waiting:
                return True
            time.sleep(0.02)
        return False
    finally:
        session.close()


def _in_thread(app, target, results, key):
    """Run ``target`` in a thread with its own app context; store result or exception."""

    def runner():
        with app.app_context():
            try:
                results[key] = target()
            except Exception as exc:  # noqa: BLE001 - re-raised by the test via results
                results[key] = exc
            finally:
                db.session.remove()

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    return thread


def _snapshot(org_id):
    """Everything the guarded writes could change, to show none of them did."""
    session = get_org_session(org_id)
    try:
        return {
            "numbers": session.execute(
                select(WinningNumber.number).order_by(WinningNumber.number)
            ).scalars().all(),
            "items": session.execute(select(Item.name).order_by(Item.id)).scalars().all(),
            "blocks": session.execute(select(Block.name).order_by(Block.id)).scalars().all(),
            "assignments": session.execute(
                select(func.count(ItemBlockAssignment.id))
            ).scalar_one(),
        }
    finally:
        session.close()


@pytest.mark.parametrize("case", GUARDED_WRITES, ids=[c[0] for c in GUARDED_WRITES])
def test_guard_waits_for_a_running_draw_and_refuses(
    app, client, admin_auth_headers, test_organization, case
):
    """A draw holding its year lock makes the guarded write wait, then see the draw.

    The draw is simulated by what it does first: lock the year's metadata
    row and insert the DrawResult. Before #1048 the guard did not wait, saw
    no draw yet and the write went through.
    """
    org_id = test_organization["id"]
    ids = _seed(org_id)
    before = _snapshot(org_id)
    results = {}

    draw = get_org_session(org_id)
    try:
        draw.execute(
            select(YearMetadata).where(YearMetadata.year == YEAR).with_for_update()
        ).scalar_one()
        draw.add(DrawResult(year=YEAR, draw_at=datetime.now(UTC)))
        draw.flush()
        holder = draw.execute(text("SELECT pg_backend_pid()")).scalar()

        thread = _in_thread(
            app, lambda: _request(client, admin_auth_headers, case, ids), results, "response"
        )
        blocked = _wait_until_blocked_by(org_id, holder)
        draw.commit()
    finally:
        draw.close()
    thread.join(WAIT_SECONDS)

    assert blocked, f"guarded write did not wait for the draw's year lock: {results}"
    assert not thread.is_alive(), "guarded write still running after the draw committed"
    response = results["response"]
    if isinstance(response, Exception):
        raise response
    assert response.status_code == 400, response.get_json()
    assert response.get_json()["error_code"] == case[4]
    assert _snapshot(org_id) == before


# One guarded write per area: winning numbers, items, blocks.
WRITES_BEFORE_DRAW = [c for c in GUARDED_WRITES if c[0] in ("add_number", "create_item", "create_block")]


@pytest.mark.parametrize("case", WRITES_BEFORE_DRAW, ids=[c[0] for c in WRITES_BEFORE_DRAW])
def test_draw_waits_for_a_running_guarded_write(
    app, client, admin_auth_headers, test_organization, case
):
    """A guarded write holding its year lock makes a real draw wait until it commits.

    The hook is the guard's own lock statement (``FOR KEY SHARE`` on
    ``year_metadata``, seen via the org engine's ``after_cursor_execute``),
    not a patched function. Right after it, ``POST /api/draws/<year>`` is
    started in a thread; it must block until the write has committed.
    """
    org_id = test_organization["id"]
    ids = _seed(org_id)
    engine = get_org_engine(org_id)
    draw_client = app.test_client()
    results = {}
    blocked = []

    def start_draw_after_lock(conn, cursor, statement, parameters, context, executemany):
        if blocked or "year_metadata" not in statement or "FOR KEY SHARE" not in statement:
            return
        holder = conn.exec_driver_sql("SELECT pg_backend_pid()").scalar()
        results["thread"] = _in_thread(
            app,
            lambda: draw_client.post(f"/api/draws/{YEAR}", headers=admin_auth_headers, json={}),
            results,
            "draw",
        )
        blocked.append(_wait_until_blocked_by(org_id, holder))

    event.listen(engine, "after_cursor_execute", start_draw_after_lock)
    try:
        response = _request(client, admin_auth_headers, case, ids)
    finally:
        event.remove(engine, "after_cursor_execute", start_draw_after_lock)

    assert "thread" in results, "the guard never took FOR KEY SHARE on year_metadata"
    results["thread"].join(WAIT_SECONDS)
    assert not results["thread"].is_alive(), "draw still running after the guarded write"
    assert blocked == [True], "the draw did not wait for the guard's year lock"
    assert response.status_code == 201, response.get_json()
    draw = results["draw"]
    assert not isinstance(draw, Exception), f"draw request raised: {draw!r}"
    assert draw.status_code == 201, draw.get_json()


def _request_while_year_row_is_held(app, org_id, lock, send):
    """Hold the year's ``year_metadata`` row with ``lock`` and send a request meanwhile.

    The holder never commits while the request runs, and is rolled back only
    after the test stopped waiting. Returns ``(still_waiting, response)``.
    """
    results = {}
    holder = get_org_session(org_id)
    try:
        holder.execute(
            lock(select(YearMetadata.id).where(YearMetadata.year == YEAR))
        ).scalar_one()
        thread = _in_thread(app, send, results, "response")
        thread.join(GIVE_UP_SECONDS)
        still_waiting = thread.is_alive()
    finally:
        holder.rollback()
        holder.close()
    thread.join(WAIT_SECONDS)
    response = results.get("response")
    if isinstance(response, Exception):
        raise response
    return still_waiting, response


@pytest.mark.parametrize("case", WRITES_BEFORE_DRAW, ids=[c[0] for c in WRITES_BEFORE_DRAW])
def test_guard_gives_up_on_a_draw_holding_the_year_lock(
    app, client, admin_auth_headers, monkeypatch, test_organization, case
):
    """A draw holding its year lock too long makes the guarded write fail with 409 (#1049)."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", LOCK_TIMEOUT_MS)
    org_id = test_organization["id"]
    ids = _seed(org_id)
    before = _snapshot(org_id)

    still_waiting, response = _request_while_year_row_is_held(
        app,
        org_id,
        lambda stmt: stmt.with_for_update(),
        lambda: _request(client, admin_auth_headers, case, ids),
    )

    assert not still_waiting, "guarded write still waiting for the draw's year lock"
    assert response.status_code == 409, response.get_json()
    assert response.get_json()["error_code"] == "draw.in_progress"
    assert _snapshot(org_id) == before


def test_draw_gives_up_on_a_write_holding_the_year_lock(
    app, client, admin_auth_headers, monkeypatch, test_organization
):
    """A guarded write or deletion holding ``FOR KEY SHARE`` too long makes the draw fail with 409 (#1049)."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", LOCK_TIMEOUT_MS)
    org_id = test_organization["id"]
    _seed(org_id)

    still_waiting, response = _request_while_year_row_is_held(
        app,
        org_id,
        lambda stmt: stmt.with_for_update(read=True, key_share=True),
        lambda: client.post(f"/api/draws/{YEAR}", headers=admin_auth_headers, json={}),
    )

    assert not still_waiting, "draw still waiting for the year lock"
    assert response.status_code == 409, response.get_json()
    assert response.get_json()["error_code"] == "draw.year_busy"
    session = get_org_session(org_id)
    try:
        assert session.execute(select(func.count(DrawResult.id))).scalar_one() == 0
    finally:
        session.close()
