#!/usr/bin/env python3
"""Watchdog for the scheduled audits (Issue #932).

Reads the heartbeat register ``.github/audit-register.yml`` (names, workflow files or PR branch
rules, expected maximum age; never secrets) and decides per audit:

* ``ok``       the latest heartbeat is not older than ``max_age_days`` and is green,
* ``overdue``  there is no heartbeat, or the latest one is older than ``max_age_days``,
* ``red``      the latest heartbeat failed; jobs that never started (no steps, billing or
               spending-limit annotation of the hosted runners) are named in the reason,
* ``unknown``  the GitHub API could not be read or did not answer as expected. Never ok.

Heartbeat of a workflow: the newest completed run of the ``schedule`` event on the default
branch. A re-run is judged by its first attempt (conclusion and start time). A re-run never clears a
red scheduled run; only the next green scheduled run does. Manual runs never count; the
newest manual run is only shown as extra information. The age is measured from the start of
that run; the limit is inclusive.

Heartbeat of a branch audit (the tech-debt routine): the newest pull request against ``dev``
from the head branch matching ``head_glob`` of the same repository (no forks), written by the
register's ``author``, optionally with a title matching ``title_regex``. Closed-unmerged PRs do
not count. Read window: at most ``PR_MAX_PAGES`` pages, stopping at the age limit.

Issues: one per audit, identified by the hidden marker ``<!-- audit-watchdog:<name> -->`` in the
body and the author ``github-actions[bot]``. A problem opens an issue (never for ``unknown``),
comments only on a change of state or reason or once a week, and the issue is closed when the
audit is ok again. Duplicates are closed. A failed issue change does not stop the others; all
errors are reported at the end.

Commands:

* ``validate [--register PATH] [--repo-root PATH]``: parse and check the register and the
  workflow files it names (no network). Exit 0 when valid, 2 when not.
* ``watch --repo OWNER/REPO [--register PATH] [--repo-root PATH] [--dry-run]``: decide per audit
  and change the issues. ``--dry-run`` prints verdicts and planned actions only.

Stdlib only. GitHub is read and written through the ``gh`` CLI (GH_TOKEN from the environment).
"""

from __future__ import annotations

import argparse
import dataclasses
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_REGISTER = ".github/audit-register.yml"
WORKFLOW_DIR = ".github/workflows"
DEFAULT_BRANCH = "main"
PR_BASE = "dev"
HEARTBEAT_EVENT = "schedule"
MANUAL_EVENT = "workflow_dispatch"
RUN_WINDOW = 20
PR_PAGE_SIZE = 100
PR_MAX_PAGES = 5
ISSUE_TITLE_PREFIX = "Audit überfällig: "
ISSUE_LABEL = "bug"
BOT_LOGIN = "github-actions[bot]"
REPORT_INTERVAL_DAYS = 7

OK = "ok"
OVERDUE = "overdue"
RED = "red"
UNKNOWN = "unknown"
STATE_TEXT = {OVERDUE: "überfällig", RED: "rot", UNKNOWN: "nicht prüfbar"}

NOT_STARTED_MARKERS = ("spending limit", "payments have failed")
MAX_NAMED_JOBS = 3

MARKER_FMT = "<!-- audit-watchdog:{name} -->"
MARKER_RE = re.compile(r"<!-- audit-watchdog:([a-z0-9][a-z0-9-]*) -->")
STATE_FMT = "<!-- audit-watchdog-state: state={state} reason={digest} reported={day} -->"
STATE_RE = re.compile(
    r"<!-- audit-watchdog-state: state=([a-z]+) reason=([0-9a-f]{12}) reported=(\d{4}-\d{2}-\d{2}) -->"
)

