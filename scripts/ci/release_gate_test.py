import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_watchdog as aw
import release_gate as rg

SHA = "a" * 40
HEAD = "b" * 40
REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTER = REPO_ROOT / ".github" / "audit-register.yml"


def pr(**kw):
    base = {"number": 7, "merged_at": "2026-10-19T10:00:00Z", "base": {"ref": "main"},
            "merge_commit_sha": SHA, "head": {"sha": HEAD}}
    base.update(kw)
    return base


def run(name, conclusion, at="2026-10-19T09:00:00Z", suite=None):
    result = {"name": name, "conclusion": conclusion, "started_at": at}
    if suite is not None:
        result["check_suite"] = {"id": suite}
    return result


def suite_run(suite, status, full):
    """Both gate checks of one tests.yml run; a higher suite number started later."""
    at = f"2026-10-19T{suite:02d}:00:00Z"
    return [run(rg.CI_STATUS_CHECK, status, at, suite), run(rg.FULL_SUITE_CHECK, full, at, suite)]


GREEN = [run(rg.FULL_SUITE_CHECK, "success"), run(rg.CI_STATUS_CHECK, "success")]


PIP_JOBS = '["quick-checks","docs-validation","backend-tests","security-checks","migration-checks"]'
MISSING = object()


def needs(full="true", scoped="[]", scope=None, **results):
    outputs = {"run-full-suite": full}
    if scope is None:
        scope = "full" if full == "true" else "skip"
    if scope is not MISSING:
        outputs["scope"] = scope
    if scoped is not MISSING:
        outputs["scoped-jobs"] = scoped
    jobs = {"gate": {"result": "success", "outputs": outputs}}
    for name in ("quick-checks", "docs-validation", "backend-tests"):
        jobs[name] = {"result": results.get(name, "success")}
    jobs["require-changelog-entry"] = {"result": results.get("require-changelog-entry", "skipped")}
    return jobs


def scheduled_run(days_ago, conclusion="success", run_id=1):
    """A normalized scheduled run on main that started days_ago (relative to the real clock)."""
    started = datetime.now(timezone.utc) - timedelta(days=days_ago)
    return {"id": run_id, "event": "schedule", "branch": "main", "status": "completed",
            "conclusion": conclusion, "attempts": 1, "job_attempt": None, "rerun_conclusion": None,
            "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "url": f"https://example.test/runs/{run_id}",
            "jobs": None}


GREEN_RUNS = {"security-scans.yml": [scheduled_run(1)], "nightly-full.yml": [scheduled_run(1)]}
# security-scans is red; nightly-full has no scheduled run on main yet (overdue).
RED_RUNS = {"security-scans.yml": [scheduled_run(1, conclusion="failure")], "nightly-full.yml": []}


class FakeGateSource:
    """Stands in for GitHubSource in the gate: scheduled runs per workflow, or an error."""

    def __init__(self, repo, runs=None, error=None):
        self.repo = repo
        self._runs = runs or {}
        self._error = error

    def workflow_runs(self, workflow, event="schedule", per_page=20):
        if self._error is not None:
            raise self._error
        return self._runs.get(workflow, [])

    def run_jobs_or_none(self, run_id, attempt=None):
        return None


class DecideReleaseTest(unittest.TestCase):
    def decide(self, prs, runs):
        return rg.decide_release(SHA, prs, lambda head: runs if head == HEAD else [])

    def test_merged_pr_with_green_full_suite_allows(self):
        self.assertTrue(self.decide([pr()], GREEN)[0])

    def test_direct_push_without_pr_denies(self):
        self.assertFalse(self.decide([], GREEN)[0])

    def test_unmerged_or_other_base_pr_denies(self):
        self.assertFalse(self.decide([pr(merged_at=None)], GREEN)[0])
        self.assertFalse(self.decide([pr(base={"ref": "dev"})], GREEN)[0])

    def test_pr_with_other_merge_commit_denies(self):
        self.assertFalse(self.decide([pr(merge_commit_sha="c" * 40)], GREEN)[0])

    def test_skipped_only_denies(self):
        runs = [run(rg.FULL_SUITE_CHECK, "skipped"), run(rg.CI_STATUS_CHECK, "success")]
        self.assertFalse(self.decide([pr()], runs)[0])

    def test_cancelled_denies(self):
        runs = [run(rg.FULL_SUITE_CHECK, "success"), run(rg.CI_STATUS_CHECK, "cancelled")]
        self.assertFalse(self.decide([pr()], runs)[0])

    def test_missing_checks_deny(self):
        self.assertFalse(self.decide([pr()], [])[0])

    def test_latest_rerun_wins(self):
        runs = GREEN + [run(rg.FULL_SUITE_CHECK, "failure", at="2026-10-19T11:00:00Z")]
        self.assertFalse(self.decide([pr()], runs)[0])
        runs = [run(rg.FULL_SUITE_CHECK, "failure")] + [
            run(rg.FULL_SUITE_CHECK, "success", at="2026-10-19T11:00:00Z"),
            run(rg.CI_STATUS_CHECK, "success")]
        self.assertTrue(self.decide([pr()], runs)[0])


