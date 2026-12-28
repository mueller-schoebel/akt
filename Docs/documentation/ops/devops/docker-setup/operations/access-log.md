# Caddy Access Log and Docker Log Rotation

Issue #1070 (step c1 of #935). Data source for SD-11 and rule R8 in the
detection catalog. Production only: the
test environment runs without Caddy (`deploy.yml` uses only `docker-compose.yml` there).

## Format

Caddy writes one JSON line per request to **stdout** (`(access_log)` snippet in `App/Caddyfile`, imported
by the site block and the legacy-domain block). Its own runtime and error log stays on stderr
(global `log default`). Docker's `json-file` driver stores both, so `docker logs` reads them and Vector
(#1071) can pick them up later without a volume or file permissions.

Example (lines are wrapped here; the real line has more `headers` from a browser):

```json
{"level":"error","ts":1796824392.99,"logger":"http.log.access.log0","msg":"handled request",
 "request":{"remote_ip":"203.0.113.7","remote_port":"35272","client_ip":"203.0.113.7",
  "proto":"HTTP/2.0","method":"GET","host":"adv.example.test",
  "uri":"/kunde/org/claim/REDACTED?REDACTED",
  "headers":{"User-Agent":["Mozilla/5.0 (X11; Linux x86_64) ..."],"Accept":["*/*"]}},
 "bytes_read":0,"user_id":"","duration":0.0015,"size":0,"status":502}
```

| Field | Meaning |
|---|---|
| `ts` | Unix time (seconds, float) |
| `request.method`, `request.host`, `request.proto` | as sent |
| `request.uri` | path only; the query string becomes `?REDACTED`, the segment after `/claim/` becomes `REDACTED` |
| `request.client_ip` | the client IP; equals `remote_ip`, because Caddy is the edge and trusts no proxy in front of it. The backend sees the same address: Caddy overwrites `X-Forwarded-For`, and the backend trusts that header only from Caddy's edge subnet (`TRUSTED_PROXIES`, `trusted_proxy.py`). |
| `request.headers` | everything except the deleted headers below; `User-Agent` cut to 120 characters |
| `status`, `duration` (seconds), `size` (response bytes), `bytes_read` (request body bytes) | |
| `level` | `error` for 5xx, `info` otherwise (Caddy default) |

## What is filtered, and why

URLs and headers that carry secrets or personal data:

- **Claim deep link** `/kunde/<org>/claim/<claim_secret>?number=<n>` (printed ticket QR, HAP-25/HAP-48).
  The `claim_secret` sits in the **path**, so a query filter alone would not catch it. On `/kunde`
  paths, everything after `claim/` is masked. The match is case-insensitive (React Router matches
  routes case-insensitively) and tolerates repeated slashes (`/claim//<secret>`).
- **`redirect=`** on `/kunde/<org>/login` and `/register`: ClaimScreen passes the full claim path,
  including the secret, as this parameter.
- **`number=`** (winning number) and **`search=`** (customer, donor and user names on the admin API).

The whole query string is cut, not single parameters, so a parameter added later cannot leak. The claim
POST to `/api/public/customer-portal/account/claim/<org_slug>` sends the secret in the body, which is
never logged. It keeps its `org_slug` in the log, because the mask only applies to `/kunde` paths. No
admin route carries a token in the URL (JWTs travel as header or cookie,
`JWT_TOKEN_LOCATION = ["headers", "cookies"]`).

**Limit:** `request>uri` is the raw URI as sent; Caddy does not normalize it before logging. The mask
covers the encodings `cl%61im` and `%2F` as a separator. Other encodings (for example `%63laim`) pass
through unmasked. Links that the app produces (QR export, ClaimScreen) never use them.

Deleted headers:

- Credentials: `Authorization`, `Proxy-Authorization`, `Cookie`, `X-Csrf-Token`.
- `Referer`: the same-origin Referer is the full URL, for example a claim link.
- IP headers that the client can set and that would skew any analysis: `X-Forwarded-For`, `Forwarded`,
  `X-Real-Ip`, `True-Client-Ip`, `Cf-Connecting-Ip`. The trusted value is `client_ip`.
- All response headers (`resp_headers`, including `Set-Cookie`).

All other request headers stay, because Caddy's filter has only a denylist for single keys. An
allowlist is possible as a follow-up: delete `request>headers` completely and add the User-Agent back
with `log_append user_agent {http.request.header.User-Agent}` (tested with Caddy 2.11).

The same filter applies to Caddy's error log `http.log.error` on stderr. Each failed proxy attempt
(for example a 502 while the backend restarts during a deploy) writes the full request there. The
`fields` block therefore appears twice in the Caddyfile: in the global `log default` and in
`(access_log)`. A snippet cannot be imported into the global options.
`App/scripts/check_prod_compose.sh` fails if the two copies differ, if a site block lacks
`import access_log`, or if `caddy validate` fails with the pinned prod image. The `Edge Config` job in
`pr-dev-checks.yml` runs it on every PR into `dev` that touches the Caddyfile or a compose file.

**A new route with a secret in its path needs its own `regexp` line** under `request>uri`, in both
copies.

**nginx containers (frontend, PWA):** the access log is off since #1119 (`access_log off;` in both
`nginx.conf` files), so Caddy is the only source of request lines. Before, the image's default log
wrote the query string, `Referer` and `X-Forwarded-For` to stdout, and in the PWA the claim secret.
nginx keeps its error log on stderr (`error_log`, unchanged). On error-level events that log still holds
the client IP, the request line with the query string, and the `Referer`. Tested locally: an image
without `index.html` answers the claim path with a redirect-cycle error (500), and that line carries all
three. With the stock `index.html`, the claim path logs nothing, because `try_files` falls back to it.

