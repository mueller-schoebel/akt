# Super Admin Dashboard (AT-151)

Design for AT-151, building on the fully-complete AT-149 (per-org schema isolation) and AT-150 (login, JWT, business-endpoint org scoping). Agreed during sparring on 2026-07-25.

## 1. Aggregate statistics: live-computed via the privileged connection, not `super_admin_app`

The `super_admin_app` Postgres role (AT-149 Plan B) has zero grants on any `org_<uuid>` schema — by design, verified by a real `InsufficientPrivilege` test. The dashboard's aggregate stats (item count, donor count, customer count, total item value, years) genuinely require reading org-schema data, which that role cannot do at all, not even for `COUNT(*)`.

**Decision:** the dashboard endpoint computes stats live, per request, using the app's normal privileged per-org connection (`get_org_engine`/`get_org_session` — the same factory every business service already uses), **not** `super_admin_app`. The DSGVO boundary is enforced at the **application** layer for this specific code path: the endpoint is only ever allowed to issue `COUNT`/`SUM` queries and must never construct or return a row-level `SELECT *`/model-instance response. `super_admin_app` remains in place as defense-in-depth for every other Super-Admin-authenticated DB access (a real safeguard against some *other*, future code path accidentally leaking rows) — it is simply not the mechanism for *this* feature. No materialization job, no scheduled pre-computation; stats are always current.

`User` count is the one exception that doesn't need `get_org_engine` at all — `User.organization_id` lives in the shared schema, so it's a plain `COUNT(*) FROM user WHERE organization_id = :org_id` against the default session.

## 2. `super_admin_required` decorator

Mirrors `admin_required` (AT-150), but checks the *absence* of the `organization_id` JWT claim rather than a role:

```python
def super_admin_required(fn):
    """Require the current principal to be a SuperAdmin (no organization_id claim)."""
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        claims = get_jwt()
        if "organization_id" in claims:
            raise PermissionError("Super admin access required", error_code="auth.super_admin_required")
        return fn(*args, **kwargs)
    return wrapper
```

Lives alongside `admin_required`/`get_current_principal` in `app/core/shared/utils/auth.py`.

## 3. Org lifecycle: create, soft-delete (30 days), restore, hard-delete

- **Create**: wraps the already-built `OrganizationService.create_organization(...)` (AT-149 Plan B) — no new backend logic needed for provisioning itself, just a Super-Admin-only route. Returns the created org **and** the generated temp password for the first Org Admin, shown to the Super Admin exactly once (frontend must not re-fetch/re-display it later — it's never stored in retrievable form beyond this one response).
- **Soft-delete**: `Organization` gains a `deleted_at: datetime | None` column (migration). Deleting an org sets `deleted_at = now()` — the Postgres schema is left untouched. The org's users can no longer log in (login lookup must exclude soft-deleted orgs — a `WHERE organization.deleted_at IS NULL` condition alongside the existing slug lookup).
- **Restore**: clears `deleted_at`. Only possible before the 30-day window elapses (checked at restore time, not just relied on via scheduler timing).
- **Hard-delete**: a scheduled job (APScheduler, in-process — the mechanism AT-152's demo-org expiry also uses) periodically finds `Organization` rows where `deleted_at < now() - 30 days` and does `DROP SCHEMA org_<uuid> CASCADE` + deletes the `Organization` row (which cascades to its `User` rows).
- **Org list UI**: soft-deleted orgs show inline as "deleted, expires <date>" with a Restore button, per the explicit design decision that Undo is the whole point of choosing soft- over hard-delete.

## 4. Frontend: separate Super Admin shell

A SuperAdmin's login response has a different shape than a regular `User`'s (`SuperAdmin.to_dict()`: `id, username, email, created_at` — no `role`, no `organization_id`, no `is_active`). `AuthContext` discriminates on this shape (presence/absence of `organization_id`/`role` in the login response) and renders an entirely separate route tree/shell for Super Admin sessions — not a variant of the existing org-scoped app (which is built around `EntityList`s of Items/Customers/Donators that have no meaning for a Super Admin). The Super Admin shell is a new, small, dedicated screen: org list (`EntityList`, per this repo's UI convention) with the aggregate columns, a "Create Organization" modal, and per-row Delete/Restore actions.

## Out of scope (deferred)

- **[AT-153]**: real email delivery — the temp-password display here is unaffected either way, that story only affects *future* invite flows.
- **AT-152**: the demo-org feature is being redesigned (see its own Jira ticket, updated 2026-07-25) into a login-screen "try it now" flow with a 24h lifetime and a global enable/disable switch controlled by the Super Admin — this shares the org lifecycle/scheduler infrastructure this story builds, but its own sparring happens when that story starts.
- Exact retention-window edge cases (timezone handling, whether "30 days" is calendar days or a fixed duration) — implementation detail for the plan, not a product decision needing more sparring.
