"""Tests for the donor switch ``raffle_items_on_single_day`` (#47), through the real API."""

from contextlib import contextmanager

import pytest
from flask import g
from sqlalchemy import select

from app.core.shared.db.org_engine import get_org_session
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.item.domain.item_service_test import (
    _create_block,
    _create_donator,
    _create_item,
    _mark_draw_done,
)
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

# Grant the feature permissions the helper routes need.
pytestmark = pytest.mark.grant_permissions("items", "donors", "draws")

YEAR = 2031
NO_COMMON_DAY = "donator.single_day_no_common_day"
LOCKED = "donator.single_day_assignments_locked"


@contextmanager
def _org_session(client, organization):
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(organization["id"])
        yield g.org_session


@pytest.fixture
def api(client, auth_headers):
    """Small helper around the routes used here."""

    class Api:
        donator_id = _create_donator(client, auth_headers)

        def item(self, days=(1, 24), **overrides):
            data = {"donator_id": self.donator_id, "year": YEAR, "quantity": 3, **overrides}
            return _create_item(
                client, auth_headers, raffle_start_day=days[0], raffle_end_day=days[1], **data
            )

        def get_item(self, item_id):
            return client.get(f"/api/items/{item_id}", headers=auth_headers).get_json()

        def put_item(self, item_id, **data):
            return client.put(f"/api/items/{item_id}", json=data, headers=auth_headers)

        def put_donator(self, donator_id=None, **data):
            return client.put(
                f"/api/donators/{donator_id or self.donator_id}", json=data, headers=auth_headers
            )

        def switch(self, on=True, donator_id=None):
            return self.put_donator(donator_id, raffle_items_on_single_day=on)

        def block(self, **kwargs):
            return _create_block(client, auth_headers, **kwargs)

        def donator(self, name):
            return _create_donator(client, auth_headers, name=name)

        def get_donator(self):
            return client.get(f"/api/donators/{self.donator_id}", headers=auth_headers).get_json()

    return Api()


def _assert_error(response, code):
    assert response.status_code == 400, response.get_json()
    assert response.get_json()["error_code"] == code


class TestSwitch:
    """Switching the donor flag."""

    def test_defaults_to_false_and_can_be_created_on(self, client, auth_headers, api):
        assert api.get_donator()["raffle_items_on_single_day"] is False
        response = client.post(
            "/api/donators/",
            json={"name": "Bakery", "raffle_items_on_single_day": True},
            headers=auth_headers,
        )
        assert response.status_code == 201
        assert response.get_json()["raffle_items_on_single_day"] is True

    def test_switching_on_removes_assignments_and_reports_the_number(self, api):
        block = api.block()
        first = api.item(block_assignments=[{"block_id": block, "quantity": 1}]).get_json()["id"]
        second = api.item(block_assignments=[{"block_id": block, "quantity": 2}]).get_json()["id"]
        other = api.item(
            donator_id=api.donator("Other"), block_assignments=[{"block_id": block, "quantity": 1}]
        ).get_json()["id"]

        response = api.switch()

        assert response.status_code == 200
        assert response.get_json()["raffle_items_on_single_day"] is True
        assert response.get_json()["removed_block_assignments"] == 2
        assert api.get_item(first)["block_assignments"] == []
        assert api.get_item(second)["block_assignments"] == []
        assert len(api.get_item(other)["block_assignments"]) == 1

    def test_switching_off_and_other_edits_report_zero(self, api):
        assert api.switch().get_json()["removed_block_assignments"] == 0
        response = api.put_donator(name="Renamed")
        assert response.get_json()["raffle_items_on_single_day"] is True
        assert response.get_json()["removed_block_assignments"] == 0
        assert api.switch(False).get_json()["raffle_items_on_single_day"] is False

    def test_no_common_day_is_rejected_and_changes_nothing(self, api):
        block = api.block(start_day=1, end_day=5)
        item = api.item((1, 5), block_assignments=[{"block_id": block, "quantity": 1}])
        api.item((6, 9))
        _assert_error(api.put_donator(name="New", raffle_items_on_single_day=True), NO_COMMON_DAY)
        donator = api.get_donator()
        assert donator["raffle_items_on_single_day"] is False
        assert donator["name"] == "Test Donator"
        assert len(api.get_item(item.get_json()["id"])["block_assignments"]) == 1

    def test_years_are_checked_separately(self, api):
        api.item((1, 5), year=YEAR)
        api.item((6, 9), year=YEAR + 1)
        assert api.switch().status_code == 200

    def test_drawn_year_is_neither_checked_nor_changed(self, client, test_organization, api):
        block = api.block(start_day=1, end_day=5)
        old = api.item((1, 5), block_assignments=[{"block_id": block, "quantity": 1}])
        api.item((6, 9))
        _mark_draw_done(client, test_organization, year=YEAR)
        response = api.switch()
        assert response.status_code == 200
        assert response.get_json()["removed_block_assignments"] == 0
        assert len(api.get_item(old.get_json()["id"])["block_assignments"]) == 1

    def test_detail_tells_how_many_assignments_switching_on_would_remove(
        self, client, test_organization, api
    ):
        """Only open years count, and the list does not carry the (per-donor) number."""
        block = api.block()
        assignment = [{"block_id": block, "quantity": 1}]
        api.item(block_assignments=assignment)
        api.item(year=YEAR + 1, block_assignments=assignment)
        api.item(year=YEAR + 1, block_assignments=assignment)
        api.item(donator_id=api.donator("Other"), block_assignments=assignment)
        assert api.get_donator()["removable_block_assignments"] == 3
        _mark_draw_done(client, test_organization, year=YEAR)
        assert api.get_donator()["removable_block_assignments"] == 2
        assert api.switch().get_json()["removed_block_assignments"] == 2
        assert api.get_donator()["removable_block_assignments"] == 0


