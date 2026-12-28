"""Tests for the customer-account (Account Mode) routes."""

from datetime import date

import pytest

from app import db, limiter
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters around each test in this file.

    Same rationale as demo_routes_test.py's fixture of the same name: the
    session-scoped `app` fixture means the Limiter's in-memory storage
    persists across every test in the whole pytest session — this file
    calls register/login several times per test, which would otherwise
    accumulate toward the shared "10 per minute" limit and make later
    tests flaky depending on run order.
    """
    limiter.storage.reset()
    yield
    limiter.storage.reset()


def _seed_blank_winning_number(org_id, year=2026, number=1):
    session = get_org_session(org_id)
    wn = WinningNumber(customer_id=None, number=number, year=year)
    session.add(wn)
    session.commit()
    claim_secret = str(wn.claim_secret)
    session.close()
    return claim_secret


class TestCustomerAccountRegister:
    """Test cases for POST /api/public/customer-portal/account/register."""

    def test_register_success(self, client):
        """A valid registration returns usable tokens and the account."""
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        assert response.status_code == 201
        data = response.get_json()
        assert "access_token" in data
        # E1 (#996): the refresh token is only ever an HttpOnly cookie.
        assert "refresh_token" not in data
        assert data["account"]["email"] == "buyer@example.com"
        assert "password_hash" not in data["account"]

    def test_register_duplicate_email(self, client):
        """A second registration with the same email is rejected."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "dup@example.com", "password": "SecurePass123!"},
        )

        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "dup@example.com", "password": "AnotherPass456!"},
        )

        assert response.status_code == 409
        assert response.get_json()["error_code"] == "customer_account.email_exists"

    def test_register_weak_password_rejected(self, client):
        """A too-short password is rejected."""
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "short"},
        )

        assert response.status_code == 400

    @pytest.mark.parametrize(
        "email", ["not-an-email", "a" * 250 + "@example.com", "", "   "]
    )
    def test_register_invalid_email_has_its_error_code(self, client, email):
        """A malformed or empty email is a ValidationError with ``user.email_invalid`` (#1011)."""
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "user.email_invalid"

    @pytest.mark.parametrize("password", ["Aa1!" + "a" * 96, "Aa1!" + "ä" * 36])
    def test_register_password_over_72_bytes_is_rejected(self, client, password):
        """bcrypt cannot hash more than 72 bytes: a clear 400, not a 500 (#1002 review)."""
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": password},
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "customer_account.password_too_long"


class TestCustomerAccountLogin:
    """Test cases for POST /api/public/customer-portal/account/login."""

    def test_login_success(self, client):
        """Correct credentials return usable tokens."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        response = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        assert response.status_code == 200
        assert "access_token" in response.get_json()

    def test_login_wrong_password(self, client):
        """A wrong password returns 401 with the generic error_code."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        response = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": "buyer@example.com", "password": "WrongPass456!"},
        )

        assert response.status_code == 401
        assert (
            response.get_json()["error_code"] == "customer_account.invalid_credentials"
        )

    @pytest.mark.parametrize("email", ["buyer@example.com", "nobody@example.com"])
    def test_login_password_over_72_bytes_is_401_not_500(self, client, email):
        """An over-long password at login is the generic 401 for known and unknown emails."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        response = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": email, "password": "Aa1!" + "ä" * 36},
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "customer_account.invalid_credentials"

    def test_login_accepts_email_with_other_case_and_spaces(self, client):
        """Login normalises the email the same way registration does."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "Buyer@Example.com", "password": "SecurePass123!"},
        )

        response = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": " BUYER@example.com ", "password": "SecurePass123!"},
        )

        assert response.status_code == 200

    def test_unknown_email_and_wrong_password_get_identical_responses(self, client):
        """Status and body must not reveal whether the email is registered (#1002)."""
        client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer@example.com", "password": "SecurePass123!"},
        )

        wrong_password = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": "buyer@example.com", "password": "WrongPass456!"},
        )
        unknown_email = client.post(
            "/api/public/customer-portal/account/login",
            json={"email": "nobody@example.com", "password": "WrongPass456!"},
        )

        def _body(response):
            # The per-response timestamp necessarily differs; everything else must not.
            return {k: v for k, v in response.get_json().items() if k != "timestamp"}

        assert wrong_password.status_code == unknown_email.status_code == 401
        assert _body(wrong_password) == _body(unknown_email)


