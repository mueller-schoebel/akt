# Multi-Org Auth & Business-Endpoint Scoping (AT-150)

Design for AT-150, building on AT-149 (fully complete — `Organization`, `SuperAdmin`, `User.organization_id`, per-org Postgres schema isolation via `get_org_engine`/`get_org_session`/`apply_org_migrations`/`OrganizationService.create_organization`). Agreed during sparring on 2026-07-24.

**Scope note (important, decided 2026-07-24):** AT-150 is not just "login" — it also covers migrating every existing business endpoint (Item, Block, Customer, WinningNumber, Donator, DrawResult, DrawAssignment, YearContext, YearMetadata, DeliveryMethod) from the global `db.session` to org-scoped sessions. Without this, AT-149's schema isolation is inert — every org admin would still see every organization's data through the existing endpoints. This is the largest single piece of work in the AT-66 epic.

## 1. Login uniqueness: org-scoped by URL, not by post-login disambiguation

`username`/`email` are unique per organization, not globally (AT-149) — two orgs may each have an "admin" user. The current `/login` endpoint does a global `User.query.filter_by(username=...)` lookup, which is now ambiguous.

**Decision:** each `Organization` gets a public, URL-safe `slug` (new field, e.g. `mein-verein-ev` — distinct from the internal UUID `id`, which stays the schema-name source and is never user-facing). Login is scoped by *how the user arrives*:

- Via an org-specific link (e.g. `/login/<slug>` in the frontend, sent as an `org_slug` field to the backend): the backend looks up the user within that org only — unambiguous, no cross-org leak.
- Via the generic/default login page (no org in the URL): the user must additionally provide the org slug in the login form alongside username/password.

**Explicitly rejected:** showing an org-picker screen *after* an ambiguous login attempt (i.e. "which of these 3 orgs did you mean?"). This would leak which organizations a given username/email exists in — a username-enumeration-across-orgs vector. The slug must be known *before* the lookup happens, never derived from a same-username match across orgs.

Super Admin login: **same `/login` endpoint**, no separate screen. Backend checks `User` (org-scoped, requires `org_slug`) first; if no `org_slug` is provided and no matching org-scoped user makes sense, it also checks `SuperAdmin` (global, no slug needed). Exact precedence/request-shape TBD in the implementation plan, but the endpoint and UI stay unified.

## 2. JWT claims

Access token gains an `organization_id` claim (`str(user.organization_id)`) for `User`-based logins. `SuperAdmin` logins carry no `organization_id` claim at all (its absence *is* the signal that this is a Super Admin token) — consistent with the epic's decision that Super Admin is role-less and org-independent. Existing `username`/`role` claims are unaffected for `User` logins; `SuperAdmin` tokens carry `username` but no `role` (SuperAdmin has no role field).

## 3. Org-context mechanism: explicit `g.org_session`, no Flask-SQLAlchemy bind magic

A `before_request` hook reads `organization_id` from the verified JWT (via `verify_jwt_in_request(optional=True)` + `get_jwt()`, or deferred to first access — implementation detail for the plan) and, if present, calls `get_org_session(organization_id)` (AT-149 Plan B), storing the result on `g.org_session`. A `teardown_request` hook closes it.

**Explicitly rejected:** dynamically overriding Flask-SQLAlchemy's `"org"` bind engine per-request so existing `Model.query` calls "just work" unchanged. This would rely on undocumented internal Flask-SQLAlchemy mechanics (bind/engine caching, session `get_bind()` overrides) and directly contradicts AT-149 Plan B's own established design principle: runtime query routing never goes through Flask-SQLAlchemy's bind system, only `SQLALCHEMY_BINDS["org"]`'s same-database fallback exists so `db.create_all()`/non-org-aware tests keep working. The explicit approach is a larger, more mechanical diff (every business service touches `g.org_session` instead of `db.session`/`Model.query`) but is transparent and consistent with the already-shipped design.

Business services affected (query via `g.org_session` instead of `db.session`/`Model.query`):

- `app/features/membership/customer/domain/services.py`, `winning_number_service.py`
- `app/features/membership/donator/domain/services.py`
- `app/features/tombola/draw/domain/draw_service.py`
- `app/features/tombola/export/domain/services.py`
- `app/features/tombola/item/domain/item_service.py`, `block_service.py`, `block_assignment_service.py`
- `app/features/tombola/year/domain/delivery_method_service.py`, `year_metadata_service.py`
- `app/features/tombola/year/domain/year_context_model.py`'s `get_current_year()`/`set_current_year()` static methods (these live on the model itself, not a separate service — same migration applies; note many other services call `YearContext.get_current_year()` internally, so this one needs to change first and carries the widest blast radius of any single file in this migration)

**Not affected** (stay on the default bind / `db.session`, unchanged): `auth_service.py`, `user_service.py`, `organization_service.py` — these operate on `User`/`Organization`/`SuperAdmin`, which live in the shared schema.

## 4. Role-check consolidation

The 6+ inline `role == "admin"` checks (mostly in `user_routes.py`) are consolidated into an `admin_required` decorator (in `app/core/shared/utils/auth.py`, alongside the existing `login_required`), since AT-150 already touches JWT claims and adds new Super-Admin-aware routes that need the same kind of check.

## 5. Org bootstrapping credential delivery

Already decided (epic-level sparring, 2026-07-23): temp password, shown once to the Super Admin when creating an org via `OrganizationService.create_organization`, delivered manually (no email). Real email-based invites are [AT-153], out of scope here.

## Out of scope (deferred)

- **[AT-153]**: real email delivery for org admin credentials/invites.
- **AT-150 open, not yet sparred**: invite flow for *additional* org admins within an existing org (beyond the first, bootstrapped one); exact request/response shape for the org-slug-vs-no-slug login variants (frontend form design).
- **AT-151**: Super Admin dashboard UI, org deletion semantics.
- **AT-152**: demo-org template/auto-delete mechanics.