class SkippedFullSuiteCheckTest(unittest.TestCase):
    """Issue #106: a dispatch run on the same commit always leaves 'Full Suite Verified' skipped."""

    PROOF = suite_run(1, "success", "success")

    def decide(self, *runs):
        # Newest first, like the API.
        return rg.decide_release(SHA, [pr()], lambda head: list(reversed(runs)))

    def test_later_green_run_with_skipped_check_keeps_the_proof(self):
        self.assertTrue(self.decide(*self.PROOF, *suite_run(2, "success", "skipped"))[0])

    def test_later_red_run_denies(self):
        for full in ("skipped", "cancelled", "failure", None):
            with self.subTest(full=full):
                self.assertFalse(self.decide(*self.PROOF, *suite_run(2, "failure", full))[0])

    def test_later_unsuccessful_full_suite_check_denies_even_with_green_status(self):
        for full in ("cancelled", "failure", None):
            with self.subTest(full=full):
                self.assertFalse(self.decide(*self.PROOF, *suite_run(2, "success", full))[0])

    def test_green_dispatch_does_not_clear_a_red_run_after_the_proof(self):
        red, dispatch = suite_run(2, "failure", "skipped"), suite_run(3, "success", "skipped")
        self.assertFalse(self.decide(*self.PROOF, *red, *dispatch)[0])

    def test_green_dispatch_is_no_proof_after_a_red_run(self):
        self.assertFalse(self.decide(*suite_run(1, "failure", "skipped"), *suite_run(2, "success", "skipped"))[0])

    def test_only_harmless_skips_deny_as_skipped(self):
        allowed, reason = self.decide(*suite_run(1, "success", "skipped"), *suite_run(2, "success", "skipped"))
        self.assertFalse(allowed)
        self.assertIn(f"'{rg.FULL_SUITE_CHECK}'=skipped", reason)

    def test_skip_that_cannot_be_tied_to_a_green_status_denies(self):
        no_suite = run(rg.FULL_SUITE_CHECK, "skipped", "2026-10-19T02:00:00Z")
        no_status = run(rg.FULL_SUITE_CHECK, "skipped", "2026-10-19T02:00:00Z", suite=2)
        for skipped in (no_suite, no_status):
            with self.subTest(skipped=skipped):
                self.assertFalse(self.decide(*self.PROOF, skipped)[0])

    def test_skipped_ci_status_check_denies(self):
        self.assertFalse(self.decide(*self.PROOF, *suite_run(2, "skipped", "skipped"))[0])

    def test_queued_run_without_start_time_counts_as_newest(self):
        for name in (rg.FULL_SUITE_CHECK, rg.CI_STATUS_CHECK):
            with self.subTest(name=name):
                self.assertFalse(self.decide(*self.PROOF, run(name, None, at=None, suite=2))[0])


