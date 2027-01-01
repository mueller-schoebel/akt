# Authentication Spec

This document describes the authentication and authorization design for AdventskalenderTombola.

## Goals

- Provide secure login, registration, and session management.
- Support role-based access control for API endpoints.
- Support token lifecycle (access + refresh) and token revocation.

## Core behaviors

1. JWT-based auth (hardened in AT-285)
   - Access token: 15 minutes. Returned in the JSON body; the SPA keeps it **in memory only**
     (never `localStorage`/`sessionStorage`) and sends it as `Authorization: Bearer`.
   - Refresh token: 7 days. Delivered **only** as an `HttpOnly` cookie
     (`refresh_token_cookie`, `Path=/api/auth`, `SameSite=Strict`, `Secure` in production);
     it never appears in a response body and JavaScript cannot read it.
   - Applies to login, register, demo start (`/api/demo/start`) and refresh, for org users and super admins alike.
   - The customer portal (`CustomerAccount`) has its own cookie session (#996,
     [`customer-session.md`](../../customer/customer-session.md)): access token 1 h in the body, refresh token 30 d only as the HttpOnly cookie
     `customer_refresh_token`, rotated via `POST /api/public/customer-portal/account/session/refresh`.

2. Roles
   - `user` vs `admin` role semantics.
   - `admin` only on admin endpoints (user management, prize management).

3. Login/Registration
   - Register: unique email + password policy + bcrypt hashing.
   - Login: verify credentials, issue tokens.

