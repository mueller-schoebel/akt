#!/usr/bin/env bash
# Guarded merge of ONE pull request into `dev`: the only merge an agent may run.
#
#   scripts/merge_dev_pr.sh <PR-number>      (normally: make merge-dev PR=<n>)
#
# Merges only if the PR is OPEN, not a draft, MERGEABLE, based on `dev`, and
# every status check is SUCCESS, SKIPPED or NEUTRAL with "CI Status Check"
# SUCCESS. If a check ran several times on the head commit, a completed older run
# is ignored only when a newer pull_request run of the same workflow FILE and check
# succeeded (a PR opened as draft keeps its failed draft run, #128). Display names
# prove nothing: a PR can add a workflow that reuses them. The merge is pinned to the head commit that was checked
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

# Workflow file, event and run of each check: gh pr view reports display names only.
# headRef lists every PR of the head branch, because a run does not name its PR.
# shellcheck disable=SC2016  # $owner etc. are GraphQL variables
RUNS_QUERY='query($owner: String!, $name: String!, $pr: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $pr) {
      headRefName
      headRef { associatedPullRequests(first: 2) { totalCount nodes { number } } }
      timelineItems(first: 1, itemTypes: [BASE_REF_CHANGED_EVENT]) { filteredCount }
      commits(last: 1) { nodes { commit {
        oid
        statusCheckRollup { contexts(first: 100) {
          pageInfo { hasNextPage }
          nodes { ... on CheckRun {
            name status conclusion startedAt detailsUrl
            checkSuite {
              branch { name }
              workflowRun { databaseId event workflow { databaseId resourcePath } }
            }
          } }
        } }
      } } }
    }
  }
}'
if ! runs_json="$("$GH" api graphql -F owner='{owner}' -F name='{repo}' -F pr="$PR" -f query="$RUNS_QUERY")"; then
  echo "merge-dev: could not read the workflow runs of PR #$PR, so every check result counts" >&2
  runs_json=""
fi

# The gate. On success it prints the checked head commit to stdout; otherwise it
# lists every reason on stderr and exits 1. Python is embedded on purpose: the
# JSON logic stays in this one file. Keep this block free of single quotes.
if ! head_oid="$(printf '%s\n%s' "$view_json" "$runs_json" | "$PY" -c '
import json
import re
import sys

REQUIRED = "CI Status Check"
PASSING = ("SUCCESS", "SKIPPED", "NEUTRAL")

pr = sys.argv[1]
# stdin holds both gh answers: the PR, then the workflow runs (empty if that query failed).
answers = sys.stdin.read().lstrip()
data, end = json.JSONDecoder().raw_decode(answers)
runs_text = answers[end:]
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


def key(check):
    """Identify one check result in both gh answers."""
    fields = ("name", "detailsUrl", "startedAt", "status", "conclusion")
    return tuple(check.get(field) or "" for field in fields)


def comparable_runs():
    """Return the results whose origin is certain: pull_request runs of this PR into dev.

    Empty (every result counts) if the lookup failed, is incomplete, belongs to another commit,
    or the runs could belong to another PR of the branch or to another base of this PR.
    """
    try:
        found = json.loads(runs_text)["data"]["repository"]["pullRequest"]
        siblings = found["headRef"]["associatedPullRequests"]
        commit = found["commits"]["nodes"][0]["commit"]
        contexts = commit["statusCheckRollup"]["contexts"]
        if (
            siblings["totalCount"] != 1
            or [node["number"] for node in siblings["nodes"]] != [int(pr)]
            or found["timelineItems"]["filteredCount"] != 0
            or commit["oid"] != head
            or contexts["pageInfo"]["hasNextPage"] is not False
        ):
            return []
        runs = []
        for node in contexts["nodes"]:
            suite = node.get("checkSuite") or {}
            run = suite.get("workflowRun") or {}
            workflow = run.get("workflow") or {}
            started = node.get("startedAt") or ""
            if (
                run.get("event") == "pull_request"
                and (suite.get("branch") or {}).get("name") == found["headRefName"]
                and type(run.get("databaseId")) is int
                and workflow.get("databaseId")
                and workflow.get("resourcePath")
                and node.get("name")
                and node.get("status") == "COMPLETED"
                # The year check rejects the zero time 0001-01-01 that a queued run can report.
                and re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", started)
            ):
                runs.append({
                    "key": key(node),
                    "check": (workflow["databaseId"], workflow["resourcePath"], node["name"]),
                    "id": run["databaseId"],
                    "started": started,
                    "success": node.get("conclusion") == "SUCCESS",
                })
        return runs
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return []


runs = comparable_runs()


def replaced(check):
    """True only if a newer run of the same check provably succeeded; in doubt the old result counts."""
    matches = [run for run in runs if run["key"] == key(check)]
    if len(matches) != 1:
        return False
    old = matches[0]
    return any(
        new["success"] and new["check"] == old["check"] and new["id"] > old["id"] and new["started"] > old["started"]
        for new in runs
    )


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
