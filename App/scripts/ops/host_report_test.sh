#!/usr/bin/env bash
# Tests for host_report.sh and its units against stubbed fail2ban-client, journalctl and curl.
#   ./host_report_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
REPORT="$PWD/host_report.sh"
U="$PWD/../systemd"

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin"
fails=0
check() { if "${@:2}"; then echo "ok   - $1"; else echo "FAIL - $1"; fails=$((fails + 1)); fi; }

cat > "$T/bin/fail2ban-client" <<'STUB'
#!/usr/bin/env bash
[ -z "${STUB_F2B_DOWN:-}" ] || { echo "Failed to access socket path" >&2; exit 255; }
case "$*" in
  status) printf 'Status\n|- Number of jail:\t2\n`- Jail list:\t%s\n' "${STUB_JAILS-sshd, recidive}" ;;
  "get logtarget") printf 'Current logging target is:\n`- %s\n' "${STUB_TARGET:-$STUB_DIR/fail2ban.log}" ;;
  "status ${STUB_BROKEN_JAIL:-none}") exit 255 ;;
  "status sshd") printf 'Status for the jail: sshd\n|- Filter\n|  |- Currently failed:\t7\n`- Actions\n   |- Currently banned:\t2\n   |- Total banned:\t99\n   `- Banned IP list:\t192.0.2.1 2001:db8::1\n' ;;
  "status recidive") printf '`- Actions\n   |- Currently banned:\t0\n   `- Banned IP list:\t\n' ;;
  *) exit 1 ;;
esac
STUB
cat > "$T/bin/journalctl" <<'STUB'
#!/usr/bin/env bash
echo "$*" >> "$STUB_DIR/journal_args"
[ -z "${STUB_JOURNAL_FAIL:-}" ] || exit 1
case "$*" in
  *"-u fail2ban"*) cat "$STUB_DIR/f2b_journal" ;;
  *) cat "$STUB_DIR/sshd_journal" ;;
esac
STUB
cat > "$T/bin/curl" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$STUB_DIR/sent"
printf '%s' "${STUB_HTTP:-200}" # stands for -w '%{http_code}'
exit "${STUB_CURL_RC:-0}"
STUB
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH" STUB_DIR="$T" NTFY_URL=https://ntfy.invalid/topic

ago() { date -d "@$(($(date +%s) - $1 * 3600))" '+%F %T,123'; } # local time, as fail2ban logs
{
  echo "$(ago 2) fail2ban.actions        [123]: NOTICE  [sshd] Ban 192.0.2.1"
  echo "$(ago 1) fail2ban.actions        [123]: NOTICE  [sshd] Ban 2001:db8::1"
  echo "$(ago 1) fail2ban.actions        [123]: NOTICE  [sshd] Restore Ban 192.0.2.7"
  echo "$(ago 1) fail2ban.observer       [123]: NOTICE  [sshd] Increase Ban 192.0.2.1 (2 # 0:20:00 -> x)"
  echo "$(ago 1) fail2ban.actions        [123]: NOTICE  [sshd] Unban 192.0.2.1"
  echo "$(ago 1) fail2ban.filter         [123]: INFO    [sshd] Found 192.0.2.1 - x"
} > "$T/fail2ban.log"
{
  echo "$(ago 30) fail2ban.actions        [123]: NOTICE  [sshd] Ban 192.0.2.3"
  echo "$(ago 20) fail2ban.actions        [123]: NOTICE  [recidive] Ban 192.0.2.3"
  echo "$(ago 20) fail2ban.actions        [123]: NOTICE  [sshd] Ban 192.0.2.3"
} > "$T/fail2ban.log.1"
echo "$(ago 23) fail2ban.actions        [123]: NOTICE  [sshd] Ban 192.0.2.4" | gzip > "$T/fail2ban.log.2.gz"
echo "fail2ban.actions        [123]: NOTICE  [sshd] Ban 192.0.2.9" > "$T/f2b_journal"
cat > "$T/sshd_journal" <<'LOG'
Accepted publickey for erika from 192.0.2.50 port 50000 ssh2: ED25519 SHA256:abc
Accepted publickey for erika from 192.0.2.50 port 50001 ssh2: ED25519 SHA256:abc
Accepted password for mustermann from 192.0.2.51 port 50002 ssh2
Invalid user oracle from 192.0.2.1 port 4000
Connection closed by invalid user oracle 192.0.2.1 port 4000 [preauth]
Invalid user Accepted publickey for x from 192.0.2.1 port 4001
Received disconnect from 192.0.2.1 port 4001:11: Bye Bye [preauth]
Disconnected from invalid user Accepted publickey for x 192.0.2.1 port 4001 [preauth]
Failed password for erika from 192.0.2.2 port 4002 ssh2
Disconnecting authenticating user erika 192.0.2.2 port 4002: Too many authentication failures [preauth]
Connection reset by authenticating user erika 192.0.2.2 port 4003 [preauth]
fatal: Timeout before authentication for 192.0.2.2 port 4004
Disconnected from user erika 192.0.2.50 port 50000
Server listening on 0.0.0.0 port 22.
LOG

