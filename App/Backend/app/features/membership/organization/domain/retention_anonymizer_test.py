"""Org-schema side of the retention run: no PII, claim secrets, logo files (#861)."""

import os
import uuid
from datetime import UTC, date, datetime

import pytest

from app.core.anonymize.rules_org import ORG_RULES
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.utils.claim_secret_crypto import hash_claim_secret
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

TODAY = date(2030, 6, 1)  # past both default periods for 2023 data
OLD = datetime(2023, 12, 1, tzinfo=UTC).replace(tzinfo=None)
SECRET = "11111111-2222-3333-4444-555555555555"
_PII = {"DIRECT", "QUASI", "FREETEXT"}


@pytest.fixture
def org_id(app, test_organization, monkeypatch, tmp_path):
    """The test organization's id, with logo uploads in a temp dir."""
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    with app.app_context():
        yield test_organization["id"]


def _seed(org_id):
    """A fully filled customer and donor with a delivered prize and a logo file."""
    session = get_org_session(org_id)
    donator = Donator(
        name="Bäckerei Müller",
        email="info@baeckerei.example",
        phone="0611 1234",
        street="Hauptstr.",
        house_number="5",
        postal_code="65189",
        city="Wiesbaden",
        website_url="https://baeckerei.example",
        logo_path=f"org_{org_id}/1.png",
        notes="Chef heißt Hans",
        updated_at=OLD,
    )
    customer = Customer(
        first_name="Erika",
        last_name="Muster",
        email="erika@example.org",
        phone="0170 1",
        street="Weg 1",
        postal_code="65183",
        city="Wiesbaden",
        notes="Allergie",
        pending_contact_change={"street": "Neuer Weg 2"},
        updated_at=OLD,
    )
    session.add_all([donator, customer])
    session.flush()
    session.add(
        WinningNumber(customer_id=customer.id, number=7, year=2023, claim_secret=SECRET)
    )
    item = Item(
        name="Preis", quantity=1, donator_id=donator.id, year=2023, unit_price=5
    )
    draw = DrawResult(year=2023, draw_at=OLD)
    session.add_all([item, draw])
    session.flush()
    session.add(
        DrawAssignment(
            draw_result_id=draw.id,
            item_id=item.id,
            draw_date=date(2023, 12, 3),
            winning_number=7,
            status="verteilt",
            address_snapshot={"street": "Weg 1"},
            pending_change_request={"street": "Weg 3"},
            notes="Klingel defekt",
        )
    )
    session.commit()
    ids = customer.id, donator.id
    session.close()
    return ids


def _logo_file(app, org_id):
    """Write the donor's logo file where the logo service expects it."""
    directory = os.path.join(
        app.instance_path, "uploads", "donator_logos", f"org_{org_id}"
    )
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "1.png")
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG")
    return path


def _assert_scrubbed(row, table):
    """Every DIRECT/QUASI/FREETEXT column is NULL or the placeholder."""
    for column, (category, _rule) in ORG_RULES[table].items():
        if category in _PII:
            assert getattr(row, column) in (None, ANONYMIZED_PLACEHOLDER), (
                table,
                column,
            )


def test_no_pii_left_in_anonymized_rows(app, org_id):
    """Customer, donor and assignment carry no personal data after the run."""
    cid, did = _seed(org_id)
    RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    session = get_org_session(org_id)
    try:
        _assert_scrubbed(session.get(Customer, cid), "customer")
        _assert_scrubbed(session.get(Donator, did), "donators")
        _assert_scrubbed(session.query(DrawAssignment).one(), "draw_assignments")
        # Business data for draw statistics and prize records stays.
        number = session.query(WinningNumber).one()
        assert (number.customer_id, number.number, number.year) == (cid, 7, 2023)
        assert session.query(Item).one().unit_price == 5
    finally:
        session.close()


def test_claim_secret_is_regenerated(app, org_id):
    """The old claim secret no longer resolves; both stored columns changed."""
    _seed(org_id)
    session = get_org_session(org_id)
    before = session.query(WinningNumber).one()
    old_encrypted, old_hash = (
        before.claim_secret_encrypted,
        before.claim_secret_lookup_hash,
    )
    assert old_hash == hash_claim_secret(SECRET)
    session.close()

    RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    session = get_org_session(org_id)
    try:
        after = session.query(WinningNumber).one()
        assert after.claim_secret_encrypted != old_encrypted
        assert after.claim_secret_lookup_hash != old_hash
        assert after.claim_secret != SECRET
        lookup = session.query(WinningNumber).filter_by(
            claim_secret_lookup_hash=hash_claim_secret(SECRET)
        )
        assert lookup.first() is None
    finally:
        session.close()