## Both streams contain raw IPs

| Stream | Content |
|---|---|
| stdout | access log, one line per request to the site or legacy address |
| stderr | Caddy's runtime and error log, with the same filter: `http.log.error` lines, certificate events, and access lines of the logger `http.log.access` (no suffix) for requests to hosts that no site block serves, for example port 80 with a bare IP or an unknown `Host`. These also carry the **raw client IP**. |

`http.stdlib` lines such as `TLS handshake error from <IP>` are logged at debug level in Caddy 2.11,
so they do not appear at the default level (checked locally). They would appear, with the IP, if
someone set `level DEBUG`. Retention and privacy therefore apply to both streams.

## Rotation and retention

`logging` in the compose files, `json-file` driver:

| Service | Limit | Why |
|---|---|---|
| `caddy` (`docker-compose.prod.yml`) | `max-size: 20m`, `max-file: 5` (100 MB, both streams) | about 7 days at the December peak, see below |
| all others (`x-logging` in `docker-compose.yml`) | `max-size: 10m`, `max-file: 3` (30 MB) | backend JSON events, also with raw IPs in `auth.*` and `jwt.*` |

Estimate (not measured): a browser request makes a line of about 1 KB, about 1.4 KB inside Docker's
`json-file` wrapper. 100 MB therefore hold about 70,000 requests. A PWA visit makes about 10 requests,
so 1,000 visits a day plus bot traffic come to roughly 7 days.

> **Blocker for the privacy policy (#1072): the 7-day period is NOT met.** The rotation is
> size-based, not time-based. An Advent calendar has about eleven quiet months a year. Then the same
> 100 MB hold raw IPs for months, not 7 days
> (decision 2026-12-08).
> The privacy policy may only promise a period once deletion is time-based. Options: a host timer
> that recreates the Caddy container weekly (the log is deleted with the container), or Vector (#1071)
> taking over the raw log with a time-based period.

Measure the volume after the rollout on the host. The file holds both streams:

```bash
sudo du -h "$(docker inspect -f '{{.LogPath}}' advent-caddy)"*
```

Note the value after 24 h and after 7 days, then adjust `max-size`. The target is about 14 MB per day
at the peak.

Recreating a container deletes its log. That happens on every deploy that changes the service's
config.

## Reading on the host

```bash
# Access log (stdout and stderr together, only request lines):
docker logs --since 1h advent-caddy 2>&1 | jq -c 'select((.logger // "") | startswith("http.log.access")) | {ts, ip: .request.client_ip, m: .request.method, uri: .request.uri, status}'
# Error statuses per IP in the last 24 h:
docker logs --since 24h advent-caddy 2>&1 | jq -r 'select((.logger // "") | startswith("http.log.access")) | select(.status >= 400) | .request.client_ip' | sort | uniq -c | sort -rn | head
# Errors (stderr, also with IPs):
docker logs --since 1h advent-caddy 2>&1 | jq -c 'select(.level == "error" and ((.logger // "") | startswith("http.log.access") | not))'
```

## Privacy

- Client IPs are personal data. In both streams they exist raw, bounded only by the rotation above
  (see the blocker). Pseudonymization (HMAC, monthly key rotation) happens later in Vector (#1071),
  not in Caddy.
- Read the log on the host only. Do not copy it off the host or attach it to issues; share aggregated
  counts instead.
- Legal basis and the sentence for the privacy policy (purpose and retention period) come with #1072.
  The privacy policy is not changed here.

## Rollout

- **First rollout of #1070:** the `logging` block changes the config hash of every service. The
  deploy therefore recreates **all** containers, including db, clamav and docker-proxy, and their
  previous logs are lost. Deploy outside the December peak. `deploy.sh migrate` waits for db to be
  healthy (`up --wait`) before the migration starts. clamav is not awaited, because the migration
  does not need it and its healthcheck can take minutes.
- **Caddyfile changes:** the Caddyfile is a single-file bind mount. Compose does not recreate Caddy
  when only the file changes, and a checkout that replaces the file leaves the container on the old
  inode, so `caddy reload` would read the old content. `deploy.sh release` therefore compares the
  file's SHA-256 inside the container with the checkout and recreates Caddy if they differ (a few
  seconds without the edge).
- **Rollback:** `deploy.sh release` probes the site through Caddy and TLS, and the rollback restores
  the previous Caddyfile (#91, see
  [deploy hardening](../../github-actions/deploy-gate/deploy-hardening.md#rollback)). Compose files
  are not rolled back; by hand: check out the previous files, then
  `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate caddy`.
