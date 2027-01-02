# Security Event Log

Optional, production only, **off by default**. A collector ([Vector](https://vector.dev), service `vector` in
`App/docker-compose.prod.yml`) reads the short-lived files with full client IPs and writes the security events
to one file per UTC day, with a pseudonym instead of the address. These files are kept for 90 days.

| Data | Client IP | Kept |
|---|---|---|
| [client IP files](../../devops/docker-setup/operations/access-log.md#client-ips-where-and-how-long) of Caddy and the backend | full | at most 7 days |
| `/var/lib/tombola/security-events/security-<date>.jsonl` | `client_ip_hmac` | 90 days, by the date in the name |

`client_ip_hmac` is HMAC-SHA256 of the address. The key is random, exists only on the host and is replaced in
the first run of each month; the old one is not kept. Within a month, events of one address can be linked.
After that nobody can turn the pseudonyms back into addresses or link them to those of another month.
User and account ids stay in the events, so the files are still personal data.

## What is written

- **Backend:** all events named `auth.*`, `customer_auth.*`, `jwt.*`, `audit.*`, `demo.*` and `config.*`, and
  `customer_claim.failed`.
- **Caddy:** requests answered with 4xx or 5xx, as event `http.request` with status, method and path. The path is
  decoded, the query string is removed, PWA paths are cut to `/kunde/`, and anything that looks like an email or IP
  address is masked.

`App/vector/vector.yaml` lists the fields that are copied. Everything else is dropped, for example the message
text, the request id, headers and the user agent. To add an event or a field, change that list.

The backend writes events without a client IP (for example `audit.*`) to its container log only. With
`SECURITY_EVENT_LOG=true` it also writes them to `security-<hour>.jsonl` in the volume `client_ip_logs`, deleted after 6
days like the other files there. The collector therefore needs no access to Docker or to container logs.

The container has no network, a read-only root file system, no capabilities, and reads its sources read-only.

## Turn on

The release with this feature must be deployed. Run as root in `App/` of the deploy checkout:

```bash
# 1. Directories and the first key
scripts/ops/security_log_maintenance.sh --init

# 2. Upkeep: deletion, key rotation, check of the collector
install -m 644 scripts/systemd/tombola-security-log.service scripts/systemd/tombola-security-log.timer \
  scripts/systemd/tombola-security-log-alert@.service /etc/systemd/system/   # adjust the path in ExecStart=
touch /etc/tombola/security-log.env && chmod 600 /etc/tombola/security-log.env
editor /etc/tombola/security-log.env   # NTFY_URL=https://<ntfy host>/<topic>
systemctl daemon-reload

# 3. Collector
chmod a+r vector/vector.yaml
scripts/ops/compose_prod.sh --profile security-log up -d --no-deps vector
systemctl enable --now tombola-security-log.timer
```

4\. Set the GitHub Actions variable `SECURITY_EVENT_LOG=true` in the production environment and deploy. The
deployment workflow must pass it to `Backend/.env` like `.github/deploy.yml.template` does.

Check:

```bash
docker ps --filter name=advent-vector                     # Up, not Restarting
docker logs advent-vector                                 # no ERROR
tail -n 3 /var/lib/tombola/security-events/security-"$(date -u +%F)".jsonl
docker exec advent-backend printenv SECURITY_EVENT_LOG    # true
systemctl start tombola-security-log.service; journalctl -u tombola-security-log.service -n 20 --no-pager
systemctl start 'tombola-security-log-alert@test.service' # must arrive as an ntfy message
```

On the first start the collector also reads the files of the last days. A plain `docker compose up` and a deploy
never start it. Once it exists, `deploy.sh release` updates it when the image or `vector.yaml` has changed.
A collector that you have stopped (`docker stop advent-vector`) stays stopped in a deploy and in the daily upkeep, which reports it.
Start it again with the command of step 3 plus `--force-recreate`.

## Copy to the home server

The home server pulls the files; the production host has no access to it. Do not use the backup directory or
`pull_backups.sh` for this: that archive has other retention times and reports unencrypted files.

On the production host, allow a separate read-only user and key (`rrsync` comes with rsync):

```bash
chmod 711 /var/lib/tombola
chgrp <pull user> /var/lib/tombola/security-events && chmod 2750 /var/lib/tombola/security-events
# ~<pull user>/.ssh/authorized_keys:
# restrict,command="rrsync -ro /var/lib/tombola/security-events" ssh-ed25519 <key>
```

On the home server, daily. `--delete` removes what the production host has deleted; the second command
enforces the 90 days even if the pull fails:

```bash
rsync -a --delete -e 'ssh -i <key file>' <pull user>@<production host>:./ /srv/security-events/
find /srv/security-events -name 'security-*.jsonl' -mtime +89 -delete
```

Never copy the key `/etc/tombola/security-log/ip_hmac_key` and never add its directory to a backup.

## Limits

- **Flood, one client:** at most 300 lines per client and event in 5 minutes are kept. An IPv6 /64 counts as one client.
- **Flood, many clients:** at most 10,000 Caddy lines per hour are kept. A backend file ends at 10 MiB per hour;
  login and refresh events may use 5 MiB more, and events without a client IP have their own file. When a file reaches
  a limit, the event `audit.log_file_full` is written once, because later events of that hour may be missing.
- **Disk:** there is no limit for the total size. If many clients kept every limit reached for 90 days, the day files
  would grow to about 60 GB (estimate). Watch the free space: `du -sh /var/lib/tombola/security-events`.
- **Oversized lines:** a log line above 1 MiB (only huge request headers make one) is dropped without a message,
  because Vector would print its start with the address.
- **Collector stopped:** it continues where it stopped. Lines that Caddy wrote before an hourly file change in
  that time are lost, because only the current Caddy file is read. Backend files are all read.
- **Time zone:** the backend container must run in UTC, as it does by default. Its log lines name no time zone,
  and the collector reads them as UTC.
- **Month change:** an address gets a new pseudonym at about 00:10 UTC on the first day.
- **Disk full or directory not writable:** the events of that time are lost; the daily upkeep reports the errors.

## Turn off

Set `SECURITY_EVENT_LOG=false` and deploy, then as root in `App/`:

```bash
scripts/ops/compose_prod.sh --profile security-log rm -sf vector
systemctl disable --now tombola-security-log.timer
rm /etc/systemd/system/tombola-security-log.{service,timer} /etc/systemd/system/tombola-security-log-alert@.service
rm -r /etc/tombola/security-log /etc/tombola/security-log.env
rm -r /var/lib/tombola/security-events   # nothing deletes the files any more once the timer is off
systemctl daemon-reload
```

Tests: `bash App/scripts/ops/security_log_test.sh` (needs Docker; own compose project and volumes).
