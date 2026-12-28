# Design: HAP-22 — Account Mode (Authenticate a Number with its `claim_secret`)

**Date**: 2026-08-24
**Status**: Approved (self-approved under this session's standing autonomy authorization; usability flow confirmed directly with the user — see "Confirmed with user" below)
**Ticket**: HAP-22 (Story, Epic HAP-15 "Code Observation & Vault")
**Classification**: Architectural — a third JWT principal type (`CustomerAccount`, global, spans orgs), a new claim-linking flow, and new PWA screens (register/login/claim) with routing infrastructure that doesn't exist yet.
**Depends on**: HAP-25 (done, PR #360) — `WinningNumber.claim_secret` and nullable `customer_id` already exist.

## Confirmed with user (usability)

- The visitor enters **one code only** (the `claim_secret`, scanned via QR or typed) — never the winning number separately. The secret alone identifies the exact `WinningNumber` row.
- **Org context comes from the URL** (`/kunde/<org_slug>/claim/<secret>`), never a typed field — `claim_secret` is only unique within one org's schema, and the QR code already encodes the org slug.
- **One `WinningNumber` (scoped by org) can only ever be linked to one `CustomerAccount`.** A claim attempt by a *different* already-authenticated account than the one currently linked is rejected (`AlreadyExistsError`). A claim attempt by the *same* account that already owns it is treated as an idempotent success (e.g. re-scanning the same ticket on a second device to sync) — not an error.

## Goal (from the ticket)

1. Registration links a winning number + its `claim_secret` (single code) to a `customer_account`.
2. QR scan fills the code automatically (via the URL, not a form field — see above). Two scan paths satisfy this: the phone's stock camera opening the printed deep link, and — added by [HAP-48](2026-09-15-hap48-qr-scanner-design.md) — an in-app scanner at `/kunde/<org_slug>/claim` that reads the same QR code and hands off to that deep link, so both number and secret arrive without typing.
3. After linking, the number is available for cloud sync / status tracking (future tickets build on this; this ticket only establishes the link).

## Architecture

### 1. `CustomerAccount` — new model, **default (shared) bind**, not org-bind

A global login, spanning orgs — this is the entire reason it can't live in any one org's schema (per `customer-pwa.md` §2.1's `customer_account` entity).

```python
class CustomerAccount(Base):
    __tablename__ = "customer_account"
    # no __bind_key__ — default bind, like User/SuperAdmin

    id = db.Column(Uuid, primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=...)
    updated_at = db.Column(db.DateTime, nullable=False, default=..., onupdate=...)
```

`set_password`/`check_password` via bcrypt, mirroring `User`/`SuperAdmin` exactly (same min-length-8 rule). Migration on the **default** bind (head `2d32c19fadce`), following `84a21b38fb38_add_super_admin_table.py`'s shape.

### 2. A third JWT principal type — new claims shape, new decorator

Per the research: `User` claims carry `organization_id`+`role`; `SuperAdmin` claims carry neither. A `CustomerAccount` token with *also* neither would be indistinguishable from a SuperAdmin token to `super_admin_required` (which only checks the *absence* of `organization_id`) — a real, exploitable gap if left as-is.

Fix: every `CustomerAccount` token carries an explicit discriminator claim `"principal_type": "customer_account"`. New additions, all in `app/core/shared/utils/auth.py`:

- `customer_account_required` — decorator requiring `claims.get("principal_type") == "customer_account"`.
- `super_admin_required` gets one added condition: also reject if `principal_type == "customer_account"` (closing the gap above) — the only change to existing auth code this ticket makes, and it's strictly narrowing (a SuperAdmin token is unaffected, since it never sets this claim).
- `AuthService.generate_tokens` is extended to branch on `isinstance(principal, CustomerAccount)` and emit `{"principal_type": "customer_account"}` as the additional claims (no `organization_id`, no `role` — a customer account has neither).

### 3. `Customer.portal_account_id` — new nullable column, org-bind migration

```python
portal_account_id = db.Column(Uuid, db.ForeignKey("customer_account.id"), nullable=True, index=True)
```

Wait — `customer_account` lives in the *default* bind's schema, while `Customer` lives in each org's own schema. A `ForeignKey` string reference across schema-translated binds needs the fully-qualified table name form SQLAlchemy's `schema_translate_map` won't rewrite (the FK must point at the literal shared-schema table, not get translated into `org_<uuid>.customer_account` which doesn't exist). This is resolved by NOT declaring a DB-level `ForeignKey` constraint across the bind boundary (cross-schema FKs between the default schema and per-org schemas aren't practical with this app's schema-translate-map architecture) — `portal_account_id` is a plain indexed `Uuid` column, application-enforced, not DB-FK-enforced. This mirrors how the rest of the multi-org design already treats `organization_id` on `User` (same-schema FK, fine) versus any hypothetical cross-schema reference (none exist elsewhere in the codebase to date — this is the first one, and the plain-column-no-FK treatment is the correct, minimal pattern for it).

### 4. `CustomerAccountService` — new, `app/features/membership/customer_account/domain/`

New feature module (not nested under the existing org-scoped `membership/customer/`, since this is explicitly NOT org-scoped) — `app/features/membership/customer_account/domain/{models.py, services.py}`, `api/{api_models.py, routes.py}`.

- `register(email, password, first_name=None, last_name=None) -> CustomerAccount` — `AlreadyExistsError` (`error_code="customer_account.email_exists"`) if the email is taken.
- `authenticate(email, password) -> CustomerAccount` — `AuthenticationError` (`error_code="customer_account.invalid_credentials"`) on any mismatch (same "don't distinguish wrong-email from wrong-password" principle as `AuthService`).
- `claim_winning_number(customer_account_id, org_slug, claim_secret) -> WinningNumber`:
  1. Resolve the org via `get_public_org_session(org_slug)` (reused as-is, propagates `organization.not_found`).
  2. Look up `WinningNumber` by `claim_secret` in that org's schema. `NotFoundError` (`error_code="winning_number.claim_secret_not_found"`) if none.
  3. If `wn.customer_id` is set: resolve that `Customer`'s `portal_account_id`.
     - If it equals `customer_account_id` → **idempotent success**, return the existing row unchanged (confirmed usability decision).
     - If it's a different account (or `None` — claimed by an org-admin-entered `Customer` who never linked a PWA account) → `AlreadyExistsError` (`error_code="winning_number.already_claimed"`).
  4. Otherwise (blank ticket, `customer_id IS NULL`): find-or-create a `Customer` row in this org for this `customer_account_id` (look up by `portal_account_id` first — a returning visitor claiming a second ticket in the same org reuses their existing per-org `Customer` row; only create a new one if none exists yet), set `wn.customer_id` to it, commit.

  This find-or-create-by-`portal_account_id` (not by name/email matching) is new logic — deliberately simple and exact-match only, avoiding the much harder "is this the same person" fuzzy-matching problem entirely.

### 5. Routes — new `customer_account_ns`, mounted at `/api/public/customer-portal/account`

- `POST /register` — public, rate-limited (`@limiter.limit("10 per minute")`, mirroring `/api/demo/start`). Body `{email, password, first_name?, last_name?}`. Returns tokens (same shape as `/api/auth/login`).
- `POST /login` — public, same rate limit. Body `{email, password}`. Returns tokens.
- `POST /claim/<org_slug>` — `@customer_account_required`. Body `{"claim_secret": "..."}`. Returns the claimed `WinningNumber`'s public-safe shape (day/number — no PII beyond what the account itself owns).

### 6. Frontend (`App/CustomerPWA`) — routing introduced now

Stage 1's "no router, YAGNI" note from HAP-20 explicitly said router support arrives "in a later HAP ticket" — this is that ticket; Account Mode is multi-screen by nature (register, login, claim, calendar).

- Add `react-router-dom` (first real dependency addition since HAP-20).
- Routes: `/kunde/:orgSlug` (index → `PublicCalendarScreen`, unchanged), `/kunde/:orgSlug/register`, `/kunde/:orgSlug/login`, `/kunde/:orgSlug/claim/:secret`.
- `ClaimScreen`: reads `secret` from the route param (prefilled, not user-typed, when reached via QR); if not authenticated, prompts register/login first (preserving the pending claim across that redirect via a query param or local component state), then calls the claim endpoint.
- New `hooks/useAuthToken` (localStorage-backed, mirrors `useWatchedNumbers`'s shape) to persist the customer-account JWT across page loads.
- New `services/customerAccountService/` for register/login/claim calls.

## Out of scope

- Cloud sync of `useWatchedNumbers`'s guest-mode localStorage list into the account once logged in (a real future UX nicety, not in this ticket's ACs).
- Push notifications, status tracking UI (separate epics, HAP-18/HAP-23).
- Password reset / email verification (not mentioned in the ticket; flagged as a known gap for a production launch, not blocking this ticket).

## Testing

- `customer_account_model_test.py`: password hashing round-trip, email uniqueness.
- `customer_account_service_test.py`: register (success + duplicate email), authenticate (success + wrong password, generic error both ways), claim (blank ticket → linked; same-account re-claim → idempotent; different-account claim → rejected; unknown secret → 404; unknown org → 404).
- Route tests: register/login return usable tokens; claim requires `customer_account_required` (rejects a `User`/`SuperAdmin` token, not just "no token"); end-to-end (register → claim → verify `WinningNumber.customer_id` actually points at the right `Customer`, and that `Customer.portal_account_id` is set).
- Frontend: routing smoke test (each path renders its screen), `ClaimScreen` prefills from the URL param, register→claim and login→claim flows.