class VerifyReleaseGhPagesTest(unittest.TestCase):
    """verify-release reads every gh page: ``--paginate --jq``, one value per line, no ``--slurp``."""

    def verify(self, pull_pages, check_pages):
        """Run _verify_release against fake gh output; pages come back as gh prints them per page."""
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if "/pulls" in cmd[2]:
                values = [item for page in pull_pages for item in page]
            else:  # check-runs: every page is an object with a check_runs list
                values = [run_ for page in check_pages for run_ in page["check_runs"]]
            text = "".join(json.dumps(value) + "\n" for value in values)
            return subprocess.CompletedProcess(cmd, 0, stdout=text, stderr="")

        with mock.patch.object(rg.subprocess, "run", side_effect=fake_run), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = rg._verify_release("o/r", SHA)
        return code, out.getvalue(), calls

    def test_merged_pr_and_green_checks_read_across_pages_allow(self):
        pulls = [[pr(number=6, merged_at=None)], [pr()]]
        checks = [{"total_count": 2, "check_runs": [GREEN[0]]}, {"total_count": 2, "check_runs": [GREEN[1]]}]
        code, out, calls = self.verify(pulls, checks)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("ALLOW: "), out)
        pulls_cmd, checks_cmd = calls
        self.assertEqual(pulls_cmd, ["gh", "api", f"repos/o/r/commits/{SHA}/pulls",
                                     "--paginate", "--jq", ".[] | tojson"])
        self.assertEqual(checks_cmd, ["gh", "api", f"repos/o/r/commits/{HEAD}/check-runs?per_page=100",
                                      "--paginate", "--jq", ".check_runs[] | tojson"])
        for cmd in calls:
            self.assertNotIn("--slurp", cmd)

    def test_empty_pull_request_pages_deny(self):
        code, out, _ = self.verify([[], []], [])
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("DENY: "), out)

    def test_empty_check_run_pages_deny(self):
        checks = [{"total_count": 0, "check_runs": []}, {"total_count": 0, "check_runs": []}]
        code, out, _ = self.verify([[pr()]], checks)
        self.assertEqual(code, 1)
        self.assertIn("no proof of a full successful CI run", out)

    def test_gh_failure_is_an_error_not_a_decision_on_partial_pages(self):
        def failing_run(cmd, **kwargs):
            raise subprocess.CalledProcessError(1, cmd)

        with mock.patch.object(rg.subprocess, "run", side_effect=failing_run), \
                self.assertRaises(subprocess.CalledProcessError):
            rg._verify_release("o/r", SHA)


class AuditGateDecisionTest(unittest.TestCase):
    """Issue #932: scheduled audits as an optional release check (warn unless enforced or overridden)."""

    OK_V = aw.Verdict("security-scans", aw.OK, "letzter geplanter Lauf vor 1.0 Tagen: success")
    RED_V = aw.Verdict("nightly-full", aw.RED, "letzter Lauf: failure")
    UNKNOWN_V = aw.Verdict("security-scans", aw.UNKNOWN, "GitHub-Abfrage fehlgeschlagen: HTTP 500")
    OVERDUE_V = aw.Verdict("nightly-full", aw.OVERDUE, "kein geplanter Lauf auf main gefunden")

    def test_enforce_flag_only_for_exact_true(self):
        self.assertTrue(rg.enforce_from_value("true"))
        self.assertTrue(rg.enforce_from_value("TRUE"))
        # No trimming: the workflow expression `vars.X != 'true'` does not trim either, so a padded value
        # must not enforce (else continue-on-error would swallow a deny while the operator thinks it is on).
        for value in (None, "", "1", "yes", "false", "on", " true", "true ", "true\n", " TRUE "):
            with self.subTest(value=value):
                self.assertFalse(rg.enforce_from_value(value))

    def test_override_reason_is_collapsed_to_one_line(self):
        reason = " ".join("fix\n::error::fake annotation\n  and more".split())
        self.assertNotIn("\n", reason)
        self.assertEqual(reason, "fix ::error::fake annotation and more")

    def test_all_ok_allows_in_both_modes(self):
        for enforce in (False, True):
            allowed, lines = rg.evaluate_audit_gate([self.OK_V], enforce)
            self.assertTrue(allowed)
            self.assertFalse(any(line.startswith("::") for line in lines))

    def test_warn_mode_allows_findings_as_warnings(self):
        for verdict in (self.RED_V, self.UNKNOWN_V, self.OVERDUE_V):
            with self.subTest(state=verdict.state):
                allowed, lines = rg.evaluate_audit_gate([verdict], enforce=False)
                self.assertTrue(allowed)
                self.assertTrue(any(line.startswith("::warning::") for line in lines))

    def test_enforce_mode_denies_findings_and_read_errors(self):
        for verdict in (self.RED_V, self.UNKNOWN_V, self.OVERDUE_V):
            with self.subTest(state=verdict.state):
                allowed, lines = rg.evaluate_audit_gate([self.OK_V, verdict], enforce=True)
                self.assertFalse(allowed)
                self.assertTrue(any(line.startswith("::error::") for line in lines))

    def test_override_with_reason_allows_and_states_the_reason(self):
        allowed, lines = rg.evaluate_audit_gate([self.RED_V], enforce=True, override=True,
                                                reason="max: nightly rot known, fix in #999")
        self.assertTrue(allowed)
        self.assertTrue(any(line.startswith("OVERRIDE:") and "fix in #999" in line for line in lines))
        self.assertFalse(any(line.startswith("::error::") for line in lines))

    def test_override_without_reason_denies(self):
        for reason in ("", "   "):
            with self.subTest(reason=reason):
                allowed, lines = rg.evaluate_audit_gate([self.RED_V], enforce=True, override=True, reason=reason)
                self.assertFalse(allowed)
                self.assertTrue(any("without a reason" in line for line in lines))

    def test_override_without_enforce_is_ignored_and_logged(self):
        allowed, lines = rg.evaluate_audit_gate([self.RED_V], enforce=False, override=True, reason="x")
        self.assertTrue(allowed)
        self.assertTrue(any("override ignored" in line for line in lines))

    def test_gate_audits_exist_in_the_real_register(self):
        names = {a["name"] for a in aw.load_audits(REGISTER, REPO_ROOT)}
        self.assertTrue(set(rg.AUDIT_GATE_AUDITS) <= names)


