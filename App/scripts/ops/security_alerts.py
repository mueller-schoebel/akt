#!/usr/bin/env python3
"""Runs on the PRODUCTION HOST as root (tombola-security-alerts.timer, every 5 minutes): alert rules
over the day files of the security event log, sent to an ntfy topic.

A message holds the rule and a number only, never an address, pseudonym, account, organization or host
name, because it leaves the host. Each rule sends at most one message per hour; events in between are
counted in the next one. The script only reports, it blocks nobody.

The first run only remembers how far the files are written. Later runs read what was added since, so late
lines and lines around midnight count too. If the events cannot be read or the collector does not run,
that is reported like a rule.

Settings (environment, see Docs/documentation/ops/security/monitoring/security-alerts.md):
  SECURITY_ALERT_R1, _R2, _R5   required, <events>/<minutes>; deliberately no defaults in this repository
  NTFY_URL                      topic URL; without it the messages only go to stdout, i.e. the journal
  SECURITY_EVENTS_DIR, STATE_DIRECTORY, SECURITY_LOG_CONTAINER   paths and name, set for tests

The state is saved before the first message and after each one, so a crash neither loses nor repeats numbers.
Exits 1 if a setting is missing or a message cannot be delivered (sent again by the next run).
"""

from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

HOUR = 3600


@dataclass(frozen=True)
class Rule:
    """Every event in `every` counts; events in `grouped` count once one value of `key` reaches the limit."""

    id: str
    name: str
    priority: str
    every: frozenset[str] = frozenset()
    grouped: frozenset[str] = frozenset()
    key: str = ""
    environment: str = ""  # only events of this environment
    limit: str = ""  # id of the rule whose limit applies, if not its own


RULES = (
    Rule("R1", "Failed logins from one address", "default", grouped=frozenset({"auth.login_failed"}), key="client_ip_hmac"),
    Rule(
        "R1-customer",
        "Failed customer logins and claims from one address",
        "default",
        grouped=frozenset({"customer_auth.login_failed", "customer_claim.failed"}),
        key="client_ip_hmac",
        limit="R1",
    ),
    Rule("R2", "Failed logins in one organization", "high", grouped=frozenset({"auth.login_failed"}), key="org_slug"),
    Rule("R3", "Reused refresh tokens", "high", every=frozenset({"jwt.refresh_reuse"})),
    Rule("R4", "Privileged admin actions", "low", every=frozenset({"audit.admin_privileged_action"})),
    Rule(
        "R5",
        "Failed password confirmations of an admin",
        "high",
        every=frozenset({"audit.reauth_rate_limited"}),
        grouped=frozenset({"audit.admin_reauth_failed"}),
        key="actor_id",
    ),
    # The audit broker exists only in the test environment, so a message means that production has it enabled.
    Rule("R6", "Refused audit access", "default", every=frozenset({"audit.access_denied", "audit.broker_lockout"})),
    Rule("R7", "Trusted proxies not set", "high", every=frozenset({"config.trusted_proxies_unset"}), environment="production"),
    Rule("Log-full", "Log file full, events may be missing", "high", every=frozenset({"audit.log_file_full"})),
)
# Not a rule about events: the source itself. Counts the runs with a problem.
SOURCE = Rule("Source", "Security events not readable or collector stopped", "high")


def read_limits() -> dict[str, tuple[int, int]]:
    """Return rule id -> (events, seconds) for the rules with a limit."""
    limits = {}
    for rule in RULES:
        if rule.grouped and not rule.limit:
            name = f"SECURITY_ALERT_{rule.id}"
            match = re.fullmatch(r"([1-9]\d{0,5})/([1-9]\d{0,3})", os.environ.get(name, ""))
            if not match:
                sys.exit(f"❌ {name} must be set as <events>/<minutes>.")
            limits[rule.id] = (int(match[1]), int(match[2]) * 60)
    return {rule.id: limits[rule.limit or rule.id] for rule in RULES if rule.grouped}


def read_new_events(directory: Path, offsets: dict[str, int], first_run: bool) -> tuple[list[dict], list[str]]:
    """Return the events added since the last run, and what could not be read. Updates `offsets`."""
    events: list[dict] = []
    problems: list[str] = []
    try:
        files = sorted(path for path in directory.iterdir() if re.fullmatch(r"security-[\d-]+\.jsonl", path.name))
    except OSError as error:
        return [], [f"directory not readable ({type(error).__name__})"]
    for name in set(offsets) - {path.name for path in files}:
        del offsets[name]  # deleted after its retention time
    for path in files:
        try:
            with path.open("rb") as file:
                size = file.seek(0, os.SEEK_END)
                start = size if first_run else offsets.get(path.name, 0)
                file.seek(start if start <= size else 0)
                position = file.tell()
                for line in file:
                    if not line.endswith(b"\n"):
                        break  # still being written
                    position += len(line)
                    try:
                        event = json.loads(line)
                        event["at"] = datetime.strptime(event["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
                        events.append(event)
                    except (ValueError, KeyError, TypeError):
                        problems.append(f"invalid line in {path.name}")
                offsets[path.name] = position
        except OSError as error:
            problems.append(f"{path.name} not readable ({type(error).__name__})")
    return events, problems


def collector_runs(container: str) -> bool:
    """Tell whether the collector runs; asks twice, because the monthly key change restarts it."""
    for attempt in range(2):
        if attempt:
            time.sleep(float(os.environ.get("SECURITY_ALERT_RETRY_SECONDS", "15")))
        try:
            result = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Status}}", container], capture_output=True, text=True, timeout=30, check=False
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.stdout.strip() == "running":
            return True
    return False


