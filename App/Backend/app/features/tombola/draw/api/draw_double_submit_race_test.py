"""Two draws for the same year started at the same time (#1047).

The draw checked for an existing draw before taking its ``FOR UPDATE`` lock
on the year's ``year_metadata`` row (#1043). Two requests without ``force``
both saw "no draw yet"; the second waited for the lock and, once the first
had committed, drew a second ``DrawResult`` anyway. The check now runs after
the lock, so the waiting request sees the committed draw.

The order is forced deterministically with real Postgres row locks, as in
``customer_deletion_draw_race_test``: a second session does what a draw does
first (lock the row, insert the ``DrawResult``) and commits only once the
real ``POST /api/draws/<year>`` is seen blocked on that lock.
"""

import threading
import time
from datetime import UTC, datetime

from sqlalchemy import func, select, text

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

YEAR = 2025
WAIT_SECONDS = 15


def _seed(org_id):
    """A year that can be drawn: metadata, one prize, one winning number, no draw."""
    session = get_org_session(org_id)
    try:
        customer = Customer(first_name="Erika", last_name="Muster")
        donator = Donator(name="Bäckerei")
        session.add_all([customer, donator])
        session.flush()
        session.add_all(
            [
                WinningNumber(customer_id=customer.id, number=7, year=YEAR),
                YearMetadata(year=YEAR, highest_ticket_number=100),
                Item(name="Preis", quantity=1, donator_id=donator.id, year=YEAR, unit_price=5),
            ]
        )
        session.commit()
    finally:
        session.close()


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


def _draw_count(org_id):
    session = get_org_session(org_id)
    try:
        return session.execute(
            select(func.count(DrawResult.id)).where(DrawResult.year == YEAR)
        ).scalar_one()
    finally:
        session.close()


def _draw_while_another_draw_holds_year_lock(app, client, headers, org_id, body):
    """POST a draw while a first draw holds the year lock; return the response."""
    _seed(org_id)
    results = {}

    def runner():
        with app.app_context():
            try:
                results["response"] = client.post(
                    f"/api/draws/{YEAR}", headers=headers, json=body
                )
            except Exception as exc:  # noqa: BLE001 - re-raised by the test via results
                results["response"] = exc
            finally:
                db.session.remove()

    first = get_org_session(org_id)
    try:
        first.execute(
            select(YearMetadata).where(YearMetadata.year == YEAR).with_for_update()
        ).scalar_one()
        first.add(DrawResult(year=YEAR, draw_at=datetime.now(UTC)))
        first.flush()
        holder = first.execute(text("SELECT pg_backend_pid()")).scalar()

        thread = threading.Thread(target=runner, daemon=True)
        thread.start()
        blocked = _wait_until_blocked_by(org_id, holder)
        first.commit()
    finally:
        first.close()
    thread.join(WAIT_SECONDS)

    assert blocked, f"second draw did not wait for the first draw's year lock: {results}"
    assert not thread.is_alive(), "second draw still running after the first committed"
    response = results["response"]
    if isinstance(response, Exception):
        raise response
    return response


def test_second_draw_without_force_sees_the_first_after_the_lock(
    app, client, admin_auth_headers, test_organization
):
    """The waiting draw sees the committed one and refuses, no second DrawResult.

    Before #1047 it had checked before the lock, drew anyway and returned 201.
    """
    org_id = test_organization["id"]

    response = _draw_while_another_draw_holds_year_lock(
        app, client, admin_auth_headers, org_id, {}
    )

    assert response.status_code == 409, response.get_json()
    assert response.get_json()["error_code"] == "draw.already_exists"
    assert _draw_count(org_id) == 1


def test_second_draw_with_force_redraws_after_the_lock(
    app, client, admin_auth_headers, test_organization
):
    """With ``force`` the waiting draw still re-draws, as a forced re-run always did."""
    org_id = test_organization["id"]

    response = _draw_while_another_draw_holds_year_lock(
        app, client, admin_auth_headers, org_id, {"force": True}
    )

    assert response.status_code == 201, response.get_json()
    assert _draw_count(org_id) == 2