SOURCES = frozenset({"workflow", "branch"})
FIELDS_BY_SOURCE = {
    "workflow": frozenset({"name", "source", "max_age_days", "workflow", "gate_max_age_days"}),
    "branch": frozenset({"name", "source", "max_age_days", "head_glob", "author", "title_regex"}),
}
REQUIRED_BY_SOURCE = {
    "workflow": ("name", "source", "max_age_days", "workflow"),
    "branch": ("name", "source", "max_age_days", "head_glob", "author"),
}
REGISTER_KEYS = frozenset().union(*FIELDS_BY_SOURCE.values())
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
AUTHOR_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
WORKFLOW_FILE_RE = re.compile(r"[A-Za-z0-9_.-]+\.ya?ml")
MAX_AGE_RE = re.compile(r"[1-9][0-9]{0,2}")
ITEM_RE = re.compile(r"^  - ([a-z_]+):(.*)$")
FIELD_RE = re.compile(r"^    ([a-z_]+):(.*)$")
SCHEDULE_RE = re.compile(r"^  schedule:\s*$", re.MULTILINE)


class GhError(RuntimeError):
    """A gh call failed. The message is the first line of its stderr."""


class RegisterError(ValueError):
    """The register cannot be read or does not pass validation."""


@dataclass(frozen=True)
class Verdict:
    """The state of one audit at one point in time."""

    name: str
    state: str
    reason: str
    url: str | None = None


@dataclass(frozen=True)
class Action:
    """One issue change: create, comment, edit (body) or close."""

    kind: str
    title: str
    body: str = ""
    number: int | None = None


@dataclass
class WatchResult:
    verdicts: list[Verdict]
    actions: list[Action]
    errors: list[str]


# --- register -------------------------------------------------------------------------------


