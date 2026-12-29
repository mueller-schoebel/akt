# Caddy Access Log, Client IP Files and Docker Log Rotation

Issue #1070 (step c1 of #935). Data source for SD-11 and rule R8 in the
detection catalog. Production only: the
test environment runs without Caddy (`deploy.yml` uses only `docker-compose.yml` there).

## Format

Every site block in `App/Caddyfile` has a bare `log` directive. The global options then send each request
line to two places:

- **stdout**, with the client IP cut to its network (IPv4 /24, IPv6 /48) and without the port
- **`/var/log/caddy/client-ip.log`** in the volume `caddy_client_ip_logs`, with the full client IP

Docker's `json-file` driver stores stdout and stderr. It rotates by size only, so nothing with a full
client IP may go there (see [Client IPs](#client-ips-where-and-how-long)).

Example (lines are wrapped here; the real line has more `headers` from a browser):

```json
{"level":"error","ts":1796824392.99,"logger":"http.log.access","msg":"handled request",
 "request":{"remote_ip":"203.0.113.0","client_ip":"203.0.113.0",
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
| `request.client_ip` | the client IP (masked on stdout, full in the file); equals `remote_ip`, because Caddy is the edge and trusts no proxy in front of it. The backend sees the same address: Caddy overwrites `X-Forwarded-For`, and the backend trusts that header only from Caddy's edge subnet (`TRUSTED_PROXIES`, `trusted_proxy.py`). |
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

The same filter applies to the client IP file. The `fields` block therefore appears twice in the
Caddyfile; a snippet cannot be imported into the global options. `App/scripts/check_prod_compose.sh`
fails if the two copies differ in more than the IP mask, if a site block lacks the bare `log`, or if
`caddy validate` fails with the pinned prod image. It also runs the Caddyfile in that image and checks
that full IPs appear only in the file and that files past the limit are deleted. The `Edge Config` job in
`pr-dev-checks.yml` runs it on every PR into `dev` that touches the Caddyfile or a compose file.

**A new route with a secret in its path needs its own `regexp` line** under `request>uri`, in both
copies.

**nginx containers (frontend, PWA):** the access log is off since #1119 (`access_log off;` in both
`nginx.conf` files), so Caddy is the only source of request lines. Before, the image's default log
wrote the query string, `Referer` and `X-Forwarded-For` to stdout, and in the PWA the claim secret.
nginx keeps its error log on stderr (`error_log`, unchanged). On error-level events that log still holds
the address of the peer (in production that is Caddy, not the client: no `real_ip` is configured), the request line with the query string, and the `Referer`. Tested locally: an image
without `index.html` answers the claim path with a redirect-cycle error (500), and that line carries all
three. With the stock `index.html`, the claim path logs nothing, because `try_files` falls back to it.

## Client IPs: where and how long

Maintainer decision (2026-12-29): a full client IP is kept for at most 7 days and is replaced afterwards.
The user id stays, for the investigation of incidents. Implementation: the long-lived log gets the masked
address from the start, and the full address exists only in files that are deleted by age. After the
deletion, only the masked line is left.

| Place | Client IP | Deleted |
|---|---|---|
| Caddy stdout (access lines) | masked | by size, 100 MB |
| Caddy stderr (runtime log: certificates, start) | none | by size, same 100 MB |
| Caddy `client-ip.log`, volume `caddy_client_ip_logs`: access lines, plus the error lines of `http.log.error`, `http.handlers` and `http.stdlib` | **full** | a new file every hour, deleted 6 days after it was closed; a line lives at most about 6 days and 2 hours |
| Backend stdout (`auth.*`, `jwt.*`, `customer_claim.*`, `demo.*`, exports and other events with `client_ip`) | masked | by size, 30 MB |
| Backend `client-ip-<hour>.jsonl`, volume `client_ip_logs` (`CLIENT_IP_LOG_DIR`): the same events | **full** | 6 days after the start of the hour, by an hourly job in the backend that also runs at each start |
| Database, failed keys of the audit broker (test environment only) | keyed hash | when the audit window is opened or the key changes. Rows from before this change hold the full address until then |
| Rate limiter | full, in memory only | with the process |

Caddy's error lines (for example a 502 while the backend restarts) can name the client address in free
text, which no field filter reaches. They are therefore only in the file. The container log still shows the
request with its status.

**Limits:**

- Deletion needs a running container. While Caddy or the backend is stopped, its files stay; the backend
  deletes at the next start, Caddy with the first log line after the start. The file that Caddy was
  writing when it stopped gets its age from the first rotation after the restart, so an outage of
  more than about 21 hours can keep those lines longer than 7 days.
- Do not add the two volumes to a backup, and do not move `CLIENT_IP_LOG_DIR` into `backend_data`:
  `backup_db.sh` archives that volume, and backups are kept much longer than 7 days.
- Under heavy load the Caddy files are also limited by size (400 files of up to 20 MiB before
  compression); then the oldest go first, before the 6 days are over.
  A backend file stops at 10 MiB per hour; further events of that hour are only on stdout, masked.
- A client can put an address into a header that the filter does not know. Such a header stays in the
  masked line.
- Not covered, because it is outside this repository: logs of the host (sshd, fail2ban, journald), the
  proxy in front of the test environment, and copies someone made by hand.

## Rotation of the container logs

`logging` in the compose files, `json-file` driver, by size only:

| Service | Limit |
|---|---|
| `caddy` (`docker-compose.prod.yml`) | `max-size: 20m`, `max-file: 5` (100 MB, both streams) |
| all others (`x-logging` in `docker-compose.yml`) | `max-size: 10m`, `max-file: 3` (30 MB) |

Estimate (not measured): a browser request makes a line of about 1 KB, about 1.4 KB inside Docker's
`json-file` wrapper. 100 MB therefore hold about 70,000 requests, roughly 7 days at the December peak and
months in the quiet part of the year.

Measure on the host:

```bash
sudo du -h "$(docker inspect -f '{{.LogPath}}' advent-caddy)"*
docker exec advent-caddy du -sh /var/log/caddy
```

Recreating a container deletes its log. That happens on every deploy that changes the service's
config. The client IP volumes survive it.

## Reading on the host

```bash
# Access log with masked IPs:
docker logs --since 1h advent-caddy 2>&1 | jq -c 'select((.logger // "") | startswith("http.log.access")) | {ts, ip: .request.client_ip, m: .request.method, uri: .request.uri, status}'
# Full IPs, current hour, and error statuses per IP over all kept files:
docker exec advent-caddy cat /var/log/caddy/client-ip.log | jq -c '{ts, ip: .request.client_ip, uri: .request.uri, status}'
docker exec advent-caddy sh -c 'cd /var/log/caddy && zcat *.gz; cat client-ip.log' | jq -r 'select((.logger // "") | startswith("http.log.access")) | select(.status >= 400) | .request.client_ip' | sort | uniq -c | sort -rn | head
# Caddy errors (e.g. 502 with the reason):
docker exec advent-caddy cat /var/log/caddy/client-ip.log | jq -c 'select(.level == "error" and ((.logger // "") | startswith("http.log.access") | not))'
# Backend security events with full IPs:
docker exec advent-backend sh -c 'cat /var/log/akt/client-ip/*.jsonl' | jq -c '{timestamp, event, client_ip, user_id}'
# Check of the deletion: no file may be older than 7 days.
docker exec advent-caddy ls -l /var/log/caddy; docker exec advent-backend ls -l /var/log/akt/client-ip
```

## Privacy

- Client IPs are personal data. Where they are and how long is in the table above. Vector (#1071) must
  read the client IP files, not stdout, if it needs full addresses for pseudonymization (HMAC).
- Read the log on the host only. Do not copy it off the host or attach it to issues; share aggregated
  counts instead.
- Legal basis and the sentence for the privacy policy (purpose and retention period) come with #1072.
  The privacy policy is not changed here.

## Rollout

- **First rollout of the client IP files:** the new volumes and the new variable change the config of
  `caddy` and `backend`, so the deploy recreates both and Docker deletes their old logs with full IPs.
  Check afterwards that no stopped old container is left (`docker ps -a`); its log would stay.
  A rollback to a version before this change writes full IPs to stdout again.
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
