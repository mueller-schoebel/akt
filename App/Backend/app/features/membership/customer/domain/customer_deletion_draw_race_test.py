"""Deleting a customer while a draw runs for one of its years (#1043).

Both deletion paths (admin delete and the customer's own erasure request in
the portal) decide "delete or anonymize" from ``drawn_years``. Without a
lock, a draw committing between that check and the delete made the delete
cascade away the numbers of the year that had just been drawn. The deletion
now locks the ``year_metadata`` rows of the customer's years before the
check, and the draw locks its year's row before it writes.

Both orders are forced deterministically, with real Postgres row locks and
no timing assumptions: the second party is started only after the first
holds its lock, and the test waits (``pg_stat_activity``) until it is
actually blocked on that lock before letting the first party commit.
"""

import threading
import time
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, select, text

from app import db
from app.core.shared.db.org_engine import get_org_engine, get_org_session
from app.core.shared.exceptions import LockTimeoutError
from app.features.membership.customer.domain.customer_deletion import (
    delete_or_anonymize_customer,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

YEAR = 2025
OTHER_YEAR = 2026
NUMBER = 7
WAIT_SECONDS = 15
# Lock timeout for the #1049 tests, and how long they wait for the request to
# give up: well below the 10 s default, so they fail without the setting.
LOCK_TIMEOUT_MS = 300
GIVE_UP_SECONDS = 5


def _seed(org_id, portal_account_id=None, years=(YEAR,)):
    """A customer with one number per year; each year has metadata and a prize, no draw yet."""
    session = get_org_session(org_id)
    try:
        customer = Customer(
            first_name="Erika", last_name="Muster", portal_account_id=portal_account_id
        )
        donator = Donator(name="Bäckerei")
        session.add_all([customer, donator])
        session.flush()
        for year in years:
            session.add_all(
                [
                    WinningNumber(customer_id=customer.id, number=NUMBER, year=year),
                    YearMetadata(year=year, highest_ticket_number=100),
                    Item(
                        name="Preis",
                        quantity=1,
                        donator_id=donator.id,
                        year=year,
                        unit_price=5,
                    ),
                ]
            )
        session.commit()
        return customer.id
    finally:
        session.close()


class _AdminDelete:
    """The admin delete (``DELETE /api/customers/<id>`` -> ``delete_or_anonymize_customer``)."""

    def __init__(self, org, years):
        self.org = org
        self.customer_id = _seed(org["id"], years=years)

    def run(self):
        session = get_org_session(self.org["id"])
        try:
            return delete_or_anonymize_customer(session, self.org["id"], self.customer_id)
        finally:
            session.close()


class _PortalDelete:
    """The customer's own erasure request (``delete_org_data``)."""

    def __init__(self, org, years):
        self.org = org
        account = CustomerAccountService.register(
            email="race@example.org", password="SecurePass123!"
        )
        self.account_id = account.id
        self.customer_id = _seed(org["id"], portal_account_id=account.id, years=years)
        db.session.add(
            CustomerAccountOrgLink(customer_account_id=account.id, organization_id=org["id"])
        )
        db.session.commit()

    def run(self):
        result = CustomerAccountDeletionService.delete_org_data(
            self.account_id, self.org["slug"]
        )
        return "anonymized" if result["anonymized"] else "deleted"


@pytest.fixture(params=[_AdminDelete, _PortalDelete], ids=["admin", "portal"])
def deletion_path(request, app, test_organization):
    """Factory for one deletion path; seeds the customer with numbers in ``years``."""
    with app.app_context():
        yield lambda years=(YEAR,): request.param(test_organization, years)


@pytest.fixture
def deletion(deletion_path):
    """One deletion path, its customer holding a number in YEAR only."""
    return deletion_path()


def _in_app_context(app, target, results, key):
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


def _backend_pid(session):
    return session.execute(text("SELECT pg_backend_pid()")).scalar()


def _wait_until_blocked_by(org_id, holder_pid):
    """Return True once another backend waits for a lock held by ``holder_pid``.

    Keyed on the lock holder, not on the query text, so a waiting backend of
    another xdist worker cannot produce a false positive.
    """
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


def _numbers(org_id, customer_id):
    session = get_org_session(org_id)
    try:
        return [
            (n.number, n.year)
            for n in session.query(WinningNumber).filter_by(customer_id=customer_id)
        ]
    finally:
        session.close()


def _customer_exists(org_id, customer_id):
    session = get_org_session(org_id)
    try:
        return session.get(Customer, customer_id) is not None
    finally:
        session.close()


def _delete_while_draw_holds_year_lock(app, deletion):
    """Run the deletion while a second session is mid-draw for YEAR; return its outcome.

    The draw is simulated by doing what the draw does first: lock the
    year's metadata row and insert the DrawResult. The draw commits only
    once the deletion is seen blocked on that lock.
    """
    org_id = deletion.org["id"]
    draw = get_org_session(org_id)
    try:
        draw.execute(
            select(YearMetadata).where(YearMetadata.year == YEAR).with_for_update()
        ).scalar_one()
        draw.add(DrawResult(year=YEAR, draw_at=datetime.now(UTC)))
        draw.flush()

        results = {}
        thread = _in_app_context(app, deletion.run, results, "outcome")
        blocked = _wait_until_blocked_by(org_id, _backend_pid(draw))
        draw.commit()
    finally:
        draw.close()
    thread.join(WAIT_SECONDS)

    assert blocked, f"deletion did not wait for the draw's year lock: {results}"
    assert not thread.is_alive(), "deletion still running after the draw committed"
    outcome = results["outcome"]
    if isinstance(outcome, Exception):
        raise outcome
    return outcome


def test_deletion_waits_for_a_running_draw_and_anonymizes(app, deletion):
    """A draw holding its year lock makes the deletion wait, then see the draw.

    Before #1043 the deletion did not wait, saw no draw yet and deleted the
    customer together with the number of the year being drawn.
    """
    assert _delete_while_draw_holds_year_lock(app, deletion) == "anonymized"
    assert _customer_exists(deletion.org["id"], deletion.customer_id)
    assert _numbers(deletion.org["id"], deletion.customer_id) == [(NUMBER, YEAR)]


def test_two_years_only_one_being_drawn(app, deletion_path):
    """Numbers in two years, a draw running for one: anonymized, drawn number kept.

    The number of the year without a draw is deleted, as by every deletion
    of a customer with a drawn year (#985); the drawn year's stays.
    """
    deletion = deletion_path(years=(YEAR, OTHER_YEAR))

    assert _delete_while_draw_holds_year_lock(app, deletion) == "anonymized"
    assert _customer_exists(deletion.org["id"], deletion.customer_id)
    assert _numbers(deletion.org["id"], deletion.customer_id) == [(NUMBER, YEAR)]


def test_draw_waits_for_a_running_deletion(app, client, admin_auth_headers, deletion):
    """A deletion holding its year lock makes a real draw wait.

    The hook is the deletion's own lock statement (``FOR KEY SHARE`` on
    ``year_metadata``, seen via the org engine's ``after_cursor_execute``),
    not a patched Python function, so it keeps working if the deletion code
    is restructured and fails clearly if the lock is no longer taken. Right
    after that statement, the draw (``POST /api/draws/<year>``) is started
    in a thread; it must block until the deletion has committed, and then
    draws on the data without the deleted customer.
    """
    org_id = deletion.org["id"]
    engine = get_org_engine(org_id)
    results = {}
    blocked = []

    def start_draw_after_lock(conn, cursor, statement, parameters, context, executemany):
        if blocked or "year_metadata" not in statement or "FOR KEY SHARE" not in statement:
            return
        holder = conn.exec_driver_sql("SELECT pg_backend_pid()").scalar()
        results["thread"] = _in_app_context(
            app,
            lambda: client.post(f"/api/draws/{YEAR}", headers=admin_auth_headers, json={}),
            results,
            "draw",
        )
        blocked.append(_wait_until_blocked_by(org_id, holder))

    event.listen(engine, "after_cursor_execute", start_draw_after_lock)
    try:
        outcome = deletion.run()
    finally:
        event.remove(engine, "after_cursor_execute", start_draw_after_lock)

    assert "thread" in results, "the deletion never took FOR KEY SHARE on year_metadata"
    results["thread"].join(WAIT_SECONDS)
    assert not results["thread"].is_alive(), "draw still running after the deletion"
    assert blocked == [True], "the draw did not wait for the deletion's year lock"
    assert outcome == "deleted"
    assert not _customer_exists(org_id, deletion.customer_id)
    draw = results["draw"]
    assert not isinstance(draw, Exception), f"draw request raised: {draw!r}"
    assert draw.status_code == 201, draw.get_json()


def test_failed_draw_releases_its_year_lock(client, admin_auth_headers, org_session):
    """Regression test: a draw failing after its year lock does not leave it held.

    The draw code itself does not release the lock on error; the request's
    org session is closed in ``teardown_request`` (``org_context``), which
    rolls the transaction back and frees the row. This guards that teardown:
    without it every later deletion of a customer with a number in that
    year would hang on the lock.
    """
    org_session.add(YearMetadata(year=YEAR, highest_ticket_number=100))
    org_session.commit()

    response = client.post(f"/api/draws/{YEAR}", headers=admin_auth_headers, json={})

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "draw.no_items"
    org_session.execute(text("SET LOCAL lock_timeout = '500ms'"))
    org_session.execute(
        select(YearMetadata.id)
        .where(YearMetadata.year == YEAR)
        .with_for_update(read=True, key_share=True)
    ).one()
    org_session.rollback()


def test_deletion_gives_up_on_a_draw_holding_the_year_lock(app, monkeypatch, deletion):
    """A draw holding its year lock too long makes the deletion fail, not hang (#1049).

    The holder never commits while the deletion runs; with
    ``DB_LOCK_TIMEOUT_MS`` the deletion gets ``LockTimeoutError``
    (``draw.in_progress``) and leaves the customer untouched. Without the
    bound it would still be waiting when the test stops waiting.
    """
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", LOCK_TIMEOUT_MS)
    org_id = deletion.org["id"]
    results = {}
    draw = get_org_session(org_id)
    try:
        draw.execute(
            select(YearMetadata).where(YearMetadata.year == YEAR).with_for_update()
        ).scalar_one()
        thread = _in_app_context(app, deletion.run, results, "outcome")
        thread.join(GIVE_UP_SECONDS)
        still_waiting = thread.is_alive()
    finally:
        draw.rollback()
        draw.close()
    thread.join(WAIT_SECONDS)

    assert not still_waiting, "deletion still waiting for the draw's year lock"
    outcome = results["outcome"]
    assert isinstance(outcome, LockTimeoutError), f"expected LockTimeoutError, got {outcome!r}"
    assert outcome.error_code == "draw.in_progress"
    assert _customer_exists(org_id, deletion.customer_id)
    assert _numbers(org_id, deletion.customer_id) == [(NUMBER, YEAR)]


def test_admin_delete_answers_409_while_a_draw_holds_the_year_lock(
    app, client, admin_auth_headers, monkeypatch, test_organization
):
    """``DELETE /api/customers/<id>`` gives 409 ``draw.in_progress`` on a lock timeout (#1049)."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", LOCK_TIMEOUT_MS)
    org_id = test_organization["id"]
    customer_id = _seed(org_id)
    results = {}
    draw = get_org_session(org_id)
    try:
        draw.execute(
            select(YearMetadata).where(YearMetadata.year == YEAR).with_for_update()
        ).scalar_one()
        thread = _in_app_context(
            app,
            lambda: client.delete(f"/api/customers/{customer_id}", headers=admin_auth_headers),
            results,
            "response",
        )
        thread.join(GIVE_UP_SECONDS)
        still_waiting = thread.is_alive()
    finally:
        draw.rollback()
        draw.close()
    thread.join(WAIT_SECONDS)

    assert not still_waiting, "delete request still waiting for the draw's year lock"
    response = results["response"]
    assert not isinstance(response, Exception), f"delete request raised: {response!r}"
    assert response.status_code == 409, response.get_json()
    assert response.get_json()["error_code"] == "draw.in_progress"
    assert _customer_exists(org_id, customer_id)