def _value(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_register(text: str) -> list[dict[str, str]]:
    """Parse the documented YAML subset: ``audits:`` with ``  - key: value`` items."""
    entries: list[dict[str, str]] = []
    seen_root = False
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line == "audits:":
            seen_root = True
            continue
        item = ITEM_RE.match(line)
        field = FIELD_RE.match(line)
        if item:
            entries.append({})
        elif not (field and entries):
            raise RegisterError(f"line {number}: not understood: {line!r}")
        match = item or field
        assert match is not None  # narrowed by the branches above
        key = match.group(1)
        if key in entries[-1]:
            raise RegisterError(f"line {number}: duplicate field {key!r}")
        entries[-1][key] = _value(match.group(2))
    if not seen_root:
        raise RegisterError("missing top-level 'audits:' key")
    return entries


def _days_value(label: str, key: str, raw: str, problems: list[str]) -> int:
    if not MAX_AGE_RE.fullmatch(raw) or not 1 <= int(raw) <= 60:
        problems.append(f"{label}: {key} must be an integer from 1 to 60, got {raw!r}")
        return 0
    return int(raw)


def validate_entries(entries: list[dict[str, str]], repo_root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Return (audits with typed fields, problems). Problems are empty when the register is valid."""
    problems: list[str] = []
    audits: list[dict[str, Any]] = []
    names: set[str] = set()
    if not entries:
        problems.append("no audits listed")
    for index, entry in enumerate(entries, start=1):
        label = entry.get("name") or f"entry {index}"
        unknown = sorted(set(entry) - REGISTER_KEYS)
        if unknown:
            problems.append(f"{label}: unknown field(s) {unknown}")
        name = entry.get("name", "")
        if not NAME_RE.fullmatch(name):
            problems.append(f"{label}: name must match [a-z0-9][a-z0-9-]*")
        elif name in names:
            problems.append(f"{label}: duplicate name")
        names.add(name)
        source = entry.get("source", "")
        if source not in SOURCES:
            problems.append(f"{label}: source must be 'workflow' or 'branch', got {source!r}")
            continue
        for key in sorted((set(entry) & REGISTER_KEYS) - FIELDS_BY_SOURCE[source]):
            problems.append(f"{label}: field {key!r} does not belong to source {source!r}")
        for key in REQUIRED_BY_SOURCE[source]:
            if not entry.get(key):
                problems.append(f"{label}: missing field {key!r}")
        audit: dict[str, Any] = {
            "name": name,
            "source": source,
            "max_age_days": _days_value(label, "max_age_days", entry.get("max_age_days", ""), problems),
        }
        if source == "workflow":
            workflow = entry.get("workflow", "")
            path = repo_root / WORKFLOW_DIR / workflow
            if not WORKFLOW_FILE_RE.fullmatch(workflow) or not path.is_file():
                problems.append(f"{label}: workflow file {workflow!r} not found in {WORKFLOW_DIR}")
            elif not SCHEDULE_RE.search(path.read_text(encoding="utf-8")):
                problems.append(f"{label}: workflow {workflow!r} has no schedule trigger")
            gate = entry.get("gate_max_age_days", "")
            audit["workflow"] = workflow
            audit["gate_max_age_days"] = (
                _days_value(label, "gate_max_age_days", gate, problems) if gate else audit["max_age_days"]
            )
        else:
            glob = entry.get("head_glob", "")
            if glob and any(ch.isspace() for ch in glob):
                problems.append(f"{label}: head_glob must not contain spaces")
            author = entry.get("author", "")
            if author and not AUTHOR_RE.fullmatch(author):
                problems.append(f"{label}: author must be a GitHub login, got {author!r}")
            title_regex = entry.get("title_regex", "")
            if title_regex:
                try:
                    re.compile(title_regex)
                except re.error as exc:
                    problems.append(f"{label}: title_regex does not compile: {exc}")
            audit.update(head_glob=glob, author=author, title_regex=title_regex)
        audits.append(audit)
    return audits, problems


def load_audits(register_path: Path, repo_root: Path) -> list[dict[str, Any]]:
    """Read and validate the register; raise RegisterError with every problem."""
    entries = parse_register(register_path.read_text(encoding="utf-8"))
    audits, problems = validate_entries(entries, repo_root)
    if problems:
        raise RegisterError("; ".join(problems))
    return audits


# --- decisions (pure; fed with normalized run and PR data) ----------------------------------


def parse_ts(value: str) -> datetime:
    """Parse a GitHub timestamp such as 2026-11-30T15:37:27Z."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _days(delta: timedelta) -> str:
    return f"{delta.total_seconds() / 86400:.1f}"


def run_start(run: dict[str, Any]) -> datetime:
    """Age reference of a run: the start of its attempt."""
    return parse_ts(run["started_at"])


def heartbeat_runs(runs: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Completed scheduled runs on the default branch.

    A run that was re-run is already judged by its first attempt (see GitHubSource.workflow_runs),
    so its conclusion and start time here are those of attempt 1.
    """
    return [
        run
        for run in runs
        if run["event"] == HEARTBEAT_EVENT and run["branch"] == DEFAULT_BRANCH and run["status"] == "completed"
    ]


def latest_heartbeat(runs: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """The newest heartbeat run, or None."""
    candidates = heartbeat_runs(runs)
    return max(candidates, key=run_start) if candidates else None


def manual_note(manual_runs: Iterable[dict[str, Any]]) -> str:
    """Extra information only: manual runs never count as a heartbeat."""
    manual = [
        run
        for run in manual_runs
        if run["event"] == MANUAL_EVENT and run["branch"] == DEFAULT_BRANCH and run["status"] == "completed"
    ]
    if not manual:
        return ""
    latest = max(manual, key=run_start)
    return (
        f" Manuelle Läufe zählen nicht; letzter manueller Lauf: "
        f"{latest['conclusion'] or 'ohne Ergebnis'} am {run_start(latest):%Y-%m-%d}."
    )


def red_reason(run: dict[str, Any]) -> str:
    """Why a completed heartbeat run is not green."""
    conclusion = run.get("conclusion") or "ohne Ergebnis"
    stuck = [job for job in run.get("jobs") or [] if job["conclusion"] == "failure" and job["steps"] == 0]
    if not stuck:
        return f"letzter Lauf: {conclusion}"
    names = ", ".join(job["name"] for job in stuck[:MAX_NAMED_JOBS])
    if len(stuck) > MAX_NAMED_JOBS:
        names += f" und {len(stuck) - MAX_NAMED_JOBS} weitere"
    notes = " ".join(message.lower() for job in stuck for message in job["annotations"])
    if any(marker in notes for marker in NOT_STARTED_MARKERS):
        cause = "Abrechnung oder Ausgabenlimit der gehosteten Runner (GitHub-Annotation)"
    else:
        cause = "keine Ursache in den Annotationen"
    return f"Jobs nie gestartet (keine Schritte): {names}. Ursache: {cause}"


def rerun_note(run: dict[str, Any]) -> str:
    """Extra information about a re-run. It never decides the verdict; the first attempt does."""
    if run.get("attempts", 1) <= 1:
        return ""
    return (
        f" Re-run (Versuch {run['attempts']}): {run.get('rerun_conclusion') or 'ohne Ergebnis'}."
        " Ein Re-run ersetzt den Erstversuch nicht."
    )


def decide_workflow(audit: dict[str, Any], runs: list[dict[str, Any]], now: datetime, max_age_days: int) -> Verdict:
    """Verdict of one workflow audit from its run list (normalized, see GitHubSource)."""
    name = audit["name"]
    run = latest_heartbeat(runs)
    if run is None:
        return Verdict(name, OVERDUE, f"kein geplanter Lauf auf {DEFAULT_BRANCH} gefunden")
    age = now - run_start(run)
    if age > timedelta(days=max_age_days):
        last = "" if run["conclusion"] == "success" else f"; der letzte Lauf war {run['conclusion'] or 'ohne Ergebnis'}"
        return Verdict(
            name,
            OVERDUE,
            f"letzter geplanter Lauf vor {_days(age)} Tagen, erlaubt sind {max_age_days}{last}",
            run["url"],
        )
    if run["conclusion"] == "success":
        reason = f"letzter geplanter Lauf vor {_days(age)} Tagen: success.{rerun_note(run)}"
        return Verdict(name, OK, reason.rstrip(), run["url"])
    return Verdict(name, RED, red_reason(run) + rerun_note(run), run["url"])


def is_branch_heartbeat(audit: dict[str, Any], pr: dict[str, Any], repo: str) -> bool:
    """A PR that counts for a branch audit: same repository (no fork), dev, author, glob, title."""
    if pr["head_repo"] != repo or pr["base_ref"] != PR_BASE:
        return False
    if not fnmatch.fnmatchcase(pr["head_ref"], audit["head_glob"]):
        return False
    if pr["author"].lower() != audit["author"].lower():
        return False
    if audit.get("title_regex") and not re.search(audit["title_regex"], pr["title"]):
        return False
    return not (pr["state"] == "closed" and not pr["merged"])


def decide_branch(audit: dict[str, Any], pulls: list[dict[str, Any]], now: datetime, repo: str) -> Verdict:
    """Verdict of a branch audit: the newest PR that is a heartbeat for it."""
    name = audit["name"]
    matching = [pr for pr in pulls if is_branch_heartbeat(audit, pr, repo)]
    if not matching:
        return Verdict(
            name,
            OVERDUE,
            f"kein PR von {audit['author']} aus {repo} gegen {PR_BASE} mit Branch '{audit['head_glob']}' gefunden",
        )
    pr = max(matching, key=lambda item: parse_ts(item["created_at"]))
    age = now - parse_ts(pr["created_at"])
    if age > timedelta(days=audit["max_age_days"]):
        return Verdict(
            name,
            OVERDUE,
            f"letzter PR #{pr['number']} vor {_days(age)} Tagen, erlaubt sind {audit['max_age_days']}",
            pr["url"],
        )
    return Verdict(name, OK, f"letzter PR #{pr['number']} vor {_days(age)} Tagen", pr["url"])


def _verdict_for(audit: dict[str, Any], now: datetime, source: GitHubSource, gate: bool) -> Verdict:
    if audit["source"] == "branch":
        pulls = source.pull_requests(since=now - timedelta(days=audit["max_age_days"]))
        return decide_branch(audit, pulls, now, source.repo)
    runs = source.workflow_runs(audit["workflow"])
    run = latest_heartbeat(runs)
    if run is not None and run["conclusion"] != "success" and run["jobs"] is None:
        run["jobs"] = source.run_jobs_or_none(run["id"], run.get("job_attempt"))
    max_days = audit["gate_max_age_days"] if gate else audit["max_age_days"]
    verdict = decide_workflow(audit, runs, now, max_days)
    if verdict.state != OK and not gate:
        try:
            extra = manual_note(source.workflow_runs(audit["workflow"], event=MANUAL_EVENT, per_page=5))
        except GhError:
            extra = ""
        verdict = dataclasses.replace(verdict, reason=verdict.reason + extra)
    return verdict


def collect_verdicts(
    audits: list[dict[str, Any]], now: datetime, source: GitHubSource, gate: bool = False
) -> list[Verdict]:
    """Read GitHub for every audit. Any read or parse failure yields 'unknown' for that audit, never ok."""
    verdicts: list[Verdict] = []
    for audit in audits:
        try:
            verdicts.append(_verdict_for(audit, now, source, gate))
        except Exception as exc:  # one broken answer must not hide the other audits
            problem = f"{type(exc).__name__}: {exc}"
            verdicts.append(Verdict(audit["name"], UNKNOWN, f"GitHub-Abfrage fehlgeschlagen: {problem}"))
    return verdicts


# --- GitHub access (gh CLI) -----------------------------------------------------------------


GH_TIMEOUT_SECONDS = 60


def _run_gh(args: list[str]) -> str:
    """Run gh; a timeout, a missing gh binary or a non-zero exit is a GhError (never a hang)."""
    try:
        proc = subprocess.run(
            ["gh", *args], capture_output=True, text=True, check=False, timeout=GH_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        raise GhError(f"gh {args[0]} timed out after {GH_TIMEOUT_SECONDS} s") from None
    except OSError as exc:
        raise GhError(f"gh not runnable: {exc.strerror or exc}") from None
    if proc.returncode != 0:
        first = (proc.stderr.strip().splitlines() or [f"gh exit {proc.returncode}"])[0]
        raise GhError(first)
    return proc.stdout


def json_values(text: str) -> list[Any]:
    """Every JSON value in a text, one after the other. Compact or pretty-printed; broken text raises ValueError."""
    decoder = json.JSONDecoder()
    values: list[Any] = []
    index = 0
    while True:
        while index < len(text) and text[index].isspace():
            index += 1
        if index == len(text):
            return values
        value, index = decoder.raw_decode(text, index)
        values.append(value)


def _gh_json(path: str) -> Any:
    return json.loads(_run_gh(["api", path]))


def _normalize_run(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": run["id"],
        "event": run["event"],
        "branch": run.get("head_branch"),
        "status": run["status"],
        "conclusion": run.get("conclusion"),
        "attempts": run.get("run_attempt") or 1,
        "started_at": run.get("run_started_at") or run["created_at"],
        "url": run["html_url"],
        "jobs": None,
        "job_attempt": None,
        "rerun_conclusion": None,
    }


def _normalize_pr(pr: dict[str, Any]) -> dict[str, Any]:
    head_repo = (pr.get("head") or {}).get("repo") or {}
    return {
        "number": pr["number"],
        "head_ref": pr["head"]["ref"],
        "head_repo": head_repo.get("full_name"),
        "base_ref": pr["base"]["ref"],
        "author": (pr.get("user") or {}).get("login") or "",
        "title": pr.get("title") or "",
        "state": pr["state"],
        "merged": bool(pr.get("merged_at")),
        "created_at": pr["created_at"],
        "url": pr["html_url"],
    }


class GitHubSource:
    """Reads runs, jobs, annotations and PRs of one repository via the gh CLI."""

    def __init__(self, repo: str, get_json: Callable[[str], Any] = _gh_json) -> None:
        self.repo = repo
        self._get = get_json

    def workflow_runs(
        self, workflow: str, event: str = HEARTBEAT_EVENT, per_page: int = RUN_WINDOW
    ) -> list[dict[str, Any]]:
        """Recent completed runs of one event on the default branch, filtered by the server.

        Filtering on the server keeps a page full of push or pull_request runs from hiding the
        scheduled run. A 404 (workflow not on main yet) is an empty list.
        """
        path = (
            f"repos/{self.repo}/actions/workflows/{workflow}/runs"
            f"?branch={DEFAULT_BRANCH}&event={event}&status=completed&per_page={per_page}"
        )
        try:
            data = self._get(path)
        except GhError as exc:
            if "HTTP 404" in str(exc):
                return []
            raise
        runs = [_normalize_run(run) for run in data["workflow_runs"]]
        for run in runs:
            if run["attempts"] > 1:
                self._judge_first_attempt(run)
        return runs

    def _judge_first_attempt(self, run: dict[str, Any]) -> None:
        """Judge a re-run by its first attempt: its conclusion, start time and jobs decide.

        The re-run's own result is kept for information only. A red first attempt therefore stays
        red after a green re-run. An unreadable first attempt raises GhError, so the audit becomes
        'unknown' and is never ok.
        """
        first = self._get(f"repos/{self.repo}/actions/runs/{run['id']}/attempts/1")
        run["rerun_conclusion"] = run["conclusion"]
        run["conclusion"] = first.get("conclusion")
        run["started_at"] = first["run_started_at"]
        run["job_attempt"] = 1

    def run_jobs(self, run_id: int, attempt: int | None = None) -> list[dict[str, Any]]:
        """Jobs of one run (of one attempt when given). Annotations only for jobs without steps (best effort)."""
        scope = f"/attempts/{attempt}" if attempt else ""
        data = self._get(f"repos/{self.repo}/actions/runs/{run_id}{scope}/jobs?per_page=100")
        jobs = []
        for job in data["jobs"]:
            steps = len(job.get("steps") or [])
            notes: list[str] = []
            if steps == 0 and job.get("conclusion") == "failure":
                try:
                    found = self._get(f"repos/{self.repo}/check-runs/{job['id']}/annotations")
                    notes = [a.get("message", "") for a in found]
                except GhError:
                    notes = []  # missing checks:read must not hide the red state
            jobs.append(
                {"name": job["name"], "conclusion": job.get("conclusion"), "steps": steps, "annotations": notes}
            )
        return jobs

    def run_jobs_or_none(self, run_id: int, attempt: int | None = None) -> list[dict[str, Any]] | None:
        """Jobs of a run, or None when they cannot be read (the run stays red without them)."""
        try:
            return self.run_jobs(run_id, attempt)
        except GhError:
            return None

    def pull_requests(self, since: datetime) -> list[dict[str, Any]]:
        """Pull requests against dev, newest first, read page by page until ``since``."""
        out: list[dict[str, Any]] = []
        for page in range(1, PR_MAX_PAGES + 1):
            data = self._get(
                f"repos/{self.repo}/pulls?state=all&base={PR_BASE}&sort=created&direction=desc"
                f"&per_page={PR_PAGE_SIZE}&page={page}"
            )
            for raw in data:
                pr = _normalize_pr(raw)
                if parse_ts(pr["created_at"]) < since:
                    return out
                out.append(pr)
            if len(data) < PR_PAGE_SIZE:
                break
        return out

    def open_issues(self) -> list[dict[str, Any]]:
        """All open issues (paginated), without pull requests.

        ``--jq '.[]'`` prints one issue per item; not ``--slurp``, which gh < 2.47 lacks (the timer host has 2.45).
        """
        path = f"repos/{self.repo}/issues?state=open&per_page=100"
        items = json_values(_run_gh(["api", "--paginate", "--jq", ".[]", path]))
        return [
            {
                "number": item["number"],
                "title": item["title"],
                "body": item.get("body") or "",
                "author": (item.get("user") or {}).get("login") or "",
            }
            for item in items
            if "pull_request" not in item
        ]


# --- issue plan and rendering ---------------------------------------------------------------


def code(text: str) -> str:
    """Wrap text in a code span: GitHub shows no @mention or link inside it."""
    return "`" + text.replace("`", "'").replace("\n", " ") + "`"


def _digest(reason: str) -> str:
    return hashlib.sha256(reason.encode("utf-8")).hexdigest()[:12]


def parse_state(body: str) -> tuple[str, str, date] | None:
    """(state, reason digest, reported day) from a managed issue body, or None."""
    match = STATE_RE.search(body or "")
    if not match:
        return None
    return match.group(1), match.group(2), date.fromisoformat(match.group(3))


def render_body(verdict: Verdict, now: datetime) -> str:
    lines = [
        MARKER_FMT.format(name=verdict.name),
        STATE_FMT.format(state=verdict.state, digest=_digest(verdict.reason), day=f"{now:%Y-%m-%d}"),
        "",
        f"Der geplante Audit **{verdict.name}** ist {STATE_TEXT.get(verdict.state, verdict.state)}.",
        "",
        f"- Befund: {code(verdict.reason)}",
    ]
    if verdict.url:
        lines.append(f"- Letzter Lauf oder PR: {verdict.url}")
    lines += [
        "",
        f"Stand: {now:%Y-%m-%d %H:%M} UTC. Quelle: `.github/audit-register.yml`.",
        "Kommentare kommen nur bei Zustandswechsel oder einmal pro Woche. Das Issue wird geschlossen, "
        "sobald der Audit wieder im Plan ist.",
    ]
    return "\n".join(lines)


def render_comment(verdict: Verdict, now: datetime) -> str:
    return (
        f"Stand {now:%Y-%m-%d %H:%M} UTC: {STATE_TEXT.get(verdict.state, verdict.state)}. "
        f"Befund: {code(verdict.reason)}"
    )


def render_recovered(verdict: Verdict, now: datetime) -> str:
    return (
        f"Der Audit **{verdict.name}** ist wieder im Plan: {code(verdict.reason)}.\n\n"
        f"Stand: {now:%Y-%m-%d %H:%M} UTC. Das Issue wird geschlossen."
    )


def plan_actions(verdicts: list[Verdict], issues: list[dict[str, Any]], now: datetime) -> list[Action]:
    """Issue changes per audit. Managed issues: bot author and the marker of the audit name."""
    managed: dict[str, list[dict[str, Any]]] = {}
    for issue in issues:
        marker = MARKER_RE.search(issue.get("body") or "")
        if marker and issue.get("author") == BOT_LOGIN:
            managed.setdefault(marker.group(1), []).append(issue)
    actions: list[Action] = []
    for verdict in verdicts:
        title = ISSUE_TITLE_PREFIX + verdict.name
        found = sorted(managed.get(verdict.name, []), key=lambda item: item["number"])
        primary = found[0] if found else None
        for duplicate in found[1:]:
            actions.append(Action("comment", title, f"Duplikat von #{primary['number']}.", duplicate["number"]))
            actions.append(Action("close", title, "", duplicate["number"]))
        if verdict.state == OK:
            if primary is not None:
                actions.append(Action("comment", title, render_recovered(verdict, now), primary["number"]))
                actions.append(Action("close", title, "", primary["number"]))
            continue
        if primary is None:
            if verdict.state != UNKNOWN:  # an unknown read never opens a new issue
                actions.append(Action("create", title, render_body(verdict, now)))
            continue
        previous = parse_state(primary.get("body", ""))
        changed = previous is None or previous[0] != verdict.state or previous[1] != _digest(verdict.reason)
        stale = previous is None or (now.date() - previous[2]).days >= REPORT_INTERVAL_DAYS
        if changed or stale:
            actions.append(Action("comment", title, render_comment(verdict, now), primary["number"]))
            actions.append(Action("edit", title, render_body(verdict, now), primary["number"]))
    return actions


def _apply_one(action: Action, repo: str, runner: Callable[[list[str]], str]) -> None:
    if action.kind == "create":
        runner(["issue", "create", "-R", repo, "--title", action.title, "--body", action.body, "--label", ISSUE_LABEL])
    elif action.kind == "comment":
        runner(["issue", "comment", str(action.number), "-R", repo, "--body", action.body])
    elif action.kind == "edit":
        runner(["issue", "edit", str(action.number), "-R", repo, "--body", action.body])
    elif action.kind == "close":
        runner(["issue", "close", str(action.number), "-R", repo, "--reason", "completed"])
    else:
        raise ValueError(f"unknown action {action.kind!r}")


def apply_actions(actions: list[Action], repo: str, runner: Callable[[list[str]], str] = _run_gh) -> list[str]:
    """Run every planned change. A failure does not stop the others; return the errors."""
    errors: list[str] = []
    for action in actions:
        try:
            _apply_one(action, repo, runner)
        except Exception as exc:
            target = f" #{action.number}" if action.number is not None else ""
            errors.append(f"{action.kind} {action.title}{target}: {type(exc).__name__}: {exc}")
    return errors


def run_watch(
    audits: list[dict[str, Any]],
    now: datetime,
    source: GitHubSource,
    apply: bool,
    runner: Callable[[list[str]], str] = _run_gh,
) -> WatchResult:
    """Decide per audit and, when ``apply`` is set, change the issues."""
    verdicts = collect_verdicts(audits, now, source)
    actions = plan_actions(verdicts, source.open_issues(), now)
    errors = apply_actions(actions, source.repo, runner) if apply else []
    return WatchResult(verdicts, actions, errors)


# --- CLI ------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    val = sub.add_parser("validate")
    val.add_argument("--register", default=DEFAULT_REGISTER)
    val.add_argument("--repo-root", default=".")
    watch = sub.add_parser("watch")
    watch.add_argument("--repo", required=True)
    watch.add_argument("--register", default=DEFAULT_REGISTER)
    watch.add_argument("--repo-root", default=".")
    watch.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        audits = load_audits(Path(args.register), Path(args.repo_root))
    except (OSError, RegisterError) as exc:
        print(f"::error::audit register: {exc}")
        return 2
    if args.cmd == "validate":
        print(f"Register ok: {len(audits)} audits.")
        return 0
    ref = os.environ.get("GITHUB_REF")
    if not args.dry_run and ref not in (None, f"refs/heads/{DEFAULT_BRANCH}"):
        print(f"::error::audit watchdog changes issues only from {DEFAULT_BRANCH} (GITHUB_REF is {ref}); use --dry-run")
        return 2

    try:
        result = run_watch(audits, datetime.now(timezone.utc), GitHubSource(args.repo), apply=not args.dry_run)
    except GhError as exc:
        print(f"::error::audit watchdog: {exc}")
        return 1
    for verdict in result.verdicts:
        print(f"{verdict.state:8} {verdict.name}: {verdict.reason}")
    for action in result.actions:
        suffix = f" (#{action.number})" if action.number is not None else ""
        print(f"plan: {action.kind} {action.title}{suffix}")
    for error in result.errors:
        print(f"::error::audit watchdog: {error}")
    if args.dry_run:
        print("Dry run: no issue was changed.")
        return 0
    return 1 if result.errors else 0


if __name__ == "__main__":
    sys.exit(main())