4. Token operations
   - `POST /api/auth/refresh`: authenticated by the refresh cookie **plus** the CSRF header (below).
     Returns a new access token and **rotates** the refresh cookie; the presented token is revoked in the DB blacklist.
     Limit: 60/min per client (IPv4 or IPv6 /64) and worker process (the counters are in memory), then 429 `auth.rate_limited`
     before the refresh token is checked, cookies untouched. Known limit: requests without a refresh cookie count against the
     same budget, so everyone behind one address shares it. Presenting an already-rotated token fails with `auth.token_revoked`
     (401). Parallel refreshes with one token: exactly one wins. The new pair is minted before the old token is revoked, so a
     failure while minting never loses the session. Dead cookies (revoked token, deactivated user, unknown principal) are
     deleted in the 401 response so the SPA stops retrying. Within one tab's lifetime the SPA never re-presents a cookie the
     server rejected: that replay could land after the grace window (below) and revoke the whole session family (#862). After a
     failed refresh it decides (`tokenRefresh.ts`):
     - 401 `auth.token_revoked` or `auth.csrf_invalid` and the CSRF cookie now **differs** from the one sent
       (another tab rotated the cookies): retry once with the new cookie.
     - 401 `auth.token_revoked` and the CSRF cookie is **kept and unchanged** (grace-window race whose winner
       cookie has not reached this tab yet, e.g. without Web Locks): poll the cookie for up to 1 s (one hard
       timer, so a throttled background tab cannot hold the cross-tab lock longer).
       If it changes, retry with it. If it stays the same, the failure is transient: the session is **not**
       ended (no client logout, no `POST /logout`) and the triggering request fails with its 401. The SPA remembers that cookie
       as rejected (with a timestamp): later refreshes with the same cookie fail at once **without a request** until the cookie
       changes (another tab's rotation, a new login). If it is still unchanged more than 15 s after the rejection (default grace
       window 10 s + 5 s buffer), the rotation never reached this browser and the session is lost here: the SPA ends it
       **locally**. It deletes the JS-readable CSRF cookie and the in-memory access token, so no `POST /logout` is sent and a
       reload does not restore (and re-send) it. If the cookie is deleted while the SPA waits, the session is dead.
     - Hard limit: one retry per refresh. A failed retry goes through the same rules, without another
       request (cookie kept: transient; cookie deleted or other codes: dead).
     - Session restore after a reload that ends transient (also a 429): the SPA starts logged out locally (login screen),
       without `POST /logout`. The next reload or login starts over. A user-triggered refresh (after a password change) ends the
       session only if it is dead, and then locally (see below).
     - Anything else ends the session at once: a deleted cookie, other 401 codes (including
       `auth.session_expired`), or `auth.csrf_invalid` with an unchanged cookie (the server never clears
       cookies on it, so waiting could loop forever). Network errors, 429 and 5xx are not retried and keep the session.
     - A refresh that proves the session dead ends it **locally only**, never with `POST /logout` (#1039). Either the server
       ended the family and deleted the cookies (`auth.session_expired`, a revoked family, an inactive/unknown principal), so
       there is nothing left to revoke; or it kept the cookies (`auth.csrf_invalid`, an expired/invalid/missing refresh token),
       and then the family may still be alive in other tabs (logout runs outside the cross-tab lock, so another tab's rotation
       can make its CSRF header valid) and a logout request would revoke it for all of them. Trade-off: kept cookies are not
       deleted by a logout response; the next reload's restore fails the same way and starts logged out (a
       `jwt.csrf_invalid`/`jwt.token_*` log line; no reuse alarm, because these checks fail before the blocklist check).
       The rejected-cookie state (module state in `refreshRace.ts`) does not survive a reload either, so a reload
       with a kept cookie tries the refresh once more (the known per-tab-lifetime limit below, not a new regression).
   - Session family and reuse detection (AT-326): every login/register/demo start mints a family id
     (`fid` claim, UUID) and an `auth_time` claim (login time, epoch seconds) in the access **and** refresh
     token of org users, super admins and (since #996) customer-portal accounts; rotation carries both forward
     unchanged. Admin tokens issued before AT-326 have no `fid`; their first rotation starts a family
     (`auth_time` falls back to `iat`). Customer refresh tokens without `fid` are rejected (see below).
     - Re-presenting a rotated-out (revoked) refresh token **after the grace window** revokes the whole
       family: one marker row in `token_blacklist` (`token_type='family'`, `jti` = family id, TTL = refresh
       lifetime). The blocklist callback runs one indexed query on `jti IN (token jti, fid)`, so every
       refresh and access token of that session is rejected at once, the newest successor included.
       Other sessions of the same user are untouched. Response: 401 `auth.token_revoked` and dead cookies deleted.
     - **Grace window** (`AUTH_REFRESH_REUSE_GRACE`, env in seconds, default 10): a rotated token re-presented
       within this window after its rotation is treated as a multi-tab race. It gets 401 `auth.token_revoked`
       but the family stays alive and the cookies are kept (the frontend retries once, only with the
       successor's cookie, and treats an unchanged cookie as a transient failure, see above). No
       already-issued successor is handed out; that keeps the rotation simple and safe.
       Known limit (#862, open): if the rotation **response** is lost (e.g. mobile network drop), the browser
       keeps the old cookie although the server already rotated it. The next refresh presents it once.
       Within the grace window the SPA treats the 401 as transient and stops sending that cookie; after
       15 s it ends the session locally and the user has to log in again. If that refresh only happens
       after the grace window, the server revokes the family. The frontend cannot detect or avoid this
       case; a fix needs a backend semantics decision.
       Known limit (#862): "never re-sent" holds **per tab lifetime only** (in-memory state). A reload
       within the 15 s, or another tab that never saw the rejection, can send the rejected cookie once more
       (inside the grace window harmless, after it the family is revoked). The 15 s assume the default
       grace window; with a larger `AUTH_REFRESH_REUSE_GRACE` the SPA gives up locally earlier than the server.
     - **Absolute session lifetime** (`AUTH_SESSION_MAX_AGE`, env in seconds, default 30 days): measured from `auth_time`, never
       extended by rotation. A refresh beyond it is rejected with 401 `auth.session_expired` (presented token revoked, cookies
       deleted); the SPA ends the session without retry. Customer-portal sessions have their own cap, `CUSTOMER_SESSION_MAX_AGE`
       (env in seconds, default 30 days, #996), so neither setting changes the other principal type. For both caps a non-integer
       or `<= 0` value is ignored with a warning and the default applies (a 0 cap would end every session at the first refresh).
     - Log events (structured JSON, field `event`, no account data, only `jti`, `family_id` and `client_ip`):
       `jwt.refresh_reuse` (WARNING, once per incident, family just revoked: **alert on this**), `jwt.refresh_reuse_blocked`
       (WARNING, replay into an already revoked family), `jwt.refresh_race` (INFO, grace-window replay, expected occasionally),
       `jwt.refresh_rate_limited` (WARNING, limit above, once per client, minute and worker; `client_ip` only),
       `jwt.session_expired` (INFO, cap reached). Alert rule: any `event="jwt.refresh_reuse"` line.
   - `POST /api/auth/logout` (sent by the SPA only when the user logs out): revokes the refresh cookie's token (and the access token, if sent) and
     their session family (`fid`), so earlier access tokens of the same session (other tabs, pre-rotation
     copies) are invalid too; other sessions of the same user stay alive. Audit-broker tokens (`audit` claim)
     share one family per audit window, so logout revokes only the presented audit token by `jti`. Then it deletes the cookies. Works with the cookie + CSRF header alone, so an expired in-memory access token
     does not block logout. A present cookie always needs the matching CSRF header (a valid `Authorization`
     header does not waive it); otherwise the response is 401 `auth.csrf_invalid`, nothing is revoked, but the
     cookies are still deleted so a reload cannot silently restore the session. If the access token's subject
     differs from the cookie's, only the access token is revoked. If the logout request fails (network/5xx), the
     SPA signs out locally and warns that the session may be restored on reload.
   - `PUT /api/auth/profile` (email and/or password change) requires `current_password` in the body
     (re-authentication). Missing: 400 `auth.reauth_required`; wrong or not a string: 403 `auth.reauth_invalid`;
     nothing changes. Org users only: other tokens get 400 `auth.customer_profile_unsupported` (customer account)
     or `auth.super_admin_profile_unsupported`. A leaked access token alone must not be able to change the
     credentials, because a password change re-issues a refresh cookie.
     Rate-limited like login (5 per 15 minutes), keyed per principal (principal type, organization and id)
     rather than per IP; 429 when exceeded. Every request counts on entry, successful or not, so parallel
     guesses cannot all pass the check while bcrypt runs. Trade-off: a stolen access token can spend the
     5 requests and block the owner's profile changes for 15 minutes. Remaining gap: the limiter is in-memory
     per Gunicorn worker and resets on restart (shared storage: follow-up, #863).
     Email and password change in one transaction (`own_credentials_service.update_own_credentials`): if any
     step fails, validation or database, nothing is applied (no new email next to the old password, no
     `token_version` bump). A taken email is 409 `user.email_exists` (pre-check and unique constraint
     `uq_user_org_email` at commit), a malformed one 400 `user.email_invalid`.
     An admin cannot change their own password or email through the user-management endpoints
     (`POST /users/<own id>/reset-password`, `PUT /users/<own id>` with a changed email): 400
     `user.self_credentials_via_profile`; a malformed new email is refused first. Both sides of that email
     comparison are normalized, so an unnormalized stored email does not block an admin's own role or status edit.
   - Admin-privilege actions on other accounts (#868) also need the calling admin's `current_password`:
     `POST /users` with role `admin`, `PUT /users/<id>` that changes a non-admin's role to `admin` or an
     admin's (normalized) email, and every `POST /users/<id>/reset-password` (audit actions
     `reset_admin_password`, `reset_user_password`). Unchanged values never ask for it. Missing: 400
     `auth.reauth_required`; wrong: 403 `auth.reauth_invalid` (never 401, the SPA's refresh signal). These routes share the profile's rate-limit bucket (scope
     `reauth`, same key); only requests that carry `current_password` count, so ordinary user management is not
     throttled. Limiter and verifier read `current_password` through one helper
     (`reauth_rate_limit.submitted_current_password`): a non-JSON body counts as "no password", and a non-string
     value is counted and refused (403 `auth.reauth_invalid`). Audit events carry ids only (`actor_id`,
     `target_id`, `organization_id`, `action`), never an email or username: `audit.admin_privileged_action` on
     success, `audit.admin_reauth_missing` and `audit.admin_reauth_failed` on refusal, and
     `audit.reauth_rate_limited` (`actor_id`, `principal_type`, `endpoint`, `method`) when the shared budget is
     exhausted; that 429 carries `error_code` `auth.rate_limited`. The SPA shows the password field when its own
     rule or a `auth.reauth_required` answer asks for it, and clears it after `auth.reauth_invalid`.
     Since #991 the same re-auth also covers `PUT /users/<id>` that demotes an admin, deactivates an active
     admin or reactivates a deactivated one, `DELETE /users/<id>` of an admin (password in the JSON body), and
     `PUT /users/<id>/permissions` when the list grants anything the user does not hold yet (audit actions
     `demote_admin`, `deactivate_admin`, `reactivate_admin`, `delete_admin`, `grant_permissions`). A missing
     password and a weak new password are refused first. Then the routes lock the org's active admin rows (if the
     change needs re-auth) and the target row, decide on them which actions need re-auth, and compare the password. On the user-management routes only a wrong or malformed
     password (403 `auth.reauth_invalid`) counts toward the shared 15-minute budget; a second limit
     (`10 per minute`, scope `reauth-burst`) counts every password-carrying request on entry, which keeps
     parallel guesses bounded (#867). `PUT /profile` still counts every request on entry. `is_active` must be
     a JSON boolean (`user.invalid_is_active`). Scope / non-goals: revoking permissions and deactivating or
     deleting a non-admin need no re-authentication. Deactivating or reactivating a non-admin is still recorded as
     `audit.admin_privileged_action` (actions `deactivate_user`, `reactivate_user`), as is deleting one through the API (`delete_user`); an unchanged value is not.
   - Admin lockout guard (#991): an admin cannot demote or deactivate their own account (400
     `user.self_lockout`, checked before re-auth; resending unchanged values passes), and the last active admin
     of an organization can never be demoted, deactivated or deleted (400 `user.last_admin`, also for the CLI
     delete). The check runs in the writing transaction: `admin_lockout_guard.lock_target_for_change` locks the
     org's active admin rows, always before a single user row, and re-checks that the acting admin is still one
     (otherwise 403 `auth.admin_required`), so two admins removing each other at once leave one admin.
     Password resets, permission changes and creating an admin lock the same way until the commit; `PUT /profile`
     locks only the own row. Locks (`user_row_locks`) wait at most `DB_LOCK_TIMEOUT_MS`, then 409 `user.busy`.
   - CSRF (double submit): login/refresh also set a JS-readable `csrf_refresh_token` cookie (`Path=/`);
     the client echoes it in `X-CSRF-TOKEN`. The header must equal the `csrf` claim inside the signed
     refresh token (`JWT_COOKIE_CSRF_PROTECT`). Access-token requests use a header, so they are not CSRF-able.
   - Session restore: after a page reload the SPA calls `/api/auth/refresh` (only if the CSRF cookie exists),
     then `GET /api/auth/profile`. The profile is not cached client-side. Refreshes are single-flight and
     serialized across tabs (Web Locks) because rotation invalidates the previous cookie.
   - Migration: on first start after the release the SPA deletes the old `access_token`, `refresh_token`
     and `user` keys from `localStorage`; such users log in once more.

5. API protection
   - All protected endpoints require valid access token in `Authorization` header.
   - Rate limit potentially public endpoints.

6. Security constraints
   - HTTPS only.
   - Cookie topology: API and SPA are same-site (same origin behind Caddy: `/api/*` is proxied, so
     `SameSite=Strict` works; in dev `localhost:5173` -> `localhost:5000` is cross-origin but same-site and needs
     credentialed CORS incl. the `X-CSRF-TOKEN` header). Cookies are host-only (no `Domain`). If SPA and API
     were ever on different sites, `SameSite=None; Secure` would be required (`AUTH_COOKIE_SAMESITE`).
   - `Secure` is on by default; `AUTH_COOKIE_SECURE=false` is applied only for local http dev (Development/Testing configs).
   - Lifetimes are fixed in `Config`; the old `JWT_*_EXPIRES` env variables are no longer read.
   - Error codes: `auth.csrf_invalid`, `auth.token_missing`, `auth.token_expired`, `auth.token_revoked`, `auth.session_expired`, `auth.token_invalid` (translated de/en under `errors.auth.*`).
   - CORS strict whitelist.
   - Input validation on all auth endpoints.

## Non-functional requirements

- Swagger docs are available in development only.
- Default admin user creation must require password reset in production.
- Logging: auth events (login, logout, invalid token) captured.
