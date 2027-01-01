"""Decision logic for the AT-242 "no empty-green release" gates.

Two subcommands, both deliberately free of third-party dependencies:

* ``ci-status``  - used by the ``CI Status Check`` job in tests.yml. Reads the
  ``needs`` context (``toJSON(needs)``) and fails on anything but a clean run.
  A skipped job is only accepted when the ``gate`` job *explicitly* decided to
  skip the full suite (``run-full-suite == 'false'``) and did not list the job
  in its ``scoped-jobs`` output (issue #946: the scoped suite of Dependabot PRs;
  a listed job must run and succeed). The gate's ``scope`` and ``scoped-jobs``
  outputs must be present and consistent with ``run-full-suite`` (fail closed).
* ``verify-release`` - used by release.yml before anything is released. Proves
  that the commit on ``main`` that CI ran for is the merge of a PR whose head
  commit had a successful ``Full Suite Verified`` check-run. A later skipped one from an
  otherwise green run (e.g. workflow_dispatch) does not hide that proof (issue #106).
* ``audit-gate`` - used by release.yml after verify-release (issue #932, optional).
  The latest scheduled runs of ``security-scans`` and ``nightly-full`` must be ``ok`` in the
  watchdog's sense (green and within ``gate_max_age_days``). Warn only, unless the repository
  variable ``AUDIT_GATE_ENFORCE`` is exactly ``true``; then a finding, or a gate that cannot run,
  denies the release. An explicit override (``AUDIT_GATE_OVERRIDE=true`` with a non-empty
  ``AUDIT_GATE_OVERRIDE_REASON``) allows it, and the reason is written to the job summary.
  Any failure inside the gate is caught: warn mode never breaks a release.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # annotations only: audit_watchdog is imported lazily inside the gate functions
    from audit_watchdog import Verdict

FULL_SUITE_CHECK = "Full Suite Verified"
CI_STATUS_CHECK = "CI Status Check"
# Jobs that may legitimately be skipped even when the full suite runs
# (require-changelog-entry only runs for non-dependabot pull requests; the pr-* jobs run a
# selection of what backend-tests and frontend-shards run in full).
OPTIONAL_JOBS = frozenset({"require-changelog-entry", "pr-backend-tests", "pr-frontend-tests"})
# Audits whose latest scheduled run the audit gate looks at (names in audit-register.yml).
AUDIT_GATE_AUDITS = ("security-scans", "nightly-full")
AUDIT_GATE_VARIABLE = "AUDIT_GATE_ENFORCE"
# Explicit, logged override (workflow input): needs enforce, a reason, and is written to the summary.
AUDIT_GATE_OVERRIDE_VARIABLE = "AUDIT_GATE_OVERRIDE"
AUDIT_GATE_REASON_VARIABLE = "AUDIT_GATE_OVERRIDE_REASON"


def evaluate_ci_status(needs: dict) -> list[str]:
    """Return a list of problems; empty means the pipeline is green."""
    gate = needs.get("gate", {})
    if gate.get("result") != "success":
        return [f"gate did not succeed (result: {gate.get('result')})"]
    full = gate.get("outputs", {}).get("run-full-suite")
    if full not in ("true", "false"):
        return [f"gate gave no explicit run-full-suite decision (got: {full!r})"]
    outputs = gate.get("outputs", {})
    scoped, problem = _scope_problem(full, outputs.get("scope"), outputs.get("scoped-jobs"))
    if problem:
        return [problem]
    problems = [f"{name}: listed in scoped-jobs but not a job of this pipeline" for name in sorted(scoped - needs.keys())]
    for name, job in needs.items():
        if name == "gate":
            continue
        result = job.get("result")
        if result in ("failure", "cancelled"):
            problems.append(f"{name}: {result}")
        elif result == "skipped" and full == "true" and name not in OPTIONAL_JOBS:
            problems.append(f"{name}: skipped although the full suite was requested")
        elif result != "success" and name in scoped:
            problems.append(f"{name}: {result} although the gate listed it in the scoped suite")
    return problems


def _scope_problem(full: str, scope: object, raw: object) -> tuple[set[str], str]:
    """Check the gate's ``scope`` and ``scoped-jobs`` outputs against ``run-full-suite`` (issue #946).

    Fails closed: both outputs must be present and consistent, and a scoped suite must list exactly
    the jobs ``ci_scope.SCOPED_JOBS`` names for its scope. Returns (scoped job ids, problem).
    """
    from ci_scope import FULL, SCOPED_JOBS, SKIP  # stdlib-only sibling module

    if not isinstance(scope, str) or scope not in {FULL, SKIP, *SCOPED_JOBS}:
        return set(), f"gate gave no valid scope output (got: {scope!r})"
    if not isinstance(raw, str) or not raw:
        return set(), f"gate gave no scoped-jobs output (got: {raw!r})"
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return set(), f"gate gave an unreadable scoped-jobs output ({raw!r})"
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        return set(), f"gate gave an invalid scoped-jobs output ({raw!r})"
    scoped = set(value)
    if (scope == FULL) != (full == "true"):
        return set(), f"gate scope {scope!r} contradicts run-full-suite={full!r}"
    expected = set(SCOPED_JOBS.get(scope, ()))
    if scoped != expected:
        return set(), f"gate scope {scope!r} must list scoped-jobs {sorted(expected)}, got {sorted(scoped)}"
    return scoped, ""


def decide_release(
    sha: str, prs: list[dict], get_check_runs: Callable[[str], list[dict]]
) -> tuple[bool, str]:
    """Decide whether ``sha`` on main may be released."""
    merged = [
        pr
        for pr in prs
        if pr.get("merged_at")
        and (pr.get("base") or {}).get("ref") == "main"
        and pr.get("merge_commit_sha") == sha
    ]
    if not merged:
        return False, f"{sha} is not the merge commit of a merged PR into main (direct push?)"
    reasons = []
    for pr in merged:
        head = pr["head"]["sha"]
        runs = get_check_runs(head)
        ok_full = _latest(_without_harmless_skips(runs), FULL_SUITE_CHECK)
        ok_status = _latest(runs, CI_STATUS_CHECK)
        if ok_full == "success" and ok_status == "success":
            return True, f"PR #{pr['number']} head {head}: '{FULL_SUITE_CHECK}' and '{CI_STATUS_CHECK}' succeeded"
        reasons.append(
            f"PR #{pr['number']} head {head}: '{FULL_SUITE_CHECK}'={ok_full}, '{CI_STATUS_CHECK}'={ok_status}"
        )
    return False, "no proof of a full successful CI run: " + "; ".join(reasons)


def _suite_id(run: dict) -> int | None:
    return (run.get("check_suite") or {}).get("id")


def _without_harmless_skips(runs: list[dict]) -> list[dict]:
    """Drop skipped ``Full Suite Verified`` runs that say nothing about the commit (issue #106).

    Dispatch and gate-skipped runs skip the check although nothing failed. A red run skips it too, so a
    skip is only dropped if ``CI Status Check`` succeeded in the same check suite (= workflow run).
    If no other ``Full Suite Verified`` run exists, all are kept, so the denial names ``skipped``.
    """
    status: dict[int | None, set[str | None]] = {}
    for run in runs:
        if run.get("name") == CI_STATUS_CHECK:
            status.setdefault(_suite_id(run), set()).add(run.get("conclusion"))

    def harmless(run: dict) -> bool:
        suite = _suite_id(run)
        return (
            run.get("name") == FULL_SUITE_CHECK
            and run.get("conclusion") == "skipped"
            and suite is not None
            and status.get(suite) == {"success"}
        )

    kept = [r for r in runs if not harmless(r)]
    return kept if any(r.get("name") == FULL_SUITE_CHECK for r in kept) else runs


def _latest(runs: list[dict], name: str) -> str:
    """Conclusion of the most recently started check-run called ``name`` (not started yet = newest)."""
    named = [r for r in runs if r.get("name") == name]
    if not named:
        return "missing"
    named.sort(key=lambda r: (not r.get("started_at"), r.get("started_at") or ""))
    return named[-1].get("conclusion") or "in_progress"


def _gh(path: str, *args: str) -> str:
    return subprocess.run(
        ["gh", "api", path, *args], check=True, capture_output=True, text=True
    ).stdout


def _gh_items(path: str, jq: str) -> list[dict]:
    """Items of a paginated ``gh api`` answer across all pages, read one JSON value per output line.

    ``jq`` ends in ``| tojson``, so every value is exactly one line. Not ``--slurp``: gh < 2.47 (the timer host
    has 2.45) lacks it. Not audit_watchdog's json_values: verify-release must work without the watchdog.
    """
    out = _gh(path, "--paginate", "--jq", jq)
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def _verify_release(repo: str, sha: str) -> int:
    prs = _gh_items(f"repos/{repo}/commits/{sha}/pulls", ".[] | tojson")

    def check_runs(head: str) -> list[dict]:
        return _gh_items(f"repos/{repo}/commits/{head}/check-runs?per_page=100", ".check_runs[] | tojson")

    allowed, reason = decide_release(sha, prs, check_runs)
    print(("ALLOW: " if allowed else "DENY: ") + reason)
    return 0 if allowed else 1


def _is_true(value: str | None) -> bool:
    """Only the exact value 'true' (ignoring case and surrounding spaces) counts."""
    # Exact match, case-insensitive, NO trimming: the workflow expression `vars.X != 'true'` (continue-on-error)
    # does not trim either, so " true" must not enforce here while the step is still allowed to fail.
    return (value or "").lower() == "true"


def enforce_from_value(value: str | None) -> bool:
    """AUDIT_GATE_ENFORCE: enforce the audit gate only when set to exactly 'true'."""
    return _is_true(value)


def evaluate_audit_gate(
    verdicts: list[Verdict], enforce: bool, override: bool = False, reason: str = ""
) -> tuple[bool, list[str]]:
    """Return (allowed, log lines).

    Warn mode (enforce off) never denies. Enforce mode denies every verdict other than ok, except
    with an explicit override that carries a non-empty reason; the override is logged with it.
    An override without a reason, or without enforce, changes nothing and is logged as such.
    """
    from audit_watchdog import OK  # lazy import, see _gate_verdicts

    has_reason = bool(reason.strip())
    overriding = enforce and override and has_reason
    findings = [v for v in verdicts if v.state != OK]
    if not enforce:
        mode = "Audit gate: warn only (set AUDIT_GATE_ENFORCE to true to deny)"
    elif overriding:
        mode = "Audit gate: enforce, overridden with a logged reason"
    else:
        mode = "Audit gate: enforce (AUDIT_GATE_ENFORCE=true), a finding denies the release"
    lines = [mode]
    lines += [f"audit {v.name}: ok ({v.reason})" for v in verdicts if v.state == OK]
    level = "error" if enforce and not overriding else "warning"
    lines += [f"::{level}::audit {v.name}: {v.state}: {v.reason}" for v in findings]
    allowed = True
    if override and not enforce:
        lines.append("::warning::override ignored: AUDIT_GATE_ENFORCE is not true")
    if enforce and findings:
        if overriding:
            lines.append(f"OVERRIDE: release allowed despite {len(findings)} finding(s). Reason: {reason.strip()}")
        else:
            allowed = False
            if override:
                lines.append("::error::override requested without a reason; denied")
    return allowed, lines


def _gate_verdicts(repo: str, register: Path, repo_root: Path) -> list[Verdict]:
    # Lazy import: an import problem in the watchdog must not break verify-release or ci-status.
    import audit_watchdog as aw

    audits = [a for a in aw.load_audits(register, repo_root) if a["name"] in AUDIT_GATE_AUDITS]
    verdicts = aw.collect_verdicts(audits, datetime.now(timezone.utc), aw.GitHubSource(repo), gate=True)
    found = {v.name for v in verdicts}
    missing = [name for name in AUDIT_GATE_AUDITS if name not in found]
    return verdicts + [aw.Verdict(name, aw.UNKNOWN, "not in the audit register") for name in missing]


def _write_summary(lines: list[str], summary_path: str | None) -> None:
    """Log the decision (and any override with its reason) to the job summary. Never fails the gate."""
    if not summary_path:
        return
    plain = [re.sub(r"^::\w+::", "", line) for line in lines]
    try:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write("### Audit gate (issue #932)\n\n")
            handle.write("".join(f"- {line}\n" for line in plain))
    except OSError:
        pass


def _audit_gate(
    repo: str,
    register: Path,
    repo_root: Path,
    enforce: bool,
    override: bool = False,
    reason: str = "",
    summary_path: str | None = None,
) -> int:
    """Run the audit gate. Any failure inside it (malformed answer, unreadable register) is caught:
    warn mode prints a warning and allows, enforce mode denies with the reason."""
    try:
        allowed, lines = evaluate_audit_gate(_gate_verdicts(repo, register, repo_root), enforce, override, reason)
    except (Exception, SystemExit) as exc:  # a broken gate (or a sys.exit inside it) must not break warn mode
        allowed = not enforce
        problem = f"audit gate could not run ({type(exc).__name__}: {exc})"
        if enforce:
            lines = [f"::error::{problem}; denied because AUDIT_GATE_ENFORCE=true"]
        else:
            lines = [f"::warning::{problem}; release not blocked (warn only)"]
    print("\n".join(lines))
    _write_summary(lines, summary_path)
    return 0 if allowed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ci-status")
    rel = sub.add_parser("verify-release")
    rel.add_argument("--repo", required=True)
    rel.add_argument("--sha", required=True)
    gate = sub.add_parser("audit-gate")
    gate.add_argument("--repo", required=True)
    gate.add_argument("--register", default=".github/audit-register.yml")
    gate.add_argument("--repo-root", default=".")
    args = parser.parse_args(argv)
    if args.cmd == "ci-status":
        problems = evaluate_ci_status(json.loads(os.environ["NEEDS_JSON"]))
        for p in problems:
            print(f"::error::{p}")
        return 1 if problems else 0
    if args.cmd == "audit-gate":
        actor = os.environ.get("GITHUB_ACTOR", "")
        # One line only: a multi-line value must not start workflow commands (::error::, ::add-mask::) in the log.
        reason = " ".join(os.environ.get(AUDIT_GATE_REASON_VARIABLE, "").split())
        return _audit_gate(
            args.repo,
            Path(args.register),
            Path(args.repo_root),
            enforce=enforce_from_value(os.environ.get(AUDIT_GATE_VARIABLE)),
            override=_is_true(os.environ.get(AUDIT_GATE_OVERRIDE_VARIABLE)),
            reason=f"{actor or 'unbekannt'}: {reason}" if reason else "",
            summary_path=os.environ.get("GITHUB_STEP_SUMMARY"),
        )
    return _verify_release(args.repo, args.sha)


if __name__ == "__main__":
    sys.exit(main())
