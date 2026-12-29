# Demo Org (AT-152)

Design for AT-152, building on AT-149 (per-org schema isolation) and AT-151 (Super Admin org lifecycle, APScheduler infrastructure). Agreed during sparring on 2026-07-25/26.

## 0. What this is

A "try it now" flow on the login screen: a visitor clicks a button, gets logged straight into a pre-seeded sample organization with no credentials, registration, or Super Admin action required. At most one demo org exists at any time (a singleton); it auto-expires 1 hour after creation (AT-169; originally 24 hours); a Super Admin can manually delete it early or disable the whole feature.

## 1. Access mechanism: a dedicated "start demo" endpoint, not a login variant

A new, unauthenticated `POST /api/demo/start` route:

1. Checks the feature toggle (§5) — if disabled, returns a clear error (`demo.feature_disabled`), no org lookup happens at all.
2. Looks for an existing active demo org: `Organization.query.filter_by(is_demo=True, deleted_at=None).first()`.
   - **Found:** reuse it — every visitor during its lifetime shares the *same* org and its *same* live data. This is the necessary consequence of "at most one demo org at a time," not an accident: the demo is a shared sandbox, not a personal one. The frontend must communicate this (§6).
   - **Not found:** create one (§2), seed it (§4), and proceed.
3. Fetches that org's single seeded admin `User` row directly (no username/password check — the click *is* the authentication) and calls the existing `AuthService.generate_tokens(user)` on it, returning the same `{access_token, refresh_token, user}` shape a real login would.

The frontend adds a "Demo ausprobieren" button next to the login form. On click it calls this endpoint and logs in with the returned tokens exactly like a normal login response — no new auth flow on the frontend, just a different way of obtaining tokens.

## 2. Singleton constraint: `Organization.is_demo` + a partial unique index

`Organization` gains `is_demo: bool` (default `False`). A **partial unique index** enforces the singleton at the database level, not just in application logic:

```sql
CREATE UNIQUE INDEX ix_one_active_demo_org ON organizations (is_demo) WHERE is_demo = true AND deleted_at IS NULL;
```

Two concurrent `POST /api/demo/start` requests that both see "no demo exists" and both attempt to create one: the loser's `INSERT` raises a uniqueness violation, which the service catches and retries as a **fetch** of the (now-existing) demo org instead of surfacing an error to that visitor — the race resolves into "both visitors get the same demo," never a crash or a duplicate.

Because the index is scoped to `deleted_at IS NULL`, a **manually soft-deleted** demo org (§3) doesn't block a new one from being created — the slot frees up the moment a Super Admin deletes it, same as the natural-expiry path.

## 3. Two independent deletion paths — do not conflate them

