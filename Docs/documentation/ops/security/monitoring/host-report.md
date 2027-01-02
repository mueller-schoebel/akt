# Daily Host Report (fail2ban and sshd)

`App/scripts/ops/host_report.sh` runs daily at 06:30 UTC on the production host and sends the numbers of the
last 24 hours to an ntfy topic:

```text
fail2ban: 2 active jails
- sshd: 12 bans, 3 banned now
- recidive: 1 bans, 4 banned now
sshd: 4 logins (4 with key, 0 other)
- 250 rejected connections
- 180 attempts with an unknown user name
```

The message holds numbers and jail names only, no IP addresses, user names or host name, because it leaves
the host. Look up details on the host (see [Look into a report](#look-into-a-report)). The script changes
nothing and blocks nothing.

| Line | Source |
|---|---|
| bans | new bans in the fail2ban log, including rotated files; bans restored after a restart do not count |
| banned now | `fail2ban-client status <jail>` |
| logins | `Accepted …` messages of sshd; "other" means password or keyboard-interactive |
| rejected connections | connections that named a user but ended before a login, plus timeouts; scanners that send no user name do not count |
| unknown user name | `Invalid user …` messages of sshd; most of them are also rejected connections |

Lines starting with `WARNING` come first and raise the priority to `high`: fail2ban does not answer or has no
active jail, a log cannot be read, or sshd wrote nothing in 24 hours. A number that could not be read is
shown as `?`, not as 0.

If the script fails or cannot deliver the message, `tombola-host-report-alert@` logs it and tries to send an
alert. Only an HTTP 2xx answer counts as delivered, not a redirect. No message at all means that the timer, the host or ntfy is down.

## Install

The checkout must already contain the script. If it is not at the path in `ExecStart=`, adjust the unit.

```bash
cd /home/runner/AdventskalenderTombola/App/scripts/systemd
sudo install -m 644 tombola-host-report.service tombola-host-report.timer \
  tombola-host-report-alert@.service /etc/systemd/system/
sudo install -d -m 755 /etc/tombola
sudo touch /etc/tombola/host-report.env && sudo chmod 600 /etc/tombola/host-report.env
sudoedit /etc/tombola/host-report.env   # NTFY_URL=https://<ntfy host>/<topic>
sudo systemctl daemon-reload
sudo systemctl enable --now tombola-host-report.timer
```

Without `NTFY_URL` the report only goes to the journal.

Verify:

```bash
sudo systemctl start tombola-host-report.service   # must arrive as an ntfy message
journalctl -u tombola-host-report.service -n 20 --no-pager
sudo systemctl start 'tombola-host-report-alert@test.service'   # must arrive as an ntfy message
systemctl list-timers 'tombola-*'
```

## Related host settings

Which jails are active, and where fail2ban logs to:

```bash
sudo fail2ban-client status
sudo fail2ban-client get logtarget
```

Whether published container ports pass the firewall: Docker forwards them through its own rules, so `ufw`
rules for incoming traffic do not apply to them. Every port that the first command lists with `0.0.0.0` or
`[::]` is reachable no matter what the second one says:

```bash
sudo docker ps --format '{{.Names}}: {{.Ports}}'
sudo ufw status verbose
sudo iptables -S DOCKER-USER
```

## Look into a report

```bash
sudo fail2ban-client status sshd
sudo journalctl _UID=0 SYSLOG_IDENTIFIER=sshd SYSLOG_IDENTIFIER=sshd-session --since '24 hours ago' | grep Accepted
```

Logins you cannot explain: follow [incident-response.md](../security-practices/incident-response.md).

## Remove

```bash
sudo systemctl disable --now tombola-host-report.timer
sudo rm /etc/systemd/system/tombola-host-report.{service,timer} /etc/systemd/system/tombola-host-report-alert@.service
sudo rm /etc/tombola/host-report.env
sudo systemctl daemon-reload
```

Tests: `bash App/scripts/ops/host_report_test.sh`.
