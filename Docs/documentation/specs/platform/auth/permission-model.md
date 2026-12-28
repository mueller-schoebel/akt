# Permission Model Spec (AT-137)

This document describes the granular, feature-based per-user permission system layered on top of the existing coarse `User.role` (`user`/`admin`).

**Why "layered" and not a full replacement**: the admin bypass stays a hardcoded `role == "admin"` check rather than being modeled as "an admin is a user with every permission row granted." Materializing it as data would require backfilling every admin's grants each time `PERMISSION_FEATURES` gains a new entry — miss that step once and an admin silently loses access to the new feature. A hardcoded bypass makes "admin sees everything" true by construction, matching how Unix root, Django's `is_superuser`, and AWS's `AdministratorAccess` all keep the superuser bypass conceptually separate from the ACL it overrides.

Named role bundles ("Price Manager," "Draw Manager") are still not built. AT-353 part 2 plans them as a UI template that sets individual grants, with no new table; that is a separate PR.

## Goals

- Let an org-admin grant individual org users access to specific features (items, customers, donors, draws, reports, analytics) instead of all-or-nothing. User management is not one of them: it stays admin-only (see AT-353 below).
- Grants are combinable — a user can hold several feature grants at once.
- Expandable — adding a new feature must not require a schema migration.
- Admins keep full, unrestricted access regardless of grants (unchanged from today).
- Non-security-sensitive UI degrades gracefully (hidden, not error-flashing) when a user lacks a feature — this is AT-166/AT-167, not this ticket.

## Split into sub-tickets

