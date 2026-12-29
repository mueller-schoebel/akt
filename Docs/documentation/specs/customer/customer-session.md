# Customer-portal session (cookie refresh)

Backend contract of the customer PWA's login session since #996 (PR 2). Design and PR sequence:
[`pwa-httponly-tokens-plan.md`](pwa-httponly-tokens-plan.md). The admin app's session is described in
[`authentication.md`](../platform/auth/authentication.md); this one reuses its rotation, reuse detection
and absolute session cap, but has its own cookies and endpoints.

## Tokens

- Login and register (`POST /api/public/customer-portal/account/login`, `.../register`) return
  `{access_token, account}`. The refresh token is **never** in a body (decision E1); it is set as a cookie.
- Both tokens carry `fid` (session family) and `auth_time` (login time). Rotation carries both forward.
- The refresh token's `csrf` claim is set explicitly at issuance, independent of the admin app's global
  `JWT_COOKIE_CSRF_PROTECT`. A customer refresh token without it is rejected (`auth.token_invalid`).
- Lifetimes: access token 1 h (the PWA refreshes silently since PR 3; lowering it to 15 min per plan E2 is a backend follow-up), refresh token 30 d
  (`CUSTOMER_REFRESH_TOKEN_EXPIRES`), absolute session cap `CUSTOMER_SESSION_MAX_AGE` (env in seconds,
  default 30 d; an invalid or `<= 0` value is ignored with a warning).

## Cookies

The admin app and the PWA share one origin, and flask-jwt-extended's `JWT_*` cookie settings belong to the
admin app. The customer cookies are therefore set and checked by hand (`customer_auth_cookies.py`):

| Cookie | Attributes |
| --- | --- |
| `customer_refresh_token` | HttpOnly, `Path=/api/public/customer-portal/account/session`, Max-Age 30 d, host-only |
| `customer_csrf_refresh_token` | JS-readable, `Path=/`, Max-Age 30 d, value = the refresh token's `csrf` claim |

`Secure` and `SameSite` follow `JWT_COOKIE_SECURE` (`AUTH_COOKIE_SECURE`) and `JWT_COOKIE_SAMESITE`
(`AUTH_COOKIE_SAMESITE`, default `Strict`). The admin cookies (`refresh_token_cookie`, `csrf_refresh_token`)
are never set or read by the customer endpoints, and a customer refresh token in the admin cookie is
rejected by `/api/auth/refresh`. A PWA cookie parser must match the name anchored
(`split('; ')` + `startsWith`), never with `includes`, because the admin name is a suffix of the customer name.

## Endpoints