class TestCustomerAccountClaim:
    """Test cases for POST /api/public/customer-portal/account/claim/<org_slug>."""

    def _register_and_get_headers(self, client, email="buyer@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_claim_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected (must be a customer_account token)."""
        response = client.post(
            "/api/public/customer-portal/account/claim/some-org",
            json={"claim_secret": "00000000-0000-0000-0000-000000000000"},
            headers=auth_headers,
        )

        assert response.status_code == 403
        assert (
            response.get_json()["error_code"] == "auth.customer_account_required"
        )

    def test_claim_without_any_token_is_rejected(self, client):
        """No Authorization header at all returns 401."""
        response = client.post(
            "/api/public/customer-portal/account/claim/some-org",
            json={"claim_secret": "00000000-0000-0000-0000-000000000000"},
        )

        assert response.status_code == 401

    def test_claim_invalid_uuid_returns_400(self, client, test_organization):
        """A malformed claim_secret returns 400 with an error_code."""
        headers = self._register_and_get_headers(client)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": "not-a-uuid"},
            headers=headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"] == "winning_number.invalid_claim_secret"
        )

    def test_claim_missing_claim_secret_returns_400(self, client, test_organization):
        """A claim with no claim_secret at all is rejected server-side (HAP-41).

        A logged-in customer must not be able to attach a winning number to
        their account by number alone — claim_secret is the only proof of
        ownership, so omitting it entirely (not just sending a malformed
        one, see test_claim_invalid_uuid_returns_400) must fail too. This
        is caught by claim_model's `required=True` + `validate=True` on the
        route (flask-restx's own payload validation, before the handler
        body runs), so unlike the malformed/unknown-secret cases the
        response has no `error_code` — the frontend's translateApiError
        falls back to a generic message in that case, which is acceptable
        since the failure itself (never allowing the claim) is what matters
        here, not the exact error shape.
        """
        headers = self._register_and_get_headers(client)
        _seed_blank_winning_number(test_organization["id"], number=7)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"winning_number": 7},
            headers=headers,
        )

        assert response.status_code == 400

    def test_claim_end_to_end(self, client, test_organization):
        """Register, then claim a blank winning number, end-to-end through the API."""
        headers = self._register_and_get_headers(client)
        claim_secret = _seed_blank_winning_number(test_organization["id"], number=7)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": claim_secret, "winning_number": 7},
            headers=headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["number"] == 7
        assert data["year"] == 2026

    def test_claim_missing_winning_number_returns_400(self, client, test_organization):
        """A claim without a winning_number is rejected (HAP-22: both fields required)."""
        headers = self._register_and_get_headers(client)
        claim_secret = _seed_blank_winning_number(test_organization["id"], number=7)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": claim_secret},
            headers=headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "winning_number.number_required"

    def test_claim_mismatched_winning_number_returns_400(self, client, test_organization):
        """A winning_number that doesn't match the claim_secret is rejected (HAP-22)."""
        headers = self._register_and_get_headers(client)
        claim_secret = _seed_blank_winning_number(test_organization["id"], number=7)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": claim_secret, "winning_number": 999},
            headers=headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"]
            == "winning_number.claim_number_mismatch"
        )

    def test_claim_unknown_secret_returns_404(self, client, test_organization):
        """An unknown claim_secret returns 404 with an error_code."""
        headers = self._register_and_get_headers(client)

        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={
                "claim_secret": "00000000-0000-0000-0000-000000000000",
                "winning_number": 1,
            },
            headers=headers,
        )

        assert response.status_code == 404
        assert (
            response.get_json()["error_code"]
            == "winning_number.claim_secret_not_found"
        )

    def test_claim_is_rate_limited(self, client, test_organization):
        """Repeated claim attempts are throttled (defense-in-depth, HAP-22 follow-up)."""
        headers = self._register_and_get_headers(client)

        responses = [
            client.post(
                f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
                json={
                    "claim_secret": "00000000-0000-0000-0000-000000000000",
                    "winning_number": 1,
                },
                headers=headers,
            )
            for _ in range(11)
        ]

        assert responses[-1].status_code == 429

    def test_claim_by_different_account_returns_409(self, client, test_organization):
        """A second account cannot claim an already-linked ticket."""
        headers1 = self._register_and_get_headers(client, email="first@example.com")
        headers2 = self._register_and_get_headers(client, email="second@example.com")
        claim_secret = _seed_blank_winning_number(test_organization["id"])

        client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": claim_secret, "winning_number": 1},
            headers=headers1,
        )
        response = client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": claim_secret, "winning_number": 1},
            headers=headers2,
        )

        assert response.status_code == 409
        assert response.get_json()["error_code"] == "winning_number.already_claimed"


def _seed_assignment_for_account(org_id, account_id, status="offen", number=7):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=2026, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=2026)
    session.add(draw_result)
    session.flush()
    customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
    session.add(customer)
    session.flush()
    wn = WinningNumber(customer_id=customer.id, number=number, year=2026)
    session.add(wn)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(2026, 12, 3),
        winning_number=number,
        status=status,
    )
    session.add(assignment)
    if not session.query(DeliveryMethod).filter_by(year=2026).first():
        session.add_all(
            [
                DeliveryMethod(year=2026, name="Versand", is_default=True),
                DeliveryMethod(year=2026, name="Abholung", is_default=True),
            ]
        )
    session.commit()
    assignment_id = assignment.id
    session.close()
    return assignment_id


