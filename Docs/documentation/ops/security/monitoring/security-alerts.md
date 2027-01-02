# Security Alerts

`App/scripts/ops/security_alerts.py` runs every 5 minutes on the production host, checks the day files of the
security event log (`/var/lib/tombola/security-events`, written by the collector `vector`) against a few rules
and sends the result to an ntfy topic. It only reports; it blocks nobody. Nothing runs until the timer is
installed.

```text
R1 Failed logins from one address: 12
```

A message holds the rule and a number, no address, pseudonym, account, organization or host name, because it
leaves the host. Each rule sends at most one message per hour. Events in between are counted in the next one.

| Rule | Counts | Priority |
|---|---|---|
| R1 | `auth.login_failed`, from the limit per address on | default |
| R1-customer | `customer_auth.login_failed` and `customer_claim.failed` together, with the limit of R1 | default |
| R2 | `auth.login_failed`, from the limit per organization on (logins without a valid organization are one group) | high |
| R3 | every `jwt.refresh_reuse` | high |
| R4 | every `audit.admin_privileged_action` | low |
| R5 | `audit.admin_reauth_failed`, from the limit per admin on, and every `audit.reauth_rate_limited` | high |
| R6 | every `audit.access_denied` and `audit.broker_lockout` | default |
| R7 | every `config.trusted_proxies_unset` in production | high |
| Log-full | every `audit.log_file_full`: a log file of the backend reached its size limit, so events of that hour may be missing | high |
| Source | runs in which the events were not readable or the collector did not run | high |

R6 cannot occur in production as long as it is set up as intended: the audit broker is only registered with
`AUDIT_BROKER_ENABLED`, which belongs to the test environment. A message means that production has it enabled.

Once a group has reached its limit, every further event within the time of the limit counts as well.

The limits are settings on the host and have no defaults here, because this repository is public. A limit is
`<events>/<minutes>`: so many events of one address, organization or admin within that time. The time of the event
counts, so lines that the collector writes late are judged correctly. The rules are a table (`RULES`) at the top
of the script; a new rule is a new row.

## Install

The security event log must be running with `SECURITY_EVENT_LOG=true`; without that setting R4, R5, R6 and R7 see
no events. Python 3.9 or newer is needed. If the checkout is not at the path in `ExecStart=`, adjust the unit.

```bash
cd /home/runner/AdventskalenderTombola/App/scripts/systemd
sudo install -m 644 tombola-security-alerts.service tombola-security-alerts.timer \
  tombola-security-alerts-alert@.service /etc/systemd/system/
sudo install -d -m 755 /etc/tombola
sudo touch /etc/tombola/security-alerts.env && sudo chmod 600 /etc/tombola/security-alerts.env
sudoedit /etc/tombola/security-alerts.env
```

```ini
NTFY_URL=https://<ntfy host>/<topic>
SECURITY_ALERT_R1=<events>/<minutes>
SECURITY_ALERT_R2=<events>/<minutes>
SECURITY_ALERT_R5=<events>/<minutes>
```

```bash
sudo systemctl daemon-reload
sudo systemctl start tombola-security-alerts.service   # first run: only remembers the current end of the files
sudo systemctl enable --now tombola-security-alerts.timer
```

Without `NTFY_URL` the messages only go to the journal.

Verify:

```bash
echo '{"event":"jwt.refresh_reuse","timestamp":"'"$(date -u +%FT%TZ)"'"}' |
  sudo tee -a /var/lib/tombola/security-events/security-"$(date -u +%F)".jsonl
sudo systemctl start tombola-security-alerts.service   # must arrive: "R3 Reused refresh tokens: 1"
journalctl -u tombola-security-alerts.service -n 20 --no-pager
sudo systemctl start 'tombola-security-alerts-alert@test.service'   # must arrive as an ntfy message
```

## Observe first

Keep the start limits for two weeks, compare the messages with the day files, then change the limits in
`/etc/tombola/security-alerts.env`. They apply from the next run. Blocking addresses automatically is a separate step
after that.

## Look into a message

```bash
cd /var/lib/tombola/security-events
# R1: failed logins per pseudonym and hour
sudo jq -r 'select(.event == "auth.login_failed") | "\(.timestamp[:13]) \(.client_ip_hmac)"' security-"$(date -u +%F)".jsonl | sort | uniq -c
# all events of a rule
sudo jq -c 'select(.event == "jwt.refresh_reuse")' security-"$(date -u +%F)".jsonl
```

Full addresses are only in the client IP files of the last days, see
[access-log.md](../../devops/docker-setup/operations/access-log.md#reading-on-the-host). How to react:
[incident-response.md](../security-practices/incident-response.md).

## Limits

- R5 counts one failed confirmation once per requested action, so a single attempt with several actions can
  count more than once.
- R1 has a ceiling: the login accepts 5 attempts per address in 15 minutes and backend worker (2 by default), and
  attempts above that are refused before they can become `auth.login_failed`. A limit for R1 above 10 in 15 minutes
  would therefore never be reached.
- If the script fails (missing setting, message not delivered), `tombola-security-alerts-alert@` sends at most one message
  per hour. Undelivered numbers are sent by the next run. No message at all can also mean that the timer, the host
  or ntfy is down.
- The state is in `/var/lib/tombola-security-alerts/state.json`. It holds pseudonyms of the last hours. If the file is
  damaged, delete it; the next run starts at the current end of the files.

## Remove

```bash
sudo systemctl disable --now tombola-security-alerts.timer
sudo rm /etc/systemd/system/tombola-security-alerts.{service,timer} /etc/systemd/system/tombola-security-alerts-alert@.service
sudo rm -r /etc/tombola/security-alerts.env /var/lib/tombola-security-alerts
sudo systemctl daemon-reload
```

Tests: `python3 -m unittest App/scripts/ops/security_alerts_test.py`, also run by `pr-dev-checks.yml`.
