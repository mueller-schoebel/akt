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

# Logs every call, serves `pr view` from $FAKE_GH_VIEW_JSON and answers
# `pr merge` with $FAKE_GH_MERGE_EXIT (default 0).
FAKE_GH = """#!/usr/bin/env bash
set -euo pipefail
printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
case "$1 $2" in
  "pr view") cat "$FAKE_GH_VIEW_JSON" ;;
  "pr merge") exit "${FAKE_GH_MERGE_EXIT:-0}" ;;
  *) echo "fake gh: unexpected call: $*" >&2; exit 99 ;;
esac
"""


def check_run(name, conclusion, status="COMPLETED"):
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion}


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
    def run_script(self, *args, view=None, view_file=None, merge_exit=0):
        if view is not None:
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
