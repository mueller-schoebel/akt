#!/usr/bin/env bash
# Runs on the PRODUCTION HOST as root (tombola-host-report.timer): daily summary of fail2ban bans and
# SSH logins of the last 24 hours, sent to an ntfy topic. Read-only.
#
# The report holds numbers and jail names only: never print IP addresses, user names or log lines here,
# because the message leaves the host. Details stay in the host's own logs.
#
# A source that cannot be read is reported as a WARNING (priority high), not as 0.
# Exits 1 if the message cannot be delivered (the unit's OnFailure= then raises the alert).
#
# Optional env: NTFY_URL (topic URL; without it the report only goes to stdout, i.e. the journal).
set -euo pipefail
export LC_ALL=C

since="$(($(date +%s) - 24 * 3600))"
report=""
warnings=""
line() { report+="$*"$'\n'; }
warn() { warnings+="WARNING: $*"$'\n'; }

# One line per ban since $since: the name of the jail. "Restore Ban" (after a restart) is not a new ban.
banned_jails() {
  local target
  target="$(fail2ban-client get logtarget | tail -n 1 | sed 's/^[^A-Za-z/]*//')" || return 1
  case "$target" in
    # Includes rotated files. fail2ban writes local time, which sorts as text.
    /*) zcat -f -- "$target"* | awk -v since="$(date -d "@$since" '+%F %T')" '($1 " " $2) >= since' ;;
    *) journalctl -q -o cat --since "@$since" -u fail2ban ;;
  esac | sed -n 's/.*\[\([^]]*\)\] Ban .*/\1/p'
}

if ! status="$(fail2ban-client status 2>/dev/null)"; then
  warn "fail2ban does not answer"
else
  read -r -a jails <<<"$(sed -n 's/.*Jail list:[[:space:]]*//p' <<<"$status" | tr ',' ' ')"
  [ "${#jails[@]}" -gt 0 ] || warn "fail2ban has no active jail"
  line "fail2ban: ${#jails[@]} active jails"
  log_ok=1
  bans="$(banned_jails 2>/dev/null)" || { log_ok=0; warn "fail2ban log not readable"; }
  for jail in "${jails[@]}"; do
    new="?"
    [ "$log_ok" -eq 0 ] || new="$(grep -cxF -- "$jail" <<<"$bans" || true)"
    now="$(fail2ban-client status "$jail" 2>/dev/null | sed -n 's/.*Currently banned:[[:space:]]*\([0-9]*\).*/\1/p')" || now=""
    [ -n "$now" ] || { now="?"; warn "no status for jail $jail"; }
    line "- $jail: $new bans, $now banned now"
  done
fi

# _UID=0: other local users can write entries under the name sshd. OpenSSH 9.8+ logs as sshd-session.
# The patterns are anchored, because user names in the messages are chosen by the client.
if ! sshd_log="$(journalctl -q -o cat --since "@$since" _UID=0 SYSLOG_IDENTIFIER=sshd SYSLOG_IDENTIFIER=sshd-session 2>/dev/null)"; then
  warn "sshd journal not readable"
elif [ -z "$sshd_log" ]; then
  warn "no sshd entries in the journal"
else
  read -r logins keys rejected unknown <<<"$(awk '
    /^Accepted / { logins++; if ($2 == "publickey") keys++ }
    /^(Connection (closed|reset) by|Disconnected from|Disconnecting) (authenticating|invalid) user / { rejected++ }
    /^(fatal: )?Timeout before authentication / { rejected++ }
    /^Invalid user / { unknown++ }
    END { print logins + 0, keys + 0, rejected + 0, unknown + 0 }' <<<"$sshd_log")"
  line "sshd: $logins logins ($keys with key, $((logins - keys)) other)"
  line "- $rejected rejected connections"
  line "- $unknown attempts with an unknown user name"
fi

priority=default
[ -z "$warnings" ] || priority=high
message="$warnings$report"
printf '%s' "$message"
[ -n "${NTFY_URL:-}" ] || exit 0
# Only 2xx counts as delivered: curl -f would accept a redirect.
curl -sS -m 10 -o /dev/null -w '%{http_code}' -H "Title: tombola host report (24 h)" -H "Priority: $priority" -d "${message%$'\n'}" "$NTFY_URL" | grep -q '^2' ||
  { echo "❌ The report could not be sent." >&2; exit 1; }
