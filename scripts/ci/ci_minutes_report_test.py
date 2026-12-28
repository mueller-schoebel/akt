"""Tests for scripts/ci/ci_minutes_report.py (issue #946). Run: python3 -m unittest scripts/ci/ci_minutes_report_test.py

No network: ``get_json`` is a fake gh that answers from a dict of paths.
"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_minutes_report as cm  # noqa: E402

REPO = "o/r"


def job(minutes_seconds: int, conclusion: str = "success", labels=("ubuntu-latest",)) -> dict:
    start = "2026-11-10T10:00:00Z"
    m, s = divmod(minutes_seconds, 60)
    return {"conclusion": conclusion, "labels": list(labels), "started_at": start,
            "completed_at": f"2026-11-10T10:{m:02d}:{s:02d}Z"}


def run(run_id: int, event: str, actor: str = "MaxNize", branch: str = "feature/x", head_repo: str = REPO,
        prs=None) -> dict:
    return {"id": run_id, "event": event, "actor": {"login": actor}, "head_branch": branch,
            "head_repository": {"full_name": head_repo}, "repository": {"full_name": REPO},
            "pull_requests": prs or []}


class FakeGh:
    """Answers gh api paths; ``routes`` maps a path prefix (without query) plus created window to data."""

    def __init__(self, workflows, runs_by_wf, jobs_by_run, fail=()):
        self.workflows, self.runs_by_wf, self.jobs_by_run, self.fail = workflows, runs_by_wf, jobs_by_run, fail
        self.calls = []

    def __call__(self, path: str):
        self.calls.append(path)
        parts = urlsplit(path)
        query = parse_qs(parts.query)
        page = int(query.get("page", ["1"])[0])
        for marker in self.fail:
            if marker in path:
                raise cm.GhError(f"HTTP 502 for {marker}")
        segs = parts.path.split("/")
        if parts.path.endswith("/actions/workflows"):
            return {"workflows": self.workflows if page == 1 else []}
        if segs[-1] == "runs":
            created = query["created"][0]
            wf_id = int(segs[-2])
            # Every run is "created" on 2026-11-10: only the window containing it answers.
            start, end = created.split("..")
            hit = start <= "2026-11-10" <= end
            return {"workflow_runs": self.runs_by_wf.get(wf_id, []) if hit and page == 1 else []}
        if segs[-1] == "jobs":
            assert query.get("filter") == ["all"], "re-runs are billed: jobs must be listed with filter=all"
            jobs = self.jobs_by_run.get(int(segs[-2]), [])
            return {"jobs": jobs[(page - 1) * cm.PER_PAGE: page * cm.PER_PAGE]}
        raise AssertionError(f"unexpected path {path}")


class JobMinutesTest(unittest.TestCase):
    def test_rounds_up_per_job(self):
        self.assertEqual(cm.job_minutes(job(61)), 2)
        self.assertEqual(cm.job_minutes(job(60)), 1)
        self.assertEqual(cm.job_minutes(job(1)), 1)

    def test_skipped_selfhosted_and_zero_are_free(self):
        self.assertEqual(cm.job_minutes(job(300, conclusion="skipped")), 0)
        self.assertEqual(cm.job_minutes(job(300, labels=("self-hosted", "audit"))), 0)
        self.assertEqual(cm.job_minutes(job(0)), 0)
        self.assertEqual(cm.job_minutes({"conclusion": "success", "labels": [], "started_at": None}), 0)

    def test_cancelled_job_still_counts(self):
        self.assertEqual(cm.job_minutes(job(125, conclusion="cancelled")), 3)


class ClassifyTest(unittest.TestCase):
    def test_sources(self):
        cases = [
            (run(1, "pull_request", actor="dependabot[bot]", branch="dependabot/npm_and_yarn/x"), "dependabot"),
            (run(2, "pull_request", actor="MaxNize", branch="dependabot/pip/x"), "dependabot"),
            (run(3, "pull_request", branch="dev"), "release-pr"),
            (run(4, "pull_request", branch="fix/y"), "feature-pr"),
            (run(5, "workflow_dispatch", actor="github-actions[bot]", branch="dev"), "nightly"),
            (run(6, "workflow_dispatch", branch="dev"), "manual"),
            (run(7, "schedule", branch="main"), "schedule"),
            (run(8, "push", branch="main"), "push"),
            (run(9, "workflow_run", branch="main"), "other"),
            (run(10, "pull_request", branch="dev", head_repo="fork/r"), "feature-pr"),
            (run(11, "pull_request", branch="dev", prs=[{"base": {"ref": "main"}}]), "release-pr"),
            (run(12, "pull_request", branch="hotfix", prs=[{"base": {"ref": "main"}}]), "release-pr"),
            (run(13, "pull_request", branch="dev", prs=[{"base": {"ref": "dev"}}]), "feature-pr"),
        ]
        for r, expected in cases:
            with self.subTest(run=r["id"]):
                self.assertEqual(cm.classify(r), expected)


class WindowsTest(unittest.TestCase):
    def test_month_covered_without_gaps(self):
        windows = cm.month_windows("2026-11")
        self.assertEqual(str(windows[0][0]), "2026-11-01")
        self.assertEqual(str(windows[-1][1]), "2026-11-30")
        for (_, end), (start, _) in zip(windows, windows[1:]):
            self.assertEqual((start - end).days, 1)
        self.assertTrue(all((e - s).days < cm.WINDOW_DAYS for s, e in windows))

    def test_december_and_february(self):
        self.assertEqual(str(cm.month_windows("2026-12")[-1][1]), "2026-12-31")
        self.assertEqual(str(cm.month_windows("2027-02")[-1][1]), "2027-02-28")


class CollectTest(unittest.TestCase):
    WORKFLOWS = [
        {"id": 1, "name": "CI Pipeline", "path": ".github/workflows/tests.yml"},
        {"id": 2, "name": "Security Scans", "path": ".github/workflows/security-scans.yml"},
        {"id": 3, "name": "Dependabot Updates", "path": "dynamic/dependabot/dependabot-updates"},
    ]

    def fake(self, fail=()):
        runs = {
            1: [run(10, "pull_request", actor="dependabot[bot]", branch="dependabot/npm_and_yarn/a"),
                run(11, "pull_request", branch="dev"), run(12, "pull_request", branch="feat/z")],
            2: [run(20, "schedule", branch="main")],
            3: [run(30, "dynamic", actor="dependabot[bot]")],
        }
        jobs = {
            10: [job(600), job(30, conclusion="skipped")],
            11: [job(61), job(61)],
            12: [job(5)],
            20: [job(120), job(600, labels=("self-hosted", "audit"))],
            30: [job(900)],
        }
        return FakeGh(self.WORKFLOWS, runs, jobs, fail)

    def test_minutes_per_workflow_and_source(self):
        report = cm.collect(REPO, "2026-11", self.fake())
        self.assertEqual(report["minutes"], {
            "CI Pipeline": {"dependabot": 10, "release-pr": 4, "feature-pr": 1},
            "Security Scans": {"schedule": 2},
        })
        self.assertEqual(report["runs"]["CI Pipeline"], {"dependabot": 1, "release-pr": 1, "feature-pr": 1})
        self.assertEqual(report["errors"], [])

    def test_dynamic_workflows_are_not_queried(self):
        fake = self.fake()
        cm.collect(REPO, "2026-11", fake)
        self.assertFalse(any("/workflows/3/" in c for c in fake.calls))

    def test_paginates_jobs(self):
        fake = self.fake()
        fake.jobs_by_run[12] = [job(5)] * (cm.PER_PAGE + 3)
        report = cm.collect(REPO, "2026-11", fake)
        self.assertEqual(report["minutes"]["CI Pipeline"]["feature-pr"], cm.PER_PAGE + 3)

    def test_api_errors_are_tolerated_and_reported(self):
        report = cm.collect(REPO, "2026-11", self.fake(fail=("/runs/11/jobs",)))
        self.assertEqual(report["minutes"]["CI Pipeline"], {"dependabot": 10, "feature-pr": 1})
        self.assertEqual(len(report["errors"]), 1)
        self.assertIn("run 11", report["errors"][0])

    def test_one_transient_error_is_retried(self):
        fake = self.fake()
        real, failed = fake.__call__, []

        def flaky(path):
            if "/runs/11/jobs" in path and not failed:
                failed.append(path)
                raise cm.GhError("HTTP 502")
            return real(path)

        report = cm.collect(REPO, "2026-11", flaky)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["minutes"]["CI Pipeline"]["release-pr"], 4)

    def test_workflow_listing_failure_gives_empty_report(self):
        report = cm.collect(REPO, "2026-11", self.fake(fail=("actions/workflows?",)))
        self.assertEqual(report["minutes"], {})
        self.assertEqual(len(report["errors"]), 1)


class MainTest(unittest.TestCase):
    def test_markdown_output(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cm.main(["--month", "2026-11", "--repo", REPO], CollectTest().fake())
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("| CI Pipeline | 15 | 3 |", text)
        self.assertIn("**Total: 17 min**", text)
        self.assertNotIn("WARNING", text)

    def test_warning_and_exit_1_when_calls_failed(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cm.main(["--month", "2026-11", "--repo", REPO], CollectTest().fake(fail=("/runs/20/jobs",)))
        self.assertIn("WARNING: 1 API call(s) failed", out.getvalue())
        self.assertEqual(code, 1)

    def test_json_output(self):
        out = io.StringIO()
        with redirect_stdout(out):
            cm.main(["--month", "2026-11", "--repo", REPO, "--json"], CollectTest().fake())
        self.assertEqual(json.loads(out.getvalue())["minutes"]["Security Scans"], {"schedule": 2})

    def test_bad_month_is_a_usage_error(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            cm.main(["--month", "11/2026"], CollectTest().fake())


if __name__ == "__main__":
    unittest.main()