class AuditGateRunTest(unittest.TestCase):
    """The gate end to end with a fake GitHub source: exit codes in warn and enforce mode."""

    def gate(self, runs=None, error=None, enforce=False, override=False, reason="", summary=None):
        def fake_source(repo):
            return FakeGateSource(repo, runs=runs, error=error)

        with mock.patch.object(aw, "GitHubSource", fake_source), contextlib.redirect_stdout(io.StringIO()) as out:
            code = rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=enforce, override=override,
                                  reason=reason, summary_path=summary)
        return code, out.getvalue()

    def test_green_runs_pass_in_enforce_mode(self):
        self.assertEqual(self.gate(runs=GREEN_RUNS, enforce=True)[0], 0)

    def test_warn_mode_never_blocks_findings(self):
        code, out = self.gate(runs=RED_RUNS, enforce=False)
        self.assertEqual(code, 0)
        self.assertIn("::warning::audit security-scans: red", out)

    def test_enforce_mode_denies_findings(self):
        self.assertEqual(self.gate(runs=RED_RUNS, enforce=True)[0], 1)

    def test_override_with_reason_passes_and_is_written_to_the_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = str(Path(tmp) / "summary.md")
            code, _ = self.gate(runs=RED_RUNS, enforce=True, override=True, reason="max: rot known", summary=summary)
            text = Path(summary).read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn("OVERRIDE: release allowed", text)
        self.assertIn("max: rot known", text)

    def test_override_without_reason_still_denies(self):
        self.assertEqual(self.gate(runs=RED_RUNS, enforce=True, override=True, reason="")[0], 1)

    def test_malformed_api_answer_is_a_finding_not_a_crash(self):
        error = KeyError("workflow_runs")
        self.assertEqual(self.gate(error=error, enforce=False)[0], 0)
        code, out = self.gate(error=error, enforce=True)
        self.assertEqual(code, 1)
        self.assertIn("unknown", out)

    def test_json_decode_error_in_the_client_is_caught(self):
        def broken(repo):
            raise json.JSONDecodeError("Expecting value", "", 0)

        with mock.patch.object(aw, "GitHubSource", broken), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=False), 0)
            self.assertIn("::warning::audit gate could not run (JSONDecodeError", out.getvalue())
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=True), 1)

    def test_unicode_error_while_reading_the_register_is_caught(self):
        error = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with mock.patch.object(aw, "load_audits", side_effect=error):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=False), 0)
                self.assertIn("UnicodeDecodeError", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=True), 1)

    def test_main_reads_the_variables(self):
        def fake_source(repo):
            return FakeGateSource(repo, runs=RED_RUNS)

        argv = ["audit-gate", "--repo", "o/r", "--register", str(REGISTER), "--repo-root", str(REPO_ROOT)]
        base = {"GITHUB_ACTOR": "max"}
        cases = [
            ({}, 0),  # no variables: warn only
            ({"AUDIT_GATE_ENFORCE": "true"}, 1),
            ({"AUDIT_GATE_ENFORCE": "true", "AUDIT_GATE_OVERRIDE": "true",
              "AUDIT_GATE_OVERRIDE_REASON": "nightly known"}, 0),
            ({"AUDIT_GATE_ENFORCE": "true", "AUDIT_GATE_OVERRIDE": "true"}, 1),
            ({"AUDIT_GATE_ENFORCE": "false", "AUDIT_GATE_OVERRIDE": "true",
              "AUDIT_GATE_OVERRIDE_REASON": "x"}, 0),
        ]
        for env, expected in cases:
            with self.subTest(env=env):
                with mock.patch.dict(os.environ, {**base, **env}, clear=True), \
                        mock.patch.object(aw, "GitHubSource", fake_source), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(rg.main(argv), expected)

    def test_main_never_crashes_on_a_broken_gate(self):
        with mock.patch.dict(os.environ, {"AUDIT_GATE_ENFORCE": ""}, clear=True), \
                mock.patch.object(aw, "load_audits", side_effect=ValueError("bad register")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rg.main(["audit-gate", "--repo", "o/r", "--register", str(REGISTER),
                                      "--repo-root", str(REPO_ROOT)]), 0)