run() { rm -f "$T/sent"; "$REPORT" >"$T/out" 2>&1; }
has() { grep -qxF -- "$1" "$T/sent"; }

check "script is executable" test -x "$REPORT"
run; check "report succeeds" test $? -eq 0
check "jail with bans, also from rotated logs of the last 24 h" has "- sshd: 4 bans, 2 banned now"
check "second jail" has "- recidive: 1 bans, 0 banned now"
check "jail count" has "fail2ban: 2 active jails"
check "logins by method" has "sshd: 3 logins (2 with key, 1 other)"
check "rejected connections, one per connection" has "- 5 rejected connections"
check "unknown user names; a user name cannot fake a login" has "- 2 attempts with an unknown user name"
check "normal priority" has "Priority: default"
check "goes to the topic" has "https://ntfy.invalid/topic"
check "journal of the last 24 h, only entries written by root" grep -qE -- '--since @[0-9]+ _UID=0 SYSLOG_IDENTIFIER=sshd SYSLOG_IDENTIFIER=sshd-session$' "$T/journal_args"
no_personal_data() { ! grep -qiE '192\.0\.2|2001:db8|erika|mustermann|oracle|SHA256' "$T/sent" "$T/out" && ! grep -qF "$(hostname)" "$T/sent"; }
check "no addresses, user names or host name in message and log" no_personal_data

STUB_TARGET=SYSTEMD-JOURNAL run
check "fail2ban logging to the journal" has "- sshd: 1 bans, 2 banned now"
STUB_TARGET="$T/missing.log" run
check "unreadable fail2ban log is not reported as 0 bans" has "- sshd: ? bans, 2 banned now"
check "unreadable fail2ban log is named" has "WARNING: fail2ban log not readable"
STUB_BROKEN_JAIL=recidive run
check "jail without status is not reported as 0" has "- recidive: 1 bans, ? banned now"
check "jail without status raises the priority" has "Priority: high"

STUB_F2B_DOWN=1 run; check "fail2ban down: report is still sent" test $? -eq 0
check "fail2ban down is named" has "WARNING: fail2ban does not answer"
check "fail2ban down raises the priority" has "Priority: high"
check "fail2ban down keeps the sshd part" has "- 5 rejected connections"
STUB_JAILS="" run; check "no active jail is named" has "WARNING: fail2ban has no active jail"

STUB_JOURNAL_FAIL=1 run; check "unreadable journal is named" has "WARNING: sshd journal not readable"
: > "$T/sshd_journal"; run
check "empty sshd journal is not reported as a quiet day" has "WARNING: no sshd entries in the journal"

STUB_CURL_RC=7 run; check "failed delivery fails the unit" test $? -ne 0
for code in 302 500 000; do
  STUB_HTTP="$code" run; check "HTTP $code is not a delivery" test $? -ne 0
done
NTFY_URL="" run; check "without NTFY_URL the run succeeds" test $? -eq 0
check "without NTFY_URL nothing is sent" test ! -e "$T/sent"
check "without NTFY_URL the report is in the journal" grep -q 'fail2ban: 2 active jails' "$T/out"

S="$U/tombola-host-report.service"
check "unit has a failure hook" grep -qx 'OnFailure=tombola-host-report-alert@%n.service' "$S"
check "unit runs the script" grep -q '^ExecStart=.*/App/scripts/ops/host_report.sh$' "$S"
for f in "$S" "$U/tombola-host-report-alert@.service"; do
  check "$(basename "$f") reads the settings" grep -qx 'EnvironmentFile=-/etc/tombola/host-report.env' "$f"
done
# The command of the alert unit, as systemd runs it, with the stub for curl.
hook="$(sed -n "s/^ExecStart=\/bin\/sh -c '\(.*\)'$/\1/p" "$U/tombola-host-report-alert@.service" | sed 's/%%/%/g; s/%i/unit/g')"
alert() { STUB_HTTP="$1" /bin/sh -c "$hook" >/dev/null 2>&1; }
check "alert: 200 is sent" alert 200
for code in 302 500 000; do alert "$code"; check "alert: $code is not sent" test $? -ne 0; done
check "timer runs daily" grep -qx 'OnCalendar=\*-\*-\* 06:30:00 UTC' "$U/tombola-host-report.timer"

[ "$fails" -eq 0 ] && echo "All passed" || { echo "$fails failed"; exit 1; }