| Ticket | Scope |
|---|---|
| AT-164 (Model) | `UserPermission` table + migration — **done** |
| AT-165 (Backend) | API permission checks + middleware, **plus removing the dead `organizer` role** — this document's "Backend enforcement" and "Role cleanup" sections |
| AT-166 (Frontend) | Permission guards + UI (hide, don't error) |
| AT-167 (Admin) | Org-admin screen to manage per-user grants |
| AT-353 (part 1) | Read/write level per feature; user management stays admin-only (part 3 dropped, owner decision 2026-10-29) — see [Read/write levels and user management](#readwrite-levels-and-user-management-at-353) |

## Data model (AT-164, done)

`UserPermission` (`app/features/membership/auth/domain/user_permission_model.py`), shared/default DB bind (same bind as `User`):

- `id`, `user_id` (FK → `user.id`, `ondelete=CASCADE`), `feature` (free-text `String(50)`), `created_at`. Since AT-353 `feature` holds a grant key `<feature>:<level>`, e.g. `donors:read`.
- Unique constraint on `(user_id, feature)`.
- A row's presence is the grant — no boolean toggle column.
- `feature` is validated against `PERMISSION_FEATURES` (`app/core/config/constants.py`) at the service/decorator layer, not by a DB enum — new features are added by extending that Python list, no migration needed.
- `User.permissions` relationship, cascade-deleted with the user.

Admins are not represented in this table at all — `User.role == "admin"` is checked separately and always wins.

## Backend enforcement (AT-165)

### Decorator

`feature_permission_required(feature, level=None)` in `app/core/shared/utils/feature_permission.py` (re-exported from `auth.py`). It is a decorator factory: an unknown feature or level raises `ValueError` at import time, not at request time. Per request it:

1. rejects every principal that is not an org `User` (SuperAdmins have no org), error `auth.feature_permission_required`;
2. lets `role == "admin"` (read from the DB row, AT-348) through unconditionally;
3. derives the needed level from the HTTP method — `GET`/`HEAD`/`OPTIONS` need `read`, everything else needs `write` (AT-353); `level=` overrides this for the rare route whose method does not match its effect (e.g. the admin ticket list, ticket QR codes and print-shop exports: GETs that hand out claim secrets and therefore need `customers:write`);
4. accepts `<feature>:write` for any level and `<feature>:read` only for read. A user holding only read gets `auth.write_permission_required` on a write; a user holding nothing gets `auth.feature_permission_required`.

Enforcement is a plain DB query per request (not a JWT claim) — permission changes take effect immediately on the next request, no token refresh/invalidation dance needed. Acceptable overhead at this project's scale (single lightweight `SELECT ... LIMIT 1`).

Rejects `SuperAdmin` principals (no `organization_id` claim) the same way `admin_required` does — this is strictly an org-scoped check.

A route that needs two features stacks two decorators; each check runs in order (outermost first) and the first failing one decides the `error_code`.

### Route wiring

Replaces the bare `@jwt_required()` each of these currently has on every endpoint:

| Route file | Feature |
|---|---|
| `item/api/item_routes.py` | `items` |
| `item/api/block_routes.py` | `items` (blocks are pure item-organization, no separate feature) |
| `membership/customer/api/routes.py` | `customers` |
| `membership/donator/api/routes.py` | `donors` |
| `tombola/draw/api/draw_routes.py` | `draws` |
| `tombola/draw/api/draw_assignment_routes.py` | `draws` |
| `tombola/year/api/delivery_method_routes.py` | `draws` (delivery/distribution status is part of draw-assignment handling) |
| `tombola/year/api/year_metadata_routes.py` | `draws` (per-year draw configuration) |
| `tombola/export/api/routes.py` | `reports` — **also closes a pre-existing gap**: these endpoints currently have no auth requirement at all |
| `tombola/export/api/routes.py` — `print-shop/<year>` and `print-shop/<year>/qr-zip` | `reports` **and** `customers:write` (two stacked decorators): both deliver every ticket's claim secret, which lets its holder claim a blank ticket |

Untouched:

- `membership/auth/api/user_routes.py` (`/auth/users/*`) and `user_permission_routes.py` stay on `@admin_required`. User management is admin-only by decision, not a grantable feature — see [Read/write levels and user management](#readwrite-levels-and-user-management-at-353).
- `analytics` has no routes yet (AT-154 not implemented) — stays an unused feature constant for now.
- `customer_portal` routes (the public-facing PWA API, distinct from the org-internal `membership/customer` CRUD) are untouched — different auth model entirely.
- `organization`/`demo` routes stay on `super_admin_required` — platform-level, not org-feature-scoped.

### Errors

`error_code`s: `auth.feature_permission_required` (no grant) and, since AT-353, `auth.write_permission_required` (read grant only). Translated in both `shared.de.json` and `shared.en.json` per the project's error-handling convention (`.agents/AGENTS.md` §5), even though no frontend catch block consumes it yet (AT-166).

## Role cleanup

`organizer` is a third value `User.role` has always accepted, but no route or check anywhere ever branches on it — confirmed by grepping every `.role` read/write/compare site. It's selectable in the frontend's user-management UI (its own `Select.Option`, its own badge color) and stored if chosen, but selecting it has zero behavioral effect: an `organizer` user is functionally identical to `user`. Now that the permission system is the actual mechanism for "more than a plain user, less than an admin," `organizer` is redundant with what it was presumably meant to become, and gets removed rather than carried forward as unexplained cruft:

**Backend**: `USER_ROLES` (`app/core/config/constants.py`) drops to `["user", "admin"]`; the inline comment on `User.role` (`user_model.py`) and the Swagger description in `user_api_models.py` updated to match; `test_routes.py`'s three `organizer`-role assertions rewritten against a role that still means something (`user`).

**Frontend**: the `'organizer'` arm removed from every `role` union type (`shared/types/auth.ts`, `UserManagementScreen.tsx`, `EditUserModal.tsx`), its `<Select.Option>` removed from `CreateUserModal.tsx`/`EditUserModal.tsx`, its badge-color branch removed from `useUserTableColumns.tsx` and `MainContent.tsx` (including the now-dead `organizerBadge` style in `App.styles.ts`), its locale keys (`users.roles.organizer`) removed from both `shared.de.json`/`shared.en.json` (verified via `localeParity.test.ts`), and the `userService.test.ts` case using `role: 'organizer'` updated to a real role.

**Docs**: `Docs/documentation/specs/platform/auth/user-management.md` and `Docs/documentation/ops/configuration/constants-reference.md` updated to drop the `organizer` mentions.

Not touched: any *existing* production data with `role = "organizer"` already stored — out of scope for this side project (no production users exist yet outside the admin/demo seed data, confirmed no migration needed).

## Testing

- Decorator unit tests: admin bypass, SuperAdmin rejection, missing grant → 403, present grant → allowed.
- Each touched route file gets a "non-admin without grant → 403" and "non-admin with grant → 200" case added to its existing test suite.
- Real Postgres, no mocks — matches the rest of this backend's test suite.

## Out of scope for AT-165

- Frontend guards / hiding UI (AT-166).
- Admin-facing permission management screen (AT-167).
- Read/write granularity — done later in AT-353. A grantable `users` feature was planned there too and deliberately dropped (admin-only user management).

## Frontend guards (AT-166)

The frontend has no router (`App/Frontend/src/App/utils/tabItems.tsx` builds a plain `TabsProps['items']` array from local `useState`) and no existing guard infrastructure, so this is greenfield UI work on top of the AT-165 backend, not a restructuring of it. Scope is strictly "hide UI the user can't use" — the backend decorator (`feature_permission_required`) is the actual enforcement; a guard that fails open would only ever produce a confusing 403 toast, never a security gap.

### Data source

No endpoint currently returns the logged-in user's grants: JWT claims carry only `username`, `role`, `organization_id`, `is_demo_org`, and `/api/auth/profile` returns `User.to_dict()`, which has no permissions key. Three options were considered — a dedicated `/api/auth/permissions` endpoint, a JWT claim, or a purely reactive "catch the 403" approach. The last was rejected outright: it can only run *after* a user has already clicked into a feature they don't have, which is exactly the error-flashing the ticket's "hide, don't error" goal rules out. Between the other two, **`User.to_dict()` gets a `permissions` field**, surfaced through the existing `/api/auth/profile` and login response (both already serialize the full user via `to_dict()`, so no new route). A JWT claim was rejected because grants can change between token refreshes and a claim would go stale until the next login — a query-backed `to_dict()` field is always current, matching AT-165's own reasoning for checking the DB per-request rather than trusting a claim (see "Backend enforcement" above).

### Backend change

`User.to_dict()` (`app/features/membership/auth/domain/user_model.py`) adds:

```python
"permissions": [p.feature for p in self.permissions],
```

This is the raw grant list only — it does **not** get "all features" injected for admins. That mirrors the deliberate choice in this document's intro (§ "Why 'layered' and not a full replacement"): admin bypass stays a separate, hardcoded check, never materialized as data. The frontend hook re-implements the same two-step check the backend decorator does (admin bypass first, grant lookup second) instead of trusting a synthesized permissions list — one bypass rule to keep in sync, not two representations of it.

### Frontend types

`shared/types/auth.ts`: `User` gains `permissions: string[]`. `PermissionFeature` is not re-declared on the frontend as a mirrored union — the guard hook takes a plain `string` and treats "not in the list" as "hidden," so a frontend/backend feature-name drift degrades to "feature stays hidden" rather than a type error blocking an unrelated build.

### Hook + component (approach C)

A `usePermission(feature: string): boolean` hook is the core primitive; `<PermissionGuard feature="...">` is a thin wrapper around it for JSX call sites:

```typescript
// hooks/usePermission/usePermission.ts
export function usePermission(feature: string): boolean {
  const { user } = useAuth()
  if (!user) return false
  if (user.role === 'admin') return true
  return user.permissions.includes(feature)
}

// components/PermissionGuard/PermissionGuard.tsx
export function PermissionGuard({ feature, children }: PermissionGuardProps) {
  return usePermission(feature) ? <>{children}</> : null
}
```

The hook alone is enough for non-JSX call sites (filtering an array of tab definitions); the component exists only so screen code doesn't have to write `{usePermission('items') && <Foo />}` inline everywhere. Both live under their own folders with a barrel per AGENTS.md §6 ([[feedback_component_folder_convention]]).

### Applying to `tabItems.tsx`

`getTabItems(t, userRole?, isDemoOrg?)` gains a `permissions: string[]` parameter and filters the returned array by `usePermission`-equivalent logic (a plain function, not the hook itself, since `tabItems.tsx` isn't a component) before returning — the same admin-bypass-then-grant-check order as the hook, kept in one small shared predicate so the two don't drift. Each tab that maps to a gated feature (items, customers/donors, draws, reports) is annotated with its `feature` key; tabs with no feature mapping (e.g. a future dashboard) always render. `analytics` stays declared in `PERMISSION_FEATURES` but is not wired to any tab, matching AT-165 leaving it unenforced on routes — nothing to guard yet. (`users` was declared the same way until AT-353 removed it; the Users tab stays admin-only.)

### Tests & scope boundary

- `usePermission` unit tests: no user → false, admin → true regardless of grants, non-admin with/without the grant, read vs write level.
- `PermissionGuard` renders children vs. `null` accordingly.
- `getTabItems` filtering tests: gated tab present only when the feature is granted or the user is admin; ungated tabs always present.
- Explicitly not tested here (already covered by AT-165): actual API enforcement. A user could still reach a hidden feature by a crafted request — the guard is UX only, the backend decorator is the real boundary. That's stated once, in this section, rather than repeated at every call site.

## Read/write levels and user management (AT-353)

**Levels.** Each feature has `read` and `write` (`PERMISSION_LEVELS`). Grants are stored as `<feature>:<level>` in the unchanged `user_permissions` table, so no schema change is needed. `write` implies `read`: `UserPermissionService.set_user_permissions` adds the read row when write is granted, and the decorator accepts write for reads. Bare keys like `items` are rejected by the service and grant nothing at runtime.

**Migration.** `b5d2f8a1c364` (default bind only; `user_permissions` is in the shared schema, so `migrate-org-schemas` is untouched) turns every legacy row `<feature>` into `<feature>:read` + `<feature>:write`, so nobody loses access. Legacy `users` rows are dropped instead: they never granted anything, and `users` is no longer a feature (see below), so converting them would only leave orphan rows. Downgrade maps `:write` back to the bare grant and drops read-only rows rather than widening them. Covered by `app/core/shared/db/user_permissions_read_write_migration_test.py`.

**User management is admin-only (decision 2026-10-29, owner).** AT-353 part 3 planned a `users:read`/`users:write` grant so that non-admins could manage the users of their organization. A first implementation existed in PR #800, with an escalation guard for non-admin managers. Review kept finding new escalation paths in it: two peers with equal grants could take each other over (password reset, e-mail, deactivation, stripped grants); a manager could create a clone account, make it a manager and let it edit the original, sidestepping the self-edit ban; and a grant revoked by an admin could race a check that had already passed, which needed row locks to close. Each fix made the guard bigger without proving it complete. The owner therefore dropped the delegable right: "Nutzerverwaltung nur von Admins."

As a result:

- there is no `users` entry in `PERMISSION_FEATURES` (backend and frontend). The never-wired legacy `users` feature from AT-137 is gone with it, and migration `b5d2f8a1c364` deletes any legacy `users` rows, so no orphan grants remain;
- every `/auth/users/*` route, including `PUT /auth/users/<id>/permissions`, uses `@admin_required`. A non-admin gets `403 auth.admin_required`, whatever feature grants they hold. `user_management_admin_only_test.py` checks this for a user holding read and write on every feature;
- `UserPermissionService.set_user_permissions` takes `actor` as a required keyword argument and rejects a non-admin actor with `auth.admin_required`. This repeats the route check as defense in depth, and leaving `actor` out is a `TypeError`, not a silent bypass. No system path sets grants without an actor today; if one is ever needed, it gets an explicit flag rather than an optional `actor`;
- admins are held to a role allow-list (`user_role_guard.validate_role`): create and update strip the requested role and accept only values from `USER_ROLES`. Anything else is `400 user.invalid_role` and nothing is stored.

If delegated user management comes back, it needs its own design that covers the attacks above before any code is written.

**Frontend.** `hasFeaturePermission(feature, role, permissions, level = 'read')`, `usePermission(feature, level)` and `<PermissionGuard level>` mirror the decorator. Tabs need `read`; screens hide create/edit/delete, imports, inline edits and draw execution unless `write` holds. The Users tab is shown to admins only, as before AT-353. `PermissionsModal` offers read and write per feature and ticks read whenever write is ticked.