class TestCustomerAccountAssignments:
    """Test cases for GET .../account/assignments/<org_slug>."""

    def _register_and_get_headers(self, client, email="buyer@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, response.get_json()["account"]["id"]

    def test_lists_own_assignments(self, client, test_organization):
        """Returns the assignments linked to the calling account."""
        headers, account_id = self._register_and_get_headers(client)
        _seed_assignment_for_account(test_organization["id"], account_id)

        response = client.get(
            f"/api/public/customer-portal/account/assignments/{test_organization['slug']}",
            headers=headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 1
        assert data[0]["status"] == "offen"

    def test_requires_customer_account_token(self, client, auth_headers, test_organization):
        """A regular org User token is rejected."""
        response = client.get(
            f"/api/public/customer-portal/account/assignments/{test_organization['slug']}",
            headers=auth_headers,
        )

        assert response.status_code == 403


class TestCustomerAccountAssignmentsAcrossOrgs:
    """Test cases for GET .../account/assignments (HAP-45, no org_slug)."""

    def _register_and_get_headers(self, client, email="buyer@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, response.get_json()["account"]["id"]

    def test_lists_own_assignments_across_orgs(self, client, test_organization):
        """Returns this account's assignments, labeled with the org they came from."""
        headers, account_id = self._register_and_get_headers(client)
        _seed_assignment_for_account(test_organization["id"], account_id)
        db.session.add(
            CustomerAccountOrgLink(
                customer_account_id=account_id,
                organization_id=test_organization["id"],
            )
        )
        db.session.commit()

        response = client.get(
            "/api/public/customer-portal/account/assignments", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 1
        assert data[0]["organization_slug"] == test_organization["slug"]

    def test_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected."""
        response = client.get(
            "/api/public/customer-portal/account/assignments", headers=auth_headers
        )

        assert response.status_code == 403

    def test_returns_empty_list_for_an_account_with_no_claims(self, client):
        """A brand-new account with no links gets an empty list, not an error."""
        headers, _ = self._register_and_get_headers(client)

        response = client.get(
            "/api/public/customer-portal/account/assignments", headers=headers
        )

        assert response.status_code == 200
        assert response.get_json() == []


class TestCustomerAccountAssignmentChange:
    """Test cases for PUT .../account/assignments/<org_slug>/<assignment_id>."""

    def _register_and_get_headers(self, client, email="buyer@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, response.get_json()["account"]["id"]

    def test_applies_directly_while_offen(self, client, test_organization):
        """A change to an 'offen' assignment applies immediately."""
        headers, account_id = self._register_and_get_headers(client)
        assignment_id = _seed_assignment_for_account(
            test_organization["id"], account_id, status="offen"
        )

        response = client.put(
            f"/api/public/customer-portal/account/assignments/{test_organization['slug']}/{assignment_id}",
            json={"delivery_method": "Abholung"},
            headers=headers,
        )

        assert response.status_code == 200
        assert response.get_json()["delivery_method"] == "Abholung"

    def test_unknown_assignment_returns_404(self, client, test_organization):
        """A non-existent or unowned assignment id returns 404."""
        headers, _ = self._register_and_get_headers(client)

        response = client.put(
            f"/api/public/customer-portal/account/assignments/{test_organization['slug']}/999999",
            json={"delivery_method": "Abholung"},
            headers=headers,
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "draw_assignment.not_found"


class TestContactRoutes:
    """Test cases for GET/PUT .../account/contact/<org_slug>."""

    def _register_and_get_headers(self, client, email="buyer@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_get_returns_all_null_for_a_brand_new_account(self, client, test_organization):
        """A brand-new account with no Customer row yet gets all-null fields."""
        headers = self._register_and_get_headers(client)

        response = client.get(
            f"/api/public/customer-portal/account/contact/{test_organization['slug']}",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.get_json()["first_name"] is None
        assert response.get_json()["pending_contact_change"] is None

    def test_get_returns_the_account_email(self, client, test_organization):
        """The Konto header reads the email here — the JWT carries no email claim."""
        headers = self._register_and_get_headers(client, email="header@example.com")

        response = client.get(
            f"/api/public/customer-portal/account/contact/{test_organization['slug']}",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.get_json()["email"] == "header@example.com"

    def test_put_stages_a_pending_change(self, client, test_organization):
        """PUT never applies directly — it stages a pending_contact_change."""
        headers = self._register_and_get_headers(client)

        response = client.put(
            f"/api/public/customer-portal/account/contact/{test_organization['slug']}",
            headers=headers,
            json={
                "first_name": "Grace",
                "last_name": "Hopper",
                "street": "Navy Yard 1",
                "city": "Arlington",
                "postal_code": "22202",
            },
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["first_name"] is None
        assert data["pending_contact_change"]["first_name"] == "Grace"

    def test_put_rejects_a_blank_field_with_translated_error_code(self, client, test_organization):
        """A blank required field returns 400 with a per-field error_code."""
        headers = self._register_and_get_headers(client)

        response = client.put(
            f"/api/public/customer-portal/account/contact/{test_organization['slug']}",
            headers=headers,
            json={
                "first_name": "",
                "last_name": "Hopper",
                "street": "Navy Yard 1",
                "city": "Arlington",
                "postal_code": "22202",
            },
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "contact_change.first_name_required"

    def test_requires_authentication(self, client, test_organization):
        """No Authorization header at all returns 401."""
        response = client.get(
            f"/api/public/customer-portal/account/contact/{test_organization['slug']}"
        )

        assert response.status_code == 401