class WatchdogIsolationTest(unittest.TestCase):
    """Issue #932 review: a broken watchdog never breaks verify-release or ci-status."""

    def test_gate_module_and_ci_status_load_without_the_watchdog(self):
        code = (
            "import sys\n"
            "sys.modules['audit_watchdog'] = None\n"
            "import release_gate as rg\n"
            "needs = {'gate': {'result': 'success', 'outputs': {'run-full-suite': 'true',"
            " 'scope': 'full', 'scoped-jobs': '[]'}},"
            " 'quick-checks': {'result': 'success'}}\n"
            "print('problems', rg.evaluate_ci_status(needs))\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parent,
                              capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("problems []", proc.stdout)

    def test_import_error_of_the_watchdog_warns_in_warn_mode_and_denies_in_enforce(self):
        with mock.patch.dict(sys.modules, {"audit_watchdog": None}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=False), 0)
            self.assertIn("::warning::audit gate could not run (ModuleNotFoundError", out.getvalue())
            self.assertIn("audit_watchdog", out.getvalue())
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=True), 1)

    def test_sys_exit_inside_the_gate_is_caught(self):
        with mock.patch.object(aw, "load_audits", side_effect=SystemExit(3)), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=False), 0)
            self.assertEqual(rg._audit_gate("o/r", REGISTER, REPO_ROOT, enforce=True), 1)
        self.assertIn("SystemExit", out.getvalue())