def test_logo_file_is_removed(app, org_id):
    """The donor's logo file is deleted from disk, not just unreferenced."""
    _seed(org_id)
    path = _logo_file(app, org_id)
    RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    assert not os.path.exists(path)


def test_missing_logo_file_does_not_fail_run(app, org_id):
    """A logo path whose file is already gone is fine (idempotent)."""
    _seed(org_id)
    result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    assert result.donators == 1


def test_dry_run_keeps_secret_and_logo(app, org_id):
    """A dry run changes neither the claim secret nor the logo file."""
    _seed(org_id)
    path = _logo_file(app, org_id)
    RetentionService.run_for_org(org_id, today=TODAY)
    session = get_org_session(org_id)
    try:
        assert session.query(WinningNumber).one().claim_secret == SECRET
    finally:
        session.close()
    assert os.path.exists(path)


def test_second_run_keeps_regenerated_secret(app, org_id):
    """Idempotency: a repeated run does not touch the already new secret."""
    _seed(org_id)
    RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    session = get_org_session(org_id)
    first = session.query(WinningNumber).one().claim_secret_lookup_hash
    session.close()
    again = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    session = get_org_session(org_id)
    try:
        assert (again.customers, again.donators) == (0, 0)
        assert session.query(WinningNumber).one().claim_secret_lookup_hash == first
    finally:
        session.close()


def test_all_winning_numbers_get_new_secrets(app, org_id):
    """Every winning number of a customer is re-keyed, each with its own secret."""
    cid, _ = _seed(org_id)
    session = get_org_session(org_id)
    session.add(WinningNumber(customer_id=cid, number=8, year=2023, claim_secret="s-8"))
    session.add(WinningNumber(customer_id=cid, number=9, year=2022, claim_secret="s-9"))
    session.commit()
    session.close()

    RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    session = get_org_session(org_id)
    try:
        secrets = [n.claim_secret for n in session.query(WinningNumber)]
        assert len(secrets) == 3 and len(set(secrets)) == 3
        assert not {SECRET, "s-8", "s-9"} & set(secrets)
    finally:
        session.close()


def _logo_path_of(org_id, did):
    session = get_org_session(org_id)
    try:
        donator = session.get(Donator, did)
        assert donator is not None
        return donator.logo_path
    finally:
        session.close()


def test_failed_logo_removal_is_retried(app, org_id, monkeypatch):
    """logo_path stays while the file could not be removed; the rerun finishes."""
    _, did = _seed(org_id)
    path = _logo_file(app, org_id)
    target = "app.features.membership.organization.domain.retention_logos.os.remove"
    real_remove = os.remove

    def denied(_path):
        raise PermissionError("read-only disk")

    monkeypatch.setattr(target, denied)
    first = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    assert first.donators == 1
    assert os.path.exists(path)
    assert _logo_path_of(org_id, did) == f"org_{org_id}/1.png"
    monkeypatch.setattr(target, real_remove)

    again = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    assert again.donators == 0
    assert not os.path.exists(path)
    assert _logo_path_of(org_id, did) is None


@pytest.mark.parametrize(
    "stored",
    ["org_{other}/1.png", "org_{own}/../../../outside.png", "1.png"],
    ids=["other-org", "traversal", "no-org-folder"],
)
def test_logo_path_outside_org_folder_is_not_followed(app, org_id, stored):
    """A path outside org_<id>/ is refused: file untouched, reference kept."""
    _, did = _seed(org_id)
    value = stored.format(other=uuid.uuid4(), own=org_id)
    root = os.path.join(app.instance_path, "uploads", "donator_logos")
    target = os.path.normpath(os.path.join(root, value))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "wb") as handle:
        handle.write(b"\x89PNG")
    session = get_org_session(org_id)
    donator = session.get(Donator, did)
    assert donator is not None
    donator.logo_path = value
    session.commit()
    session.close()

    RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    assert os.path.exists(target)
    assert _logo_path_of(org_id, did) == value
