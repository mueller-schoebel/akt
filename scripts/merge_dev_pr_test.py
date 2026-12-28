"""Tests for scripts/merge_dev_pr.sh and the `make merge-dev` guard.

The real script runs against a fake `gh` stub that serves JSON fixtures and
records its calls, so no network or GitHub auth is involved.

Run: python3 -m unittest scripts/merge_dev_pr_test.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "merge_dev_pr.sh"
HEAD = "0123456789abcdef0123456789abcdef01234567"
PR_VIEW_ARGS = "pr view 42 --json baseRefName,state,isDraft,mergeable,headRefOid,statusCheckRollup"

# Logs every call (a GraphQL query as `api graphql`), serves `pr view` from
# $FAKE_GH_VIEW_JSON and the workflow runs from $FAKE_GH_RUNS_JSON, and answers
# `pr merge` with $FAKE_GH_MERGE_EXIT (default 0).
FAKE_GH = """#!/usr/bin/env bash
set -euo pipefail
if [[ "$1 $2" == "api graphql" ]]; then
  echo "api graphql" >> "$FAKE_GH_LOG"
  cat "$FAKE_GH_RUNS_JSON"
  exit
fi
printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
case "$1 $2" in
  "pr view") cat "$FAKE_GH_VIEW_JSON" ;;
  "pr merge") exit "${FAKE_GH_MERGE_EXIT:-0}" ;;
  *) echo "fake gh: unexpected call: $*" >&2; exit 99 ;;