class CiStatusTest(unittest.TestCase):
    def test_full_run_green(self):
        self.assertEqual(rg.evaluate_ci_status(needs()), [])

    def test_unexpected_skip_in_full_run_fails(self):
        self.assertTrue(rg.evaluate_ci_status(needs(**{"backend-tests": "skipped"})))

    def test_deliberate_gate_skip_passes(self):
        n = needs(full="false", **{k: "skipped" for k in ("quick-checks", "docs-validation", "backend-tests")})
        self.assertEqual(rg.evaluate_ci_status(n), [])

    def test_cancelled_and_failure_fail_even_on_gate_skip(self):
        self.assertTrue(rg.evaluate_ci_status(needs(**{"docs-validation": "cancelled"})))
        self.assertTrue(rg.evaluate_ci_status(needs(full="false", **{"docs-validation": "failure"})))

    # Issue #946: scoped suite for Dependabot PRs.
    def pip(self, **results):
        n = needs(full="false", scoped=PIP_JOBS, scope="pip", **results)
        for job in ("security-checks", "migration-checks"):
            n[job] = {"result": results.get(job, "success")}
        return n

    def test_scoped_suite_green(self):
        self.assertEqual(rg.evaluate_ci_status(self.pip()), [])

    def test_scoped_job_failed_fails(self):
        self.assertTrue(rg.evaluate_ci_status(self.pip(**{"backend-tests": "failure"})))

    def test_scoped_job_unexpectedly_skipped_fails(self):
        problems = rg.evaluate_ci_status(self.pip(**{"backend-tests": "skipped"}))
        self.assertEqual(len(problems), 1)
        self.assertIn("backend-tests", problems[0])

    def test_scoped_job_unknown_to_the_pipeline_fails(self):
        n = self.pip()
        del n["migration-checks"]
        self.assertTrue(rg.evaluate_ci_status(n))

    def test_missing_scope_outputs_fail_closed(self):
        for kw in ({"scoped": MISSING}, {"scope": MISSING}, {"scoped": ""}, {"scope": ""}, {"scope": "bogus"}):
            for full in ("true", "false"):
                with self.subTest(full=full, case=repr(kw)):
                    self.assertTrue(rg.evaluate_ci_status(needs(full=full, **kw)))

    def test_invalid_scoped_output_fails(self):
        for raw in ("not json", '"backend-tests"', "[1]", '[""]'):
            with self.subTest(raw=raw):
                self.assertTrue(rg.evaluate_ci_status(needs(full="false", scoped=raw)))

    def test_scope_contradicting_full_suite_fails(self):
        self.assertTrue(rg.evaluate_ci_status(needs(full="false", scope="full")))
        self.assertTrue(rg.evaluate_ci_status(needs(full="true", scope="skip")))
        self.assertTrue(rg.evaluate_ci_status(needs(full="true", scope="pip", scoped=PIP_JOBS)))

    def test_ecosystem_scope_without_jobs_fails(self):
        self.assertTrue(rg.evaluate_ci_status(needs(full="false", scope="npm", scoped="[]")))

    def test_scoped_list_must_match_the_scope(self):
        self.assertTrue(rg.evaluate_ci_status(needs(full="false", scope="pip", scoped='["backend-tests"]')))
        self.assertTrue(rg.evaluate_ci_status(needs(full="false", scope="skip", scoped='["backend-tests"]')))

    def test_full_suite_with_scoped_list_fails(self):
        self.assertTrue(rg.evaluate_ci_status(needs(full="true", scoped='["backend-tests"]')))

    def test_missing_gate_decision_fails(self):
        n = needs()
        n["gate"]["outputs"] = {}
        self.assertTrue(rg.evaluate_ci_status(n))
        n["gate"]["result"] = "failure"
        self.assertTrue(rg.evaluate_ci_status(n))


class ReleaseWithoutCommitTest(unittest.TestCase):
    """#102: main takes no direct push, so a release is only a tag plus a GitHub release."""

    def setUp(self):
        workflow = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        blocks = re.split(r"^  ([a-z][a-z-]*):\n", workflow.split("\njobs:\n", 1)[1], flags=re.MULTILINE)
        self.jobs = dict(zip(blocks[1::2], blocks[2::2]))

    def test_plugins_neither_commit_nor_publish_a_package(self):
        config = json.loads((REPO_ROOT / ".releaserc.json").read_text(encoding="utf-8"))
        plugins = [p if isinstance(p, str) else p[0] for p in config["plugins"]]
        self.assertEqual(plugins, [
            "@semantic-release/commit-analyzer",
            "@semantic-release/release-notes-generator",
            "@semantic-release/github",
        ])

    def test_github_plugin_needs_no_issue_or_pull_request_access(self):
        config = json.loads((REPO_ROOT / ".releaserc.json").read_text(encoding="utf-8"))
        options = next(p[1] for p in config["plugins"] if p[0] == "@semantic-release/github")
        self.assertEqual(options, {"successComment": False, "failComment": False, "releasedLabels": False})

    def test_only_the_gate_and_one_release_job(self):
        self.assertEqual(list(self.jobs), ["verify-tested", "release"])

    def test_release_job_waits_for_the_gate_and_only_writes_contents(self):
        job = self.jobs["release"]
        self.assertRegex(job, r"(?m)^    needs: verify-tested$")
        permissions = re.search(r"(?m)^    permissions:\n((?:      .*\n)+)", job)
        self.assertIsNotNone(permissions)
        self.assertEqual(re.findall(r"(?m)^      ([a-z-]+: [a-z]+)", permissions[1]), ["contents: write"])


if __name__ == "__main__":
    unittest.main()