- **Manual, by a Super Admin:** reuses AT-151's *existing* generic soft-delete/restore UI and endpoints unchanged. The demo org appears in the same org list as every other org (with a "Demo" badge, §7) with the same Delete/Restore actions. Soft-deleting it starts the same 30-day retention window as any other org, handled by the same existing `run_hard_delete_expired_organizations` job. No new code path for this — it's the existing AT-151 lifecycle, applied to an org that happens to have `is_demo=True`.
- **Automatic, on 1h expiry (AT-169; originally 24h):** a separate APScheduler job (mirroring `org_retention.py`'s registration pattern exactly, polling every 5 minutes) that finds `Organization.query.filter_by(is_demo=True, deleted_at=None).filter(Organization.created_at < now() - 1h)` and **hard-deletes it directly** — no soft-delete stage. Decided explicitly during sparring: unlike a real org, there is nothing in a demo org worth a 30-day review/restore window (its data is disposable sample data), and skipping the soft-delete stage means the singleton slot frees up immediately rather than sitting inert for up to 30 days. This job only ever touches orgs that haven't already been manually soft-deleted (`deleted_at IS NULL`) — the two paths never race against each other, because a soft-deleted demo org is invisible to this query.

## 4. Template data: adapt `scripts/seed.py`, don't reuse it as-is

`scripts/seed.py`'s `seed_donators`/`seed_items`/`seed_blocks`/`seed_customers`/`seed_winning_numbers` functions are already parameterized (they take data/objects, not a global org) and can be called directly against the demo org's own schema once its `g.org_session`/engine context is active. `seed_admin()` and `clear_database()` are **not** reused: the demo org's schema is created empty via the normal `OrganizationService.create_organization` provisioning path (with a fixed internal admin username/password that is never exposed to any visitor — nobody logs in with it, `/api/demo/start` fetches the `User` row and mints tokens directly), and there is no existing data to clear in a schema that was just created.

Extract the five reusable `seed_*` functions out of the CLI-coupled `seed.py` into a plain, importable module (e.g. `app/features/membership/organization/domain/demo_seed_data.py`) so both the `flask seed` dev command and the demo-org creation path call the same underlying seed content — one source of truth for "what sample data looks like," not two copies that drift.

## 5. Feature toggle: a new `AppSetting` model, enforced server-side

No feature-flag/setting mechanism exists anywhere in this codebase today — this introduces the first one. A small `AppSetting` key/value model (single table, `key: str` primary key, `value: str`/`bool`), living in the shared schema (a platform-level concern, not per-org). One row: `demo_feature_enabled` (default `True`).

**Enforced at the application layer, in the `/api/demo/start` route itself** — checked first, before any org lookup/creation — not just hidden in the frontend. A disabled feature must reject the request server-side (`error_code: demo.feature_disabled`) regardless of what the frontend does or doesn't render; this matches the codebase's existing defense-in-depth convention (org isolation, DSGVO role restrictions) rather than trusting a client-side toggle. Managed via a new Super-Admin-only `PUT /api/admin/settings/demo-feature` route and a `Switch` in the Super Admin org list's header (next to "Neuer Organisation").

### 5a. PWA start value for new demo orgs (AT-233)

A newly created demo org gets `pwa_enabled` from the `AppSetting` row `demo_org_pwa_default_enabled` (default `True`, i.e. the previous hardcoded behavior), read in `DemoOrgService` at creation time. Managed via the Super-Admin-only `GET`/`PUT /api/admin/settings/demo-org-pwa-default` (`{"enabled": bool}`, error code `demo_org_pwa_default.enabled_field_invalid`) and a `Switch` in the platform settings bar. Only demo orgs created afterwards are affected; an existing demo org keeps its current `pwa_enabled`. Normal organizations are unaffected (they always start with `pwa_enabled = false`).

## 6. Concurrent visitors: one shared live sandbox, communicated explicitly

Per §1/§2, every visitor during a demo org's lifetime interacts with the *same* org and can see/modify the *same* data another visitor created. This is the direct, intended consequence of the singleton constraint, not an oversight. The frontend must say so plainly (a small banner/notice in the demo shell: "this is a shared demo — other visitors may be using it right now and changes are visible to everyone"), and should show a live countdown to expiry (computed client-side from `created_at + 1h` (AT-169; originally 24h), no push mechanism needed — a static computation re-rendered on an interval is sufficient) so visitors understand why their data might vanish.

## 7. Super Admin dashboard: minimal changes

The demo org shows up in the existing org list (AT-151) like any other org — no new screen. Add:

- A "Demo" `Tag` badge on the row where `is_demo === true`.
- The `demo_feature_enabled` toggle `Switch` in the list's header, wired to the new settings endpoint (§5).

No new create-org flow for the demo — it is only ever created by an anonymous visitor hitting `/api/demo/start`, never by a Super Admin through the existing create-organization modal.

## 8. Rate limiting

`POST /api/demo/start` is the first unauthenticated, state-changing, publicly reachable endpoint in this codebase (no rate-limiting library exists anywhere today). Decided during sparring: add `Flask-Limiter`, scoped narrowly to this one route (e.g. a modest per-IP limit — exact numbers are an implementation detail, not a product decision) — this is new infrastructure for this story specifically, not a general-purpose limiter rolled out elsewhere.

## Out of scope (deferred)

- **[AT-153]**: real email delivery — irrelevant here, the demo org never sends anything to a real address.
- General-purpose rate limiting beyond the one new endpoint this story introduces.
- Any notion of a demo org "belonging" to a specific visitor/session — it is a single shared sandbox, not a per-visitor sandbox, by design (§6).

## 9. Security hardening (AT-152 follow-up)

Found in a security review of the test deployment. The points below replace the earlier design wherever they conflict.

- **Off by default.** `POST /api/demo/start` needs the deployment flag `DEMO_ENABLED=true` (env, default `false`) and the `demo_feature_enabled` AppSetting. `GET /api/demo/status` applies the same rule (`app/features/membership/organization/domain/demo_feature.py`).
- **Visitor role, not admin.** The demo user has role `demo` (`DEMO_ROLE`). `admin_required` and the admin bypass in `feature_permission_required` do not match it. Legacy demo orgs (pre-hardening `admin` row) are demoted by the data migration `c8e2a4f6d913`, independent of `DEMO_ENABLED`, and their tokens are revoked by bumping `token_version`. The principal lookup (`app/core/shared/utils/principal_lookup.py`) also refuses any non-`demo` user of a demo org on every request.
- **Action allowlist, deny by default.** Demo principals may call only the `(method, route)` pairs in `app/core/shared/utils/demo_access.py`. Every other request gets 403 `demo.action_not_allowed`. Exports, file downloads, logo upload, donor import, user and org administration, platform, audit and refresh are not allowed.
- **Demo calendar clock.** `GET`/`PUT /api/admin/customer-portal/calendar-clock` is the only `/api/admin` route on the allowlist. Only the demo visitor can use it, for reading and for setting: the principal lookup refuses every other user of a demo org (see *Visitor role* above), an admin of a regular organization gets 403 `calendar.demo_only`, and every other caller gets 403 `auth.admin_required`. `PUT` accepts a December date of the server's current year (UTC) or an explicit `null`, which resets the clock; anything else, including a missing `simulated_date`, gets 400 `calendar.invalid_simulated_date` and leaves the stored date unchanged. The frontend shows the "Demo-Uhr" tab to demo visitors (`App/Frontend/src/App/utils/tabItems.tsx`). The clock is shared like all other demo data (§6): a date set by one visitor applies to everyone.
- **Short sessions.** The access token lasts `DEMO_ACCESS_TOKEN_MINUTES` (default 15), capped at the demo org's remaining lifetime. No refresh token or cookie is issued.
- **Client IP.** `X-Forwarded-For` is honoured only from peers listed in `TRUSTED_PROXIES` (`app/core/shared/utils/trusted_proxy.py`). One source per environment:
  - **Production (Caddy):** `docker-compose.prod.yml` sets `TRUSTED_PROXIES=172.31.250.0/28`, the private `edge` network that only Caddy (fixed `172.31.250.10`) and the backend join. Caddy's `/api` upstream is the edge-only alias `advent-backend-edge`, so the backend always sees Caddy's edge address. `deploy.yml` refuses a `TRUSTED_PROXIES` variable for production. `App/scripts/check_prod_compose.sh` checks this topology statically.
  - **Test (Nginx Proxy Manager):** the GitHub variable `TRUSTED_PROXIES` of the `test` environment, written to `Backend/.env` only when set. It must be set: the test container runs in production mode, and since #1013 (F-10) a production backend without `TRUSTED_PROXIES` refuses to start instead of falling back to a one-hop `ProxyFix`. `deploy.yml` stops a test deploy early when the variable is missing. An explicitly empty value trusts nobody and logs `config.trusted_proxies_unset`, but only when the container environment is set directly: an empty GitHub variable is not written to `Backend/.env` and therefore counts as unset. Prefix-length-0 networks (`0.0.0.0/0`, `::/0`) are rejected at startup.
  - **Production mode with an explicitly empty value:** nobody is trusted, with the same startup warning. **Development and tests:** unset means nobody is trusted. Rate limits: see the next point.
- **Rate limits.** `DEMO_START_RATE_PER_IP` (default `10 per minute;30 per hour`) applies per client: one IPv4 address or one IPv6 /64 network. `DEMO_START_RATE_GLOBAL` (default `600 per hour`) is a shared upper bound for all clients and counts successful starts only. If you override them, keep the global limit at least ten times the hourly limit per client. Limiter storage is in memory, so both limits apply per gunicorn worker. The default values are a proposal, to be confirmed by the maintainer.
- **No outbound side effects.** Web-push (`notification_trigger_service`) is skipped for demo orgs. Exports, uploads and imports are not on the allowlist.
- **Logs.** `demo.start`, `demo.start_rejected`, `demo.action_denied`, `demo.rate_limited` and `auth.login_failed` carry `client_ip` and the outcome. Tokens and usernames are never logged.

Open decisions (not implemented): CAPTCHA on start; a separate demo host with its own database; which actions visitors may take (current allowlist: items, donors, customers, blocks, winning numbers, draw, year metadata, delivery methods, demo calendar clock); whether the dashboard should be visible to visitors (it is `admin_required` today, so it is hidden).