def count(rule: Rule, events: list[dict], recent: list[list], limit: tuple[int, int] | None, now: float) -> tuple[int, list[list]]:
    """Return how many events count for the rule, and the recent [time, group, counted] entries for the next run.

    An event counts if it is one of at least `threshold` events of its group within the window. Entries that were
    counted before only help to reach the threshold, so an attack that goes on is counted to its last event.
    """
    if rule.environment:
        events = [event for event in events if event.get("environment") == rule.environment]
    total = sum(event.get("event") in rule.every for event in events)
    if limit is None:
        return total, []
    threshold, window = limit
    groups: dict[str, list[list]] = {}
    for at, group, counted in recent:
        groups.setdefault(group, []).append([at, counted])
    for event in events:
        # Without an address there is no "one address"; for the other keys "none" is a group of its own.
        if event.get("event") in rule.grouped and (rule.key != "client_ip_hmac" or event.get(rule.key)):
            groups.setdefault(str(event.get(rule.key)), []).append([event["at"], False])
    recent = []
    for group, entries in groups.items():
        entries.sort()
        over: set[int] = set()
        for last in range(threshold - 1, len(entries)):
            first = last - threshold + 1
            if entries[last][0] - entries[first][0] <= window:
                over.update(range(first, last + 1))
        total += sum(not entries[index][1] for index in over)
        for index in over:
            entries[index][1] = True
        # An hour more than the window, for lines that the collector writes late. Of the counted entries the
        # newest are enough to recognize the next event, which keeps the state small in a flood.
        entries = [entry for entry in entries if entry[0] > now - window - HOUR]
        counted = [entry for entry in entries if entry[1]][-threshold:]
        recent += [[at, group, flag] for at, flag in [entry for entry in entries if not entry[1]] + counted]
    return total, recent


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Treat a redirect as an error: the message would get lost or reach another server."""

    def redirect_request(self, *_args, **_kwargs):
        """Follow nothing; urllib then raises HTTPError."""
        return None


def send(rule: Rule, number: int) -> bool:
    """Send one message; returns whether it was delivered (2xx)."""
    text = f"{rule.id} {rule.name}: {number}"
    print(text)
    url = os.environ.get("NTFY_URL", "")
    if not url:
        return True
    reason = ""
    try:
        request = urllib.request.Request(url, data=text.encode(), headers={"Title": "tombola security", "Priority": rule.priority})
        with urllib.request.build_opener(NoRedirect).open(request, timeout=10) as response:
            if 200 <= (response.status or 0) < 300:
                return True
            reason = f"status {response.status}"
    except urllib.error.HTTPError as error:
        reason = f"status {error.code}"
    except (OSError, ValueError, http.client.HTTPException) as error:
        reason = type(error).__name__  # never the text: it can name the URL, which is a secret
    print(f"❌ {rule.id} could not be sent ({reason}).", file=sys.stderr)
    return False


def save(state_file: Path, state: dict) -> None:
    """Replace the state file in one step."""
    temporary = state_file.with_suffix(".tmp")
    temporary.write_text(json.dumps(state))
    temporary.replace(state_file)


def main() -> int:
    """Read new events, update the state and send what is due."""
    limits = read_limits()
    state_file = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/tombola-security-alerts")) / "state.json"
    first_run = not state_file.exists()
    state = {"offsets": {}, "rules": {}} if first_run else json.loads(state_file.read_text())
    now = time.time()

    directory = Path(os.environ.get("SECURITY_EVENTS_DIR", "/var/lib/tombola/security-events"))
    events, problems = read_new_events(directory, state["offsets"], first_run)
    if first_run and problems:
        # Without a starting point the next run would count every event of the last months.
        sys.exit(f"❌ First run: {directory}: {problems[0]}.")
    if not collector_runs(os.environ.get("SECURITY_LOG_CONTAINER", "advent-vector")):
        problems.append("collector does not run")
    for problem in sorted(set(problems)):
        print(f"WARNING: {problem}", file=sys.stderr)

    rules = (*RULES, SOURCE)
    for rule in rules:
        own = state["rules"].setdefault(rule.id, {"pending": 0, "recent": [], "sent": 0})
        if rule is SOURCE:
            number = int(bool(problems))
        else:
            number, own["recent"] = count(rule, events, own["recent"], limits.get(rule.id), now)
        own["pending"] += number
    save(state_file, state)

    delivered = True
    for rule in rules:
        own = state["rules"][rule.id]
        # abs(): a clock that was set back must not silence the rule.
        if own["pending"] and abs(now - own["sent"]) >= HOUR:
            if send(rule, own["pending"]):
                own.update(pending=0, sent=now)
                save(state_file, state)
            else:
                delivered = False
    return 0 if delivered else 1


if __name__ == "__main__":
    sys.exit(main())
