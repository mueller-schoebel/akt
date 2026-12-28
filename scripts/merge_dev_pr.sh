#!/usr/bin/env bash
# Guarded merge of ONE pull request into `dev`: the only merge an agent may run.
#
#   scripts/merge_dev_pr.sh <PR-number>      (normally: make merge-dev PR=<n>)
#
# Merges only if the PR is OPEN, not a draft, MERGEABLE, based on `dev`, and
# every status check is SUCCESS, SKIPPED or NEUTRAL with "CI Status Check"
# SUCCESS. If a check ran several times on the head commit, a completed older run
# is ignored only when a newer run of the same workflow and check succeeded (a PR
# opened as draft keeps its failed draft run, #128). The merge is pinned to the head commit that was checked
# (--match-head-commit), so a push after the checks cannot merge unverified.
# `main` is never a target: promoting dev to main is a human release step.
#
# Environment overrides (tests and unusual setups):
#   GH                 gh binary (default: gh)
#   MERGE_DEV_PYTHON   python3 used for the JSON gate (default: python3)

set -euo pipefail

GH="${GH:-gh}"
PY="${MERGE_DEV_PYTHON:-python3}"

usage() {
  echo "usage: merge_dev_pr.sh <PR-number>   (or: make merge-dev PR=<PR-number>)" >&2
}

if [[ $# -ne 1 ]]; then
  echo "merge-dev: exactly one PR number is required" >&2
  usage
  exit 2
fi
PR="$1"
if [[ ! "$PR" =~ ^[1-9][0-9]*$ ]]; then
  echo "merge-dev: PR must be a positive integer, got '$PR'" >&2
  usage
  exit 2
fi

if ! view_json="$("$GH" pr view "$PR" --json baseRefName,state,isDraft,mergeable,headRefOid,statusCheckRollup)"; then
  echo "merge-dev: could not read PR #$PR with gh (see the error above)" >&2
  exit 1
fi

# The gate. On success it prints the checked head commit to stdout; otherwise it
# lists every reason on stderr and exits 1. Python is embedded on purpose: the
# JSON logic stays in this one file. Keep this block free of single quotes.
if ! head_oid="$(printf '%s' "$view_json" | "$PY" -c '
import json
import re
import sys

REQUIRED = "CI Status Check"
PASSING = ("SUCCESS", "SKIPPED", "NEUTRAL")

pr = sys.argv[1]
data = json.load(sys.stdin)
problems = []

base = data.get("baseRefName")
if base == "main":
    problems.append("base is main: promoting dev to main is a human release step, this target only merges into dev")
elif base != "dev":
    problems.append(f"base is {base}, expected dev")

state = data.get("state")
if state != "OPEN":
    problems.append(f"state is {state}, expected OPEN")
if data.get("isDraft"):
    problems.append("PR is a draft")

mergeable = data.get("mergeable")
if mergeable != "MERGEABLE":
    hint = " (GitHub is still computing it, retry shortly)" if mergeable == "UNKNOWN" else ""
    problems.append(f"mergeable is {mergeable}, expected MERGEABLE{hint}")

head = data.get("headRefOid") or ""
if not re.fullmatch(r"[0-9a-f]{40}", head):
    problems.append("headRefOid is missing or malformed")

checks = data.get("statusCheckRollup") or []


def position(check):
    """Return (run ID, start time) of a workflow run, or None when either is not certain."""
    run = re.search(r"/actions/runs/([0-9]+)/", check.get("detailsUrl") or "")
    started = check.get("startedAt") or ""
    # The year check rejects the zero time 0001-01-01 that a queued run can report.
    if not run or not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", started):
        return None
    return int(run.group(1)), started


def replaced(old):
    """True only if a newer run of the same check provably succeeded; in doubt the old result counts."""
    old_position = position(old)
    if old.get("status") != "COMPLETED" or not old.get("workflowName") or not old.get("name") or not old_position:
        return False
    for new in checks:
        new_position = position(new)
        if (
            new.get("workflowName") == old["workflowName"]
            and new.get("name") == old["name"]
            and new.get("status") == "COMPLETED"
            and new.get("conclusion") == "SUCCESS"
            and new_position
            and new_position[0] > old_position[0]
            and new_position[1] > old_position[1]
        ):
            return True
    return False


required = []
for check in checks:
    if replaced(check):
        continue
    name = check.get("name") or check.get("context") or "(unnamed)"
    # A CheckRun reports conclusion; a commit status (StatusContext) reports state.
    outcome = check.get("conclusion") or check.get("state") or ""
    if name == REQUIRED:
        required.append(outcome or "pending")
    elif outcome not in PASSING:
        label = outcome or check.get("status") or "pending"
        problems.append(f"check {name} is {label} (needs SUCCESS, SKIPPED or NEUTRAL)")

if not required:
    problems.append(f"required check {REQUIRED} is missing")
elif any(outcome != "SUCCESS" for outcome in required):
    seen = "/".join(sorted(set(required)))
    problems.append(f"required check {REQUIRED} is {seen}, expected SUCCESS")

if problems:
    print(f"merge-dev: refusing to merge PR #{pr}:", file=sys.stderr)
    for problem in problems:
        print(f"merge-dev:   - {problem}", file=sys.stderr)
    sys.exit(1)
print(head)
' "$PR")"; then
  exit 1
fi

if ! "$GH" pr merge "$PR" --merge --match-head-commit "$head_oid"; then
  echo "merge-dev: gh pr merge failed for PR #$PR (the head may have moved since the checks, or GitHub blocked the merge)" >&2
  exit 1
fi
echo "merge-dev: PR #$PR merged into dev (head ${head_oid:0:7})"