esac
"""


def check_run(name, conclusion, status="COMPLETED"):
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion}


DEV_CHECKS = "pr-dev-checks.yml"


def workflow_run(name, conclusion, run_id, started, status="COMPLETED", *, file=DEV_CHECKS, event="pull_request"):
    """A check run of a workflow. `_run` is what only the GraphQL answer tells (see runs_answer)."""
    return {
        **check_run(name, conclusion, status),
        "workflowName": "PR Checks (dev)",
        "startedAt": started,
        "detailsUrl": f"https://github.com/o/r/actions/runs/{run_id}/job/{run_id}1",
        "_run": {
            "databaseId": run_id,
            "event": event,
            "workflow": {"databaseId": sum(file.encode()), "resourcePath": f"/o/r/actions/workflows/{file}"},
        },
    }


def runs_answer(rollup):
    """The GraphQL answer about the workflow runs behind a status check rollup."""
    nodes = [
        {
            **{field: check.get(field) for field in ("name", "status", "conclusion", "startedAt", "detailsUrl")},
            "checkSuite": {"branch": {"name": "feat/x"}, "workflowRun": check.get("_run")},
        }
        if check["__typename"] == "CheckRun"
        else {}
        for check in rollup
    ]
    contexts = {"pageInfo": {"hasNextPage": False}, "nodes": nodes}
    pull_request = {
        "headRefName": "feat/x",
        "headRef": {"associatedPullRequests": {"totalCount": 1, "nodes": [{"number": 42}]}},
        "timelineItems": {"filteredCount": 0},
        "commits": {"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"contexts": contexts}}}]},
    }
    return {"data": {"repository": {"pullRequest": pull_request}}}


def status_context(context, state):
    return {"__typename": "StatusContext", "context": context, "state": state}


def green_pr(**overrides):
    """A PR that may merge: based on dev, open, mergeable, every check passing."""
    pr = {
        "baseRefName": "dev",
        "state": "OPEN",
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "headRefOid": HEAD,
        "statusCheckRollup": [
            check_run("Frontend Lint", "SUCCESS"),
            check_run("Backend Tests", "SKIPPED"),
            check_run("Docs", "NEUTRAL"),
            check_run("CI Status Check", "SUCCESS"),
        ],
    }
    pr.update(overrides)
    return pr


class FakeGhTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.gh = self.dir / "gh"
        self.gh.write_text(FAKE_GH, encoding="utf-8")
        self.gh.chmod(0o755)
        self.view_json = self.dir / "view.json"
        self.runs_json = self.dir / "runs.json"
        self.log = self.dir / "gh.log"

    def tearDown(self):
        self._tmp.cleanup()

    def fake_gh_env(self, view_file=None, merge_exit=0):
        return {
            **os.environ,
            "GH": str(self.gh),
            "MERGE_DEV_PYTHON": sys.executable,
            "FAKE_GH_LOG": str(self.log),
            "FAKE_GH_VIEW_JSON": str(view_file or self.view_json),
            "FAKE_GH_RUNS_JSON": str(self.runs_json),
            "FAKE_GH_MERGE_EXIT": str(merge_exit),
        }

    def gh_calls(self):
        if not self.log.exists():
            return []
        return self.log.read_text(encoding="utf-8").splitlines()

    def merge_calls(self):
        return [call for call in self.gh_calls() if call.startswith("pr merge")]


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class MergeDevPrTest(FakeGhTestCase):
    def run_script(self, *args, view=None, view_file=None, merge_exit=0, runs=None):
        """Run the script; `runs` is the raw GraphQL answer (default: matches the view, "" = failed query)."""
        if view is not None:
            rollup = view["statusCheckRollup"]
            self.runs_json.unlink(missing_ok=True)
            if runs != "":
                self.runs_json.write_text(runs or json.dumps(runs_answer(rollup)), encoding="utf-8")
            visible = [{field: value for field, value in check.items() if field != "_run"} for check in rollup]
            view = {**view, "statusCheckRollup": visible}
            self.view_json.write_text(json.dumps(view), encoding="utf-8")
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=self.fake_gh_env(view_file, merge_exit),
            timeout=60,
            check=False,
        )

    def assertRefused(self, result, *fragments):
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("refusing to merge", result.stderr)
        for fragment in fragments:
            self.assertIn(fragment, result.stderr)
        self.assertEqual(self.merge_calls(), [], "a refused PR must never be merged")

    def test_missing_pr_argument_is_usage_error(self):
        result = self.run_script(view=green_pr())
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_extra_arguments_are_usage_error(self):
        result = self.run_script("42", "43", view=green_pr())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.gh_calls(), [])

    def test_non_positive_integer_is_usage_error(self):
        marker = self.dir / "injected"
        for bad in ["", "0", "-3", "1.5", "abc", f'1"; touch {marker}; echo "']:
            with self.subTest(pr=bad):
                result = self.run_script(bad, view=green_pr())
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("positive integer", result.stderr)
                self.assertEqual(self.gh_calls(), [])
        self.assertFalse(marker.exists(), "the PR argument must never reach a shell")

    def test_base_main_is_refused_as_human_release_step(self):
        result = self.run_script("42", view=green_pr(baseRefName="main"))
        self.assertRefused(result, "human release step")

    def test_other_base_is_refused(self):
        result = self.run_script("42", view=green_pr(baseRefName="feature/x"))
        self.assertRefused(result, "expected dev")

    def test_draft_is_refused(self):
        result = self.run_script("42", view=green_pr(isDraft=True))
        self.assertRefused(result, "PR is a draft")

    def test_closed_or_merged_pr_is_refused(self):
        for state in ["MERGED", "CLOSED"]:
            with self.subTest(state=state):
                result = self.run_script("42", view=green_pr(state=state))
                self.assertRefused(result, f"state is {state}, expected OPEN")

    def test_unmergeable_pr_is_refused(self):
        for mergeable in ["CONFLICTING", "UNKNOWN"]:
            with self.subTest(mergeable=mergeable):
                result = self.run_script("42", view=green_pr(mergeable=mergeable))
                self.assertRefused(result, f"mergeable is {mergeable}, expected MERGEABLE")

    def test_malformed_head_commit_is_refused(self):
        result = self.run_script("42", view=green_pr(headRefOid="not-a-sha"))
        self.assertRefused(result, "headRefOid is missing or malformed")

    def test_failing_check_is_refused_and_named(self):
        rollup = [check_run("Backend Tests", "FAILURE"), check_run("CI Status Check", "SUCCESS")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "check Backend Tests is FAILURE")

    def test_cancelled_check_is_refused_and_named(self):
        rollup = [check_run("Docs", "CANCELLED"), check_run("CI Status Check", "SUCCESS")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "check Docs is CANCELLED")

    def test_pending_check_is_refused_and_named(self):
        rollup = [
            check_run("Backend Tests", None, status="IN_PROGRESS"),
            check_run("CI Status Check", "SUCCESS"),
        ]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "check Backend Tests is IN_PROGRESS")

    def test_pending_commit_status_is_refused(self):
        rollup = [status_context("legacy/deploy", "PENDING"), check_run("CI Status Check", "SUCCESS")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "check legacy/deploy is PENDING")

    def test_success_commit_status_is_accepted(self):
        rollup = [status_context("legacy/deploy", "SUCCESS"), check_run("CI Status Check", "SUCCESS")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_ci_status_check_is_refused(self):
        rollup = [check_run("Frontend Lint", "SUCCESS")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "required check CI Status Check is missing")

    def test_empty_rollup_is_refused(self):
        result = self.run_script("42", view=green_pr(statusCheckRollup=[]))
        self.assertRefused(result, "required check CI Status Check is missing")

    def test_skipped_ci_status_check_is_refused(self):
        rollup = [check_run("CI Status Check", "SKIPPED")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "required check CI Status Check is SKIPPED, expected SUCCESS")

    def test_failed_ci_status_check_is_refused(self):
        rollup = [check_run("CI Status Check", "FAILURE")]
        result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
        self.assertRefused(result, "required check CI Status Check is FAILURE, expected SUCCESS")

    # Several runs of one check on the same head commit (#128): only a newer SUCCESS replaces a result.
    EARLY, LATE = "2026-12-28T10:00:00Z", "2026-12-28T10:05:00Z"

    def run_with_checks(self, *checks, runs=None):
        rollup = [*checks, check_run("CI Status Check", "SUCCESS")]
        return self.run_script("42", view=green_pr(statusCheckRollup=rollup), runs=runs)

    def draft_then_ready(self):
        return [
            workflow_run("PR Fast Check", "FAILURE", 100, self.EARLY),
            workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE),
        ]

    def test_failed_draft_run_is_replaced_by_newer_success(self):
        runs = self.draft_then_ready()
        for order in (runs, runs[::-1]):
            with self.subTest(first=order[0]["conclusion"]):
                self.log.unlink(missing_ok=True)
                result = self.run_with_checks(*order)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.merge_calls(), [f"pr merge 42 --merge --match-head-commit {HEAD}"])

    def test_latest_run_not_passing_is_refused_despite_older_success(self):
        old = workflow_run("PR Fast Check", "SUCCESS", 100, self.EARLY)
        latest = [
            ("FAILURE", "COMPLETED", self.LATE),
            ("CANCELLED", "COMPLETED", self.LATE),
            ("TIMED_OUT", "COMPLETED", self.LATE),
            ("", "IN_PROGRESS", self.LATE),
            ("", "QUEUED", None),
            ("", "QUEUED", "0001-01-01T00:00:00Z"),
        ]
        for conclusion, status, started in latest:
            new = workflow_run("PR Fast Check", conclusion, 200, started, status)
            for order in ([old, new], [new, old]):
                with self.subTest(status=status, conclusion=conclusion, started=started, first=order[0]["conclusion"]):
                    self.assertRefused(self.run_with_checks(*order), f"check PR Fast Check is {conclusion or status}")

    def test_success_between_two_failures_does_not_hide_the_latest(self):
        result = self.run_with_checks(
            workflow_run("PR Fast Check", "FAILURE", 100, self.EARLY),
            workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE),
            workflow_run("PR Fast Check", "FAILURE", 300, "2026-12-28T10:10:00Z"),
        )
        self.assertRefused(result, "check PR Fast Check is FAILURE")

    def test_older_unfinished_run_is_not_replaced(self):
        result = self.run_with_checks(
            workflow_run("PR Fast Check", "", 100, self.EARLY, "IN_PROGRESS"),
            workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE),
        )
        self.assertRefused(result, "check PR Fast Check is IN_PROGRESS")

    def test_newer_skipped_run_does_not_replace_a_failure(self):
        result = self.run_with_checks(
            workflow_run("Backend Tests", "FAILURE", 100, self.EARLY),
            workflow_run("Backend Tests", "SKIPPED", 200, self.LATE),
        )
        self.assertRefused(result, "check Backend Tests is FAILURE")

    def test_same_names_in_a_different_workflow_file_replace_nothing(self):
        # A PR can add a workflow that copies the `name:` and the job name of a red check.
        result = self.run_with_checks(
            workflow_run("PR Fast Check", "FAILURE", 100, self.EARLY),
            workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE, file="copy.yml"),
        )
        self.assertRefused(result, "check PR Fast Check is FAILURE")

    def test_only_pull_request_runs_are_compared(self):
        for old, new in [("pull_request", "push"), ("push", "pull_request"), ("pull_request_target",) * 2]:
            with self.subTest(old=old, new=new):
                result = self.run_with_checks(
                    workflow_run("PR Fast Check", "FAILURE", 100, self.EARLY, event=old),
                    workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE, event=new),
                )
                self.assertRefused(result, "check PR Fast Check is FAILURE")

    def test_every_result_counts_when_the_runs_are_uncertain(self):
        def pull(answer):
            return answer["data"]["repository"]["pullRequest"]

        def commit(answer):
            return pull(answer)["commits"]["nodes"][0]["commit"]

        def suites(answer):
            return [node["checkSuite"] for node in commit(answer)["statusCheckRollup"]["contexts"]["nodes"]]

        def second_pr(answer):  # e.g. a PR to main from the same branch: its runs share the head commit
            pull(answer)["headRef"]["associatedPullRequests"] = {
                "totalCount": 2,
                "nodes": [{"number": 42}, {"number": 43}],
            }

        changes = {
            "another PR uses the branch": second_pr,
            "head branch is gone": lambda a: pull(a).update(headRef=None),
            "base of the PR was changed": lambda a: pull(a).update(timelineItems={"filteredCount": 1}),
            "other head commit": lambda a: commit(a).update(oid="f" * 40),
            "more checks than one page": lambda a: commit(a)["statusCheckRollup"]["contexts"].update(
                pageInfo={"hasNextPage": True}
            ),
            "run of another branch": lambda a: suites(a)[1].update(branch={"name": "other"}),
            "run without a branch": lambda a: suites(a)[1].update(branch=None),
            "check without a workflow run": lambda a: suites(a)[1].update(workflowRun=None),
            "GraphQL error": lambda a: a.update(data=None, errors=[{"message": "boom"}]),
        }
        checks = self.draft_then_ready()
        for reason, change in changes.items():
            with self.subTest(reason):
                answer = runs_answer(checks)
                change(answer)
                result = self.run_with_checks(*checks, runs=json.dumps(answer))
                self.assertRefused(result, "check PR Fast Check is FAILURE")
        for reason, raw in {"failed query": "", "no JSON": "oops", "empty object": "{}"}.items():
            with self.subTest(reason):
                self.assertRefused(self.run_with_checks(*checks, runs=raw), "check PR Fast Check is FAILURE")

    def test_failed_runs_query_does_not_block_a_green_pr(self):
        result = self.run_script("42", view=green_pr(), runs="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("every check result counts", result.stderr)

    def test_conflicting_order_is_refused(self):
        # Each case: (run ID, start) of the failure, then of the success. None proves the success is newer.
        cases = {
            "two jobs of one run share the name": ((200, self.EARLY), (200, self.LATE)),
            "success comes from a re-run of an older run": ((300, self.EARLY), (200, self.LATE)),
            "failure comes from a re-run of an older run": ((100, self.LATE), (200, self.EARLY)),
            "same start time": ((100, self.LATE), (200, self.LATE)),
        }
        for reason, (failure, success) in cases.items():
            with self.subTest(reason):
                result = self.run_with_checks(
                    workflow_run("PR Fast Check", "FAILURE", *failure),
                    workflow_run("PR Fast Check", "SUCCESS", *success),
                )
                self.assertRefused(result, "check PR Fast Check is FAILURE")

    def test_incomplete_run_data_never_replaces_a_failure(self):
        bad_values = {
            "_run": [None, {}, {"databaseId": 200, "event": "pull_request", "workflow": None}],
            "startedAt": ["", None, "0001-01-01T00:00:00Z", "yesterday"],
        }
        for field, values in bad_values.items():
            for value in values:
                for broken in ("old", "new", "both"):
                    with self.subTest(field=field, value=value, broken=broken):
                        old = workflow_run("PR Fast Check", "FAILURE", 100, self.EARLY)
                        new = workflow_run("PR Fast Check", "SUCCESS", 200, self.LATE)
                        if broken != "new":
                            old[field] = value
                        if broken != "old":
                            new[field] = value
                        self.assertRefused(self.run_with_checks(old, new), "check PR Fast Check is FAILURE")

    def test_required_check_follows_the_same_rule(self):
        def ci(conclusion, run_id, started):
            return workflow_run("CI Status Check", conclusion, run_id, started, file="tests.yml")

        replaced = [ci("FAILURE", 100, self.EARLY), ci("SUCCESS", 200, self.LATE)]
        result = self.run_script("42", view=green_pr(statusCheckRollup=replaced))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.log.unlink()
        for latest in ("FAILURE", "CANCELLED", "SKIPPED"):
            with self.subTest(latest=latest):
                rollup = [ci("SUCCESS", 100, self.EARLY), ci(latest, 200, self.LATE)]
                result = self.run_script("42", view=green_pr(statusCheckRollup=rollup))
                self.assertRefused(result, "required check CI Status Check is")

    def test_green_pr_is_merged_pinned_to_the_checked_head(self):
        result = self.run_script("42", view=green_pr())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PR #42 merged into dev", result.stdout)
        self.assertEqual(self.merge_calls(), [f"pr merge 42 --merge --match-head-commit {HEAD}"])

    def test_merge_failure_is_reported(self):
        result = self.run_script("42", view=green_pr(), merge_exit=1)
        self.assertEqual(result.returncode, 1)
        self.assertIn("gh pr merge failed for PR #42", result.stderr)

    def test_gh_view_failure_stops_before_any_merge(self):
        result = self.run_script("42", view_file=self.dir / "missing.json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("could not read PR #42", result.stderr)
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.gh_calls(), [PR_VIEW_ARGS])


@unittest.skipUnless(shutil.which("make"), "needs make")
class MakeMergeDevTest(FakeGhTestCase):
    def setUp(self):
        super().setUp()
        self.runs_json.write_text(json.dumps(runs_answer(green_pr()["statusCheckRollup"])), encoding="utf-8")

    def make(self, *args):
        return subprocess.run(
            ["make", "-C", str(REPO_ROOT), "merge-dev", *args],
            capture_output=True,
            text=True,
            env=self.fake_gh_env(),
            timeout=120,
            check=False,
        )

    def test_make_passes_pr_to_the_script_and_merges(self):
        self.view_json.write_text(json.dumps(green_pr()), encoding="utf-8")
        result = self.make("PR=42")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.merge_calls(), [f"pr merge 42 --merge --match-head-commit {HEAD}"])

    def test_make_refuses_command_line_overrides(self):
        # GH=<binary> on the command line would run any binary under the allow rule.
        self.view_json.write_text(json.dumps(green_pr()), encoding="utf-8")
        result = self.make("PR=42", f"GH={self.gh}")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("accepts only PR=<number>", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_make_refuses_extra_goals(self):
        self.view_json.write_text(json.dumps(green_pr()), encoding="utf-8")
        result = self.make("PR=42", "help")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("takes no other goals", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_make_refuses_alternate_makefile(self):
        self.view_json.write_text(json.dumps(green_pr()), encoding="utf-8")
        copy = self.dir / "copy.mk"
        shutil.copyfile(REPO_ROOT / "Makefile", copy)
        result = subprocess.run(
            ["make", "-C", str(REPO_ROOT), "-f", str(copy), "merge-dev", "PR=42"],
            capture_output=True,
            text=True,
            env=self.fake_gh_env(),
            timeout=120,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must run from the repo Makefile", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_make_does_not_run_the_pr_value_as_shell(self):
        marker = self.dir / "injected"
        result = self.make(f'PR=1"; touch {marker}; echo "')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(marker.exists(), "PR must reach the script as data, not as shell code")
        self.assertEqual(self.gh_calls(), [])


if __name__ == "__main__":
    unittest.main()
