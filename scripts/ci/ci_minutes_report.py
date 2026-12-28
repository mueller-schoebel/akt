"""CI minutes report (issue #946): GitHub-hosted Actions minutes of one month, per workflow and source.

Stdlib only, read-only (``gh api`` GET requests). Mirrors the measurement behind the CI minutes
budget (Docs/documentation/ops/devops/github-actions/pr-checks/ci-minutes-budget.md):

* every workflow run created in the month (UTC), all attempts (re-runs are billed too),
* per job: ``ceil((completed_at - started_at) / 60 s)``, i.e. rounded up per job like GitHub bills,
* skipped jobs, jobs without timestamps or with zero runtime count 0,
* jobs on a runner with the ``self-hosted`` label are excluded (they cost no hosted minutes),
* GitHub's own dynamic workflows (Dependabot Updates, Copilot review) are excluded: they do not
  count against the Actions quota.

Sources: ``dependabot`` (actor or head branch is Dependabot), ``release-pr`` (pull request from
``dev`` into ``main``, i.e. the release PR), ``feature-pr`` (any other pull request), ``nightly``
(workflow_dispatch by github-actions[bot], i.e. dispatched by nightly-full.yml), ``manual`` (other
workflow_dispatch), ``schedule``, ``push`` and ``other``.

API errors never abort the report: the affected run or listing is skipped and counted, the
report says how many failed, and the exit code is 1. The result is an estimate; GitHub's billing page stays authoritative.

Usage: ``python3 scripts/ci/ci_minutes_report.py --month 2026-11 [--repo owner/name] [--json]``
(``make ci-minutes MONTH=2026-11``).
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

DEFAULT_REPO = "MaxNize/AdventskalenderTombola"
FREE_QUOTA = 2000
GH_TIMEOUT_SECONDS = 60
PER_PAGE = 100
# Filtered run listings stop at 1,000 results, so the month is queried in windows of this many days.
WINDOW_DAYS = 7
SOURCES = ("dependabot", "release-pr", "feature-pr", "nightly", "manual", "schedule", "push", "other")
BOTS_DISPATCHING = {"github-actions[bot]"}
DEPENDABOT = "dependabot[bot]"

GetJson = Callable[[str], Any]


class GhError(Exception):
    """A gh call failed (exit code, timeout, missing binary or unparsable output)."""


def _gh_json(path: str) -> Any:
    try:
        proc = subprocess.run(
            ["gh", "api", path], capture_output=True, text=True, check=False, timeout=GH_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        raise GhError(f"gh api {path} timed out") from None
    except OSError as exc:
        raise GhError(f"gh not runnable: {exc.strerror or exc}") from None
    if proc.returncode != 0:
        raise GhError((proc.stderr.strip().splitlines() or [f"gh exit {proc.returncode}"])[0])
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise GhError(f"gh api {path}: no JSON ({exc})") from None


def month_windows(month: str) -> list[tuple[date, date]]:
    """Split ``YYYY-MM`` into inclusive date windows of at most WINDOW_DAYS days."""
    start = datetime.strptime(month, "%Y-%m").date()
    nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    windows = []
    cur = start
    while cur < nxt:
        end = min(cur + timedelta(days=WINDOW_DAYS - 1), nxt - timedelta(days=1))
        windows.append((cur, end))
        cur = end + timedelta(days=1)
    return windows


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def job_minutes(job: dict[str, Any]) -> int:
    """Billed minutes of one job: rounded up, 0 for skipped, self-hosted or zero-length jobs."""
    if job.get("conclusion") == "skipped":
        return 0
    if any(str(label).lower() == "self-hosted" for label in job.get("labels") or []):
        return 0
    start, end = _parse(job.get("started_at")), _parse(job.get("completed_at"))
    if start is None or end is None:
        return 0
    seconds = (end - start).total_seconds()
    return math.ceil(seconds / 60) if seconds > 0 else 0


def classify(run: dict[str, Any]) -> str:
    """Source bucket of a workflow run (see the module docstring)."""
    event = run.get("event")
    actor = (run.get("actor") or {}).get("login", "")
    branch = run.get("head_branch") or ""
    if actor == DEPENDABOT or branch.startswith("dependabot/"):
        return "dependabot"
    if event in ("pull_request", "pull_request_target"):
        return "release-pr" if _is_release_pr(run) else "feature-pr"
    if event == "workflow_dispatch":
        return "nightly" if actor in BOTS_DISPATCHING else "manual"
    if event in ("schedule", "push"):
        return event
    return "other"


def _get_with_retry(get_json: GetJson, path: str) -> Any:
    """One retry: GitHub answers the odd 502 on long listings."""
    try:
        return get_json(path)
    except GhError:
        return get_json(path)


def _is_release_pr(run: dict[str, Any]) -> bool:
    """A PR into main. The runs API often leaves ``pull_requests`` empty; then a same-repo ``dev``
    head branch counts (the dev -> main release PR; a fork's ``dev`` branch does not)."""
    prs = run.get("pull_requests") or []
    if prs:
        return any(((pr.get("base") or {}).get("ref")) == "main" for pr in prs)
    head_repo = (run.get("head_repository") or {}).get("full_name")
    repo = (run.get("repository") or {}).get("full_name")
    return run.get("head_branch") == "dev" and head_repo is not None and head_repo == repo


def _paged(get_json: GetJson, path: str, key: str) -> list[dict[str, Any]]:
    sep = "&" if "?" in path else "?"
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        data = _get_with_retry(get_json, f"{path}{sep}per_page={PER_PAGE}&page={page}")
        chunk = data.get(key) or []
        items.extend(chunk)
        if len(chunk) < PER_PAGE:
            return items
        page += 1


def collect(repo: str, month: str, get_json: GetJson = _gh_json) -> dict[str, Any]:
    """Minutes per workflow and source for ``month``; API errors are counted, never raised."""
    errors: list[str] = []
    minutes: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    runs_count: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    try:
        workflows = _paged(get_json, f"repos/{repo}/actions/workflows", "workflows")
    except GhError as exc:
        return {"month": month, "repo": repo, "minutes": {}, "runs": {}, "errors": [f"workflows: {exc}"]}
    for wf in workflows:
        if str(wf.get("path", "")).startswith("dynamic/"):
            continue  # Dependabot Updates / Copilot review: not billed against the Actions quota
        name = wf.get("name") or str(wf.get("id"))
        for start, end in month_windows(month):
            try:
                runs = _paged(
                    get_json,
                    f"repos/{repo}/actions/workflows/{wf['id']}/runs?created={start}..{end}",
                    "workflow_runs",
                )
            except GhError as exc:
                errors.append(f"{name} {start}..{end}: {exc}")
                continue
            for run in runs:
                source = classify(run)
                try:
                    jobs = _paged(get_json, f"repos/{repo}/actions/runs/{run['id']}/jobs?filter=all", "jobs")
                except GhError as exc:
                    errors.append(f"{name} run {run.get('id')}: {exc}")
                    continue
                runs_count[name][source] += 1
                minutes[name][source] += sum(job_minutes(job) for job in jobs)
    return {
        "month": month,
        "repo": repo,
        "minutes": {wf: dict(src) for wf, src in minutes.items()},
        "runs": {wf: dict(src) for wf, src in runs_count.items()},
        "errors": errors,
    }


def render(report: dict[str, Any]) -> str:
    """Markdown tables: per workflow x source, then per source, then the total against the quota."""
    minutes: dict[str, dict[str, int]] = report["minutes"]
    runs: dict[str, dict[str, int]] = report["runs"]
    used = [s for s in SOURCES if any(src.get(s) for src in minutes.values())]
    lines = [f"## Hosted CI minutes {report['month']} ({report['repo']})", ""]
    lines.append("| Workflow | Total | Runs | " + " | ".join(used) + " |")
    lines.append("|---|---:|---:|" + "---:|" * len(used))
    total = 0
    by_source: dict[str, int] = defaultdict(int)
    for wf in sorted(minutes, key=lambda w: -sum(minutes[w].values())):
        wf_total = sum(minutes[wf].values())
        total += wf_total
        for s in used:
            by_source[s] += minutes[wf].get(s, 0)
        cells = " | ".join(str(minutes[wf].get(s, 0)) for s in used)
        lines.append(f"| {wf} | {wf_total} | {sum(runs.get(wf, {}).values())} | {cells} |")
    lines += ["", "| Source | Minutes |", "|---|---:|"]
    lines += [f"| {s} | {by_source[s]} |" for s in used]
    lines += ["", f"**Total: {total} min** (free quota {FREE_QUOTA}; {'over' if total > FREE_QUOTA else 'within'})"]
    if report["errors"]:
        lines += ["", f"WARNING: {len(report['errors'])} API call(s) failed, the total is a lower bound:"]
        lines += [f"- {e}" for e in report["errors"][:20]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None, get_json: GetJson = _gh_json) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month", required=True, help="YYYY-MM (UTC)")
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--json", action="store_true", help="print the raw numbers as JSON")
    args = parser.parse_args(argv)
    try:
        month_windows(args.month)
    except ValueError:
        parser.error(f"--month must be YYYY-MM, got {args.month!r}")
    report = collect(args.repo, args.month, get_json)
    print(json.dumps(report, indent=2, sort_keys=True) if args.json else render(report), end="" if not args.json else "\n")
    # Incomplete numbers must not look like a clean result to a caller or script.
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