class TestItemsOfSwitchedDonator:
    """Creating and editing prizes while the donor switch is on."""

    def test_assignments_are_locked_on_every_path(self, client, auth_headers, api):
        block = api.block()
        api.switch()
        assignment = {"block_id": block, "quantity": 1}
        _assert_error(api.item(block_assignments=[assignment]), LOCKED)
        item = api.item().get_json()["id"]
        _assert_error(api.put_item(item, block_assignments=[assignment]), LOCKED)
        _assert_error(
            client.post(f"/api/items/{item}/blocks", json=assignment, headers=auth_headers), LOCKED
        )
        assert api.put_item(item, block_assignments=[]).status_code == 200
        api.switch(False)
        assert api.put_item(item, block_assignments=[assignment]).status_code == 200

    def test_donor_switch_wins_over_item_switch(self, api):
        block = api.block()
        api.switch()
        item = api.item(raffle_as_single_block=True).get_json()
        assert item["raffle_as_single_block"] is True
        response = api.put_item(item["id"], block_assignments=[{"block_id": block, "quantity": 1}])
        _assert_error(response, LOCKED)

    def test_range_without_common_day_is_rejected(self, api):
        api.switch()
        assert api.item((1, 10)).status_code == 201
        _assert_error(api.item((11, 24)), NO_COMMON_DAY)
        second = api.item((10, 24)).get_json()["id"]
        _assert_error(api.put_item(second, raffle_start_day=11), NO_COMMON_DAY)
        # Rejected writes leave nothing behind.
        assert api.get_item(second)["raffle_start_day"] == 10
        assert api.item((10, 12)).status_code == 201

    def test_single_item_may_move_freely(self, api):
        api.switch()
        item = api.item((1, 5)).get_json()["id"]
        assert api.put_item(item, raffle_start_day=20, raffle_end_day=24).status_code == 200

    def test_moving_item_to_switched_donator(self, api):
        block = api.block(start_day=1, end_day=5)
        target = api.donator("Target")
        api.switch(donator_id=target)
        api.item((1, 10), donator_id=target)
        item = api.item((1, 10), block_assignments=[{"block_id": block, "quantity": 1}]).get_json()["id"]
        late = api.item((11, 24)).get_json()["id"]

        response = api.put_item(item, donator_id=target)
        assert response.status_code == 200
        assert response.get_json()["donator_id"] == target
        assert response.get_json()["block_assignments"] == []
        _assert_error(api.put_item(late, donator_id=target), NO_COMMON_DAY)

    def test_moving_item_away_unlocks_it(self, api):
        block = api.block()
        api.switch()
        item = api.item().get_json()["id"]
        response = api.put_item(
            item,
            donator_id=api.donator("Free"),
            block_assignments=[{"block_id": block, "quantity": 1}],
        )
        assert response.status_code == 200
        assert len(response.get_json()["block_assignments"]) == 1