| Endpoint | Behaviour |
| --- | --- |
| `POST .../account/session/refresh` | Cookie plus `X-CSRF-TOKEN` header. Rotates the cookie and returns `{access_token, account}`. Rate limit 30 per minute per IP (429). |
| `POST .../account/session/logout` | Cookie plus `X-CSRF-TOKEN` and/or a customer Bearer token. Revokes the presented tokens and their family, deletes the cookies. A valid Bearer token is revoked with its family even when the cookie's CSRF check fails; the cookie's token only with a matching header. A missing/wrong header answers 401 `auth.csrf_invalid` and **keeps** the cookies, so a cross-site POST cannot delete them (relevant if `SameSite=None` is ever configured). Rate limit 30 per minute per IP. |
| `POST .../account/logout` | Legacy Bearer logout for PWA bundles from before #996 (removed in PR 4). Now also revokes the family and deletes the cookies, so a cookie set at login cannot outlive this logout. A body `refresh_token` is revoked only if it belongs to the same account. |
| `DELETE .../account/account` | Deletes the account and clears `portal_account_id` in every organization that has a customer of it, with or without a link row (#159); the customers stay. The 204 response deletes the cookies. If an organization's schema cannot be read, the answer is 409 `customer_account.deletion_pending`: nothing has changed, repeat the call. |
| `DELETE .../account/account/org-data/<org_slug>` | Erases (or anonymizes) the account's data in one organization. If no other organization uses the account afterwards, the account and its push subscriptions are deleted too (#84, same rule as the admin anonymization and the retention run); then the response has `account_deleted: true` and deletes the cookies. If another organization's schema cannot be checked, the answer is 409 `customer_account.release_pending`: the data is erased, link and account stay, and a repeated call finishes. Rate limit 10 per minute per IP. |

Refresh checks, in this order (`verify_customer_refresh_cookie`):

1. Cookie present (`auth.token_missing`) and CSRF header present (`auth.csrf_invalid`).
2. Signature and expiry (`auth.token_expired`, `auth.token_invalid`), then the header must equal the token's
   `csrf` claim (`auth.csrf_invalid`). An expired token with a wrong header therefore gets `auth.token_expired`.
3. `type == refresh`, `principal_type == customer_account` and `fid` present, else `auth.token_invalid`.
   This runs before the blocklist, so a foreign (admin) token never triggers reuse handling here, and
   pre-#996 customer refresh tokens (no `fid`, once returned in the body) can never become a cookie session.
4. Blocklist (`jti` or `fid`). A rotated token inside the grace window: `auth.token_revoked`, cookies kept.
   Later: the family is revoked (`jwt.refresh_reuse`), cookies deleted.
5. Principal still exists and `tv` matches (`principal_lookup`), else 401 with the lookup's code, cookies deleted.
6. Absolute cap from `auth_time` (`auth.session_expired`, cookies deleted).

Rejections at steps 1 to 3 keep the cookies (the client decides, as in the admin app). Every rejection logs
`jwt.customer_refresh_rejected` with the `error_code`: `auth.token_missing` and `auth.csrf_invalid` at INFO
(routine client states), all others at WARNING. No new error codes; all are translated under
`errors.auth.*`.

## Known limitation: lost rotation response

Same fail-closed design as the admin app (#862), kept on purpose (maintainer decision, #1061): if the
response of a successful refresh is lost (e.g. mobile network drop), the browser still holds the rotated-out
cookie. A retry within the grace window (`AUTH_REFRESH_REUSE_GRACE`, default 10 s) gets 401
`auth.token_revoked` with the cookies kept, but no successor; a retry **after** the window is treated as
reuse and revokes the whole family. Either way the user has to log in again. On mobile networks this is
more likely than in the admin app. A fix (e.g. handing out the already-issued successor) needs a backend
semantics decision and is tracked in #862.

## Client (PWA, since PR 3)

`App/CustomerPWA/src` keeps no token in browser storage:

- **Access token and email in memory only** (`utils/authSession`). Nothing auth-related is written to
  localStorage. Each tab holds its own access token, so each tab rotates the cookie once for its own token.
- **Session lock** (`utils/sessionLock`): every request that presents the refresh cookie (refresh and logout)
  runs inside the Web Lock `customer-pwa-auth-refresh` (wait capped at 15 s) and reads the CSRF cookie inside
  it. Session requests time out after 10 s.
- **Startup** (`utils/sessionBootstrap`, called once from `main.tsx`):
  - Legacy keys (`customer-pwa:auth-token`, `customer-pwa:account-email`, `customer-pwa:refresh-token`) are
    removed. If a legacy access token existed, the legacy `POST .../account/logout` revokes it, its family
    and the legacy refresh token sent in the body (retried once on a network failure; nothing is kept for a
    later retry, since that would mean keeping the token). An expired legacy access token gets 401 there, so
    its refresh token is not revoked; it has no `fid` and is rejected by the cookie endpoints anyway. A CSRF
    cookie still present afterwards is revoked via `/session/logout`. No restore follows: such users log
    in once more (plan E8).
  - Otherwise, only if `customer_csrf_refresh_token` exists, `/session/refresh` restores the session. Screens
    that need an account show a loading state meanwhile instead of the login form. A dead session (401/403)
    ends locally; offline, timeout or 5xx keeps the cookie and retries on the `online` event.
- **Refresh** (`utils/sessionRefresh`, port of the admin app's `tokenRefresh.ts`/`refreshRace.ts`): single
  flight per tab, a cookie rejected with `auth.token_revoked` is never sent again, and the session ends
  locally 15 s after such a rejection. `authorizedFetch` refreshes on a 401 and retries the request once; if
  another caller already refreshed, it retries with the current token. The proactive refresh runs 60 s
  before `exp` and on `visibilitychange`, at most once per 30 s (a device clock running ahead would
  otherwise loop), and retries a transient failure with backoff (30 s, 60 s, 120 s, then every 5 min).
  A dead session ends locally without a logout request (#1039) and is broadcast to the other tabs.
- **Logout** (`utils/logoutSession`, used by `AppHeader` and `KontoScreen`):
  1. Remove this device's push subscription while the session still exists, so `authorizedFetch` can
     refresh an expired token (capped at 2 s). Without any token it is skipped; the subscription then stays
     until the browser drops it or the next login replaces it.
  2. Clear the memory (a generation counter drops any refresh still in flight) and broadcast `logout`.
  3. `POST /session/logout` (`keepalive`) with Bearer and CSRF header, inside the session lock. A 401
     `auth.token_revoked`/`auth.csrf_invalid` may mean another tab rotated the cookie just before: retried
     once with the current cookie. Other 401s, or a second such 401, count as done (the cookie cannot
     restore a session either).
  - If the server cannot be reached (network, timeout, 429, 5xx), the user is logged out locally and the
    header shows a hint that a reload may restore the session (`logoutFailed`). While it is set, no restore
    runs, and the `online` event retries the logout. A login in another tab clears it (the new login
    replaced the cookie).
- **Account deletion** (directly, or `account_deleted: true` after an org-data deletion): the response
  clears the cookies; the client only clears its memory and the browser's own push subscription. After an
  org-data deletion, the calendar page confirms that data and login are gone.
- **Concurrent use**: a claim or contact self-service locks the account row until its customer is
  committed (`account_lock.py`); a deletion locks it exclusively. Waiting too long gives 409 `customer_account.busy`.
- **Other tabs**: `BroadcastChannel` `customer-pwa:auth` (`login` makes other tabs restore, `logout` makes
  them clear). Without it, the other tab finds out at its next 401.
- **CSRF cookie deletion** (after a lost session, #862) mirrors the backend's attributes: `Path=/`,
  host-only, `Secure` on HTTPS. `SameSite` is not part of a cookie's identity, so it need not match.
- **Errors**: the PWA translates `errors.auth.*` from its own locale files (`errors.de.json`, `errors.en.json`; the `errors` subtree is split out of `de.json`/`en.json` to stay under the 200-line limit).

The legacy `POST .../account/logout` is only called during the legacy-key migration and can be removed in
PR 4 once no old bundle is in use. PR 2 and PR 3 are released to `main` together (PO decision), so no
deployed bundle leaves a cookie behind that a later reload could restore.