class TestDraw:
    """The stored switch reaches the draw."""

    @pytest.fixture(autouse=True)
    def _metadata(self, client, test_organization):
        with _org_session(client, test_organization) as session:
            session.add(
                YearMetadata(
                    year=YEAR, highest_ticket_number=500, max_double_winners=5, max_triple_winners=3
                )
            )
            session.commit()

    def test_all_prizes_of_the_donor_share_one_day(
        self, client, admin_auth_headers, test_organization, api
    ):
        api.switch()
        mine = {api.item(days).get_json()["id"] for days in ((1, 12), (8, 24), (5, 10))}
        api.item(donator_id=api.donator("Other"), quantity=20)
        response = client.post(f"/api/draws/{YEAR}", headers=admin_auth_headers, json={})
        assert response.status_code == 201, response.get_json()
        with _org_session(client, test_organization) as session:
            draw = session.execute(select(DrawResult).filter_by(year=YEAR)).scalar_one()
            drawn = [a for a in draw.assignments if a.item_id in mine]
            assert len(drawn) == 9
            days = {a.draw_date.day for a in drawn}
            assert len(days) == 1
            assert days <= {8, 9, 10}
            assert draw.single_day_donator_ids == [api.donator_id]

    def test_draw_records_the_donors_the_rule_applied_to(
        self, client, admin_auth_headers, test_organization, api
    ):
        """The record stays as drawn; the switch itself may change afterwards."""
        idle = api.donator("No prizes")
        api.switch()
        api.switch(donator_id=idle)
        api.item()
        api.item(donator_id=api.donator("Other"))
        url = f"/api/draws/{YEAR}"
        drawn = client.post(url, headers=admin_auth_headers, json={}).get_json()
        mine = [{"id": api.donator_id, "name": "Test Donator"}]
        assert drawn["single_day_donators"] == mine

        api.switch(False)
        redrawn = client.post(url, headers=admin_auth_headers, json={"force": True}).get_json()
        assert redrawn["single_day_donators"] == []
        history = client.get(f"{url}/all", headers=admin_auth_headers).get_json()["draws"]
        assert [d["single_day_donators"] for d in history] == [[], mine]

        with _org_session(client, test_organization) as session:
            session.add(DrawResult(year=YEAR + 1))  # drawn before the rule was recorded
            session.commit()
        latest = client.get(f"/api/draws/{YEAR + 1}/latest", headers=admin_auth_headers)
        assert latest.get_json()["single_day_donators"] is None

    def test_redraw_without_common_day_fails_cleanly(
        self, client, admin_auth_headers, test_organization, api
    ):
        """A drawn year is not checked on switching, so the forced re-draw checks it."""
        api.item((1, 5))
        api.item((6, 9))
        url = f"/api/draws/{YEAR}"
        assert client.post(url, headers=admin_auth_headers, json={}).status_code == 201
        assert api.switch().status_code == 200
        response = client.post(url, headers=admin_auth_headers, json={"force": True})
        _assert_error(response, "draw.donator_no_common_day")
        # Named for the user, but not in the message: that one is logged.
        assert response.get_json()["fields"] == {"donators": "Test Donator"}
        assert "Test Donator" not in response.get_json()["message"]
        with _org_session(client, test_organization) as session:
            draws = session.execute(select(DrawResult).filter_by(year=YEAR)).scalars().all()
            assert [d.superseded_at for d in draws] == [None]
            assert len(session.execute(select(Item).filter_by(year=YEAR)).all()) == 2
        # The advice in the message works: prizes are locked, the switch is not.
        assert api.switch(False).status_code == 200
        response = client.post(url, headers=admin_auth_headers, json={"force": True})
        assert response.status_code == 201, response.get_json()
