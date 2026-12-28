import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_watchdog as aw

REPO_ROOT = Path(__file__).resolve().parents[2]
REPO = "owner/repo"
NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
TECH_DEBT_TITLE = "docs(process): add tech-debt audit report 2026-12-01"
TECH_DEBT_REGEX = r"docs\(process\): add tech-debt audit report \d{4}-\d{2}-\d{2}"
# Verbatim GitHub annotation of the scheduled runs of 2026-11-30 that never started.
NOT_STARTED_NOTE = (
    "The job was not started because recent account payments have failed or your spending "
    "limit needs to be increased. Please check the 'Billing & plans' section in your settings"
)


def iso(delta: timedelta) -> str:
    return (NOW - delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(age: timedelta, conclusion="success", event="schedule", branch="main", status="completed",
        jobs=None, run_id=1, attempt=1) -> dict:
    """A normalized run, as GitHubSource.workflow_runs returns it."""
    return {
        "id": run_id, "event": event, "branch": branch, "status": status, "conclusion": conclusion,
        "attempts": attempt, "job_attempt": None, "rerun_conclusion": None, "started_at": iso(age),
        "url": f"https://example.test/runs/{run_id}", "jobs": jobs,
    }


def raw_run(age: timedelta, conclusion="success", event="schedule", branch="main", run_id=1, attempt=1,
            created_age=None) -> dict:
    """The GitHub API shape of a run."""
    return {
        "id": run_id, "event": event, "head_branch": branch, "status": "completed", "conclusion": conclusion,
        "run_attempt": attempt, "run_started_at": iso(age), "created_at": iso(created_age or age),
        "html_url": f"https://example.test/runs/{run_id}",
    }


def job(name: str, conclusion: str = "failure", steps: int = 0, annotations=()) -> dict:
    return {"name": name, "conclusion": conclusion, "steps": steps, "annotations": list(annotations)}


def workflow_audit(max_age_days: int = 8, gate: int | None = None, name: str = "security-scans") -> dict:
    return {"name": name, "source": "workflow", "workflow": f"{name}.yml", "max_age_days": max_age_days,
            "gate_max_age_days": gate or max_age_days}


def branch_audit(max_age_days: int = 8, title_regex: str = TECH_DEBT_REGEX) -> dict:
    return {"name": "tech-debt-routine", "source": "branch", "head_glob": "audit/*-tech-debt",
            "max_age_days": max_age_days, "author": "MaxNize", "title_regex": title_regex}


def pr(number: int, head_ref: str, age: timedelta, **kw) -> dict:
    """A normalized PR, as GitHubSource.pull_requests returns it."""
    base = {"number": number, "head_ref": head_ref, "head_repo": REPO, "base_ref": "dev", "author": "MaxNize",
            "title": TECH_DEBT_TITLE, "state": "open", "merged": False, "created_at": iso(age),
            "url": f"https://example.test/pr/{number}"}
    base.update(kw)
    return base


def raw_pr(number: int, head_ref: str, age: timedelta, head_repo=REPO, base="dev", author="MaxNize",
           title=TECH_DEBT_TITLE, state="open", merged_at=None) -> dict:
    return {
        "number": number,
        "head": {"ref": head_ref, "repo": {"full_name": head_repo} if head_repo else None},
        "base": {"ref": base},
        "user": {"login": author},
        "title": title,
        "state": state,
        "merged_at": merged_at,
        "created_at": iso(age),
        "html_url": f"https://example.test/pr/{number}",
    }


class FakeApi:
    """Answers gh api paths from simulated data. It filters runs by the event parameter like GitHub."""

    def __init__(self, raw_runs=(), raw_pulls=(), jobs=None, annotations=None, first_attempts=None):
        # raw_runs: a list (all workflows) or a dict {workflow file: list}.
        # first_attempts: {run id: {"conclusion", "run_started_at"}} answered for .../attempts/1.
        self.first_attempts = first_attempts or {}
        self.raw_runs = raw_runs if isinstance(raw_runs, dict) else list(raw_runs)
        self.raw_pulls = list(raw_pulls)
        self.jobs = {k.lstrip("/"): v for k, v in (jobs or {}).items()}
        self.annotations = {k.lstrip("/"): v for k, v in (annotations or {}).items()}
        self.paths: list[str] = []

    def __call__(self, path: str):
        self.paths.append(path)
        url = urlsplit(path)
        route = url.path.lstrip("/")
        query = parse_qs(url.query)
        if route.endswith("/runs") and "/workflows/" in route:
            workflow = route.split("/workflows/")[1].split("/")[0]
            rows = self.raw_runs.get(workflow, []) if isinstance(self.raw_runs, dict) else self.raw_runs
            events = query.get("event")
            rows = [r for r in rows if not events or r["event"] == events[0]]
            return {"workflow_runs": rows[: int(query.get("per_page", ["30"])[0])]}
        if route.endswith("/pulls"):
            per_page = int(query["per_page"][0])
            page = int(query["page"][0])
            return self.raw_pulls[(page - 1) * per_page: page * per_page]
        if route.endswith("/attempts/1"):
            run_id = int(route.split("/runs/")[1].split("/")[0])
            if run_id in self.first_attempts:
                return self.first_attempts[run_id]
            raise aw.GhError("HTTP 404: Not Found")
        if route.endswith("/jobs"):
            return {"jobs": self.jobs.get(route, [])}
        if route in self.annotations:
            value = self.annotations[route]
            if isinstance(value, Exception):
                raise value
            return value
        raise aw.GhError("HTTP 404: Not Found")


class FakeSource(aw.GitHubSource):
    """GitHubSource over FakeApi with an in-memory issue list."""

    def __init__(self, api: FakeApi, issues=()):
        super().__init__(REPO, get_json=api)
        self.issues = list(issues)

    def open_issues(self):
        return list(self.issues)


class ParseRegisterTest(unittest.TestCase):
    def test_items_fields_and_quotes(self):
        text = (
            "# comment\naudits:\n  - name: a\n    source: branch\n    head_glob: \"audit/*-x\"\n"
            "    max_age_days: 8\n    title_regex: '^docs$'\n"
        )
        entries = aw.parse_register(text)
        self.assertEqual(entries, [{"name": "a", "source": "branch", "head_glob": "audit/*-x",
                                    "max_age_days": "8", "title_regex": "^docs$"}])

    def test_unknown_line_rejected(self):
        with self.assertRaises(aw.RegisterError):
            aw.parse_register("audits:\n  - name: a\n  stray: 1\n")

    def test_field_before_item_rejected(self):
        with self.assertRaises(aw.RegisterError):
            aw.parse_register("audits:\n    name: a\n")

    def test_missing_root_key_rejected(self):
        with self.assertRaises(aw.RegisterError):
            aw.parse_register("  - name: a\n")

    def test_duplicate_field_rejected(self):
        with self.assertRaises(aw.RegisterError):
            aw.parse_register("audits:\n  - name: a\n    name: b\n")


class ValidateRegisterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / aw.WORKFLOW_DIR).mkdir(parents=True)
        (self.root / aw.WORKFLOW_DIR / "sched.yml").write_text("on:\n  schedule:\n    - cron: '1 1 * * *'\n")
        (self.root / aw.WORKFLOW_DIR / "push-only.yml").write_text("on:\n  push:\njobs: {}\n")

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, *entries):
        return aw.validate_entries(list(entries), self.root)[1]

    def workflow_entry(self, **overrides):
        entry = {"name": "a", "source": "workflow", "workflow": "sched.yml", "max_age_days": "8"}
        entry.update(overrides)
        return entry

    def branch_entry(self, **overrides):
        entry = {"name": "b", "source": "branch", "head_glob": "audit/*", "max_age_days": "8", "author": "MaxNize"}
        entry.update(overrides)
        return entry

    def test_valid_entries_have_no_problems(self):
        audits, problems = aw.validate_entries([self.workflow_entry(), self.branch_entry()], self.root)
        self.assertEqual(problems, [])
        self.assertEqual(audits[0]["gate_max_age_days"], 8)

    def test_gate_age_defaults_to_watchdog_age_and_can_differ(self):
        audits, _ = aw.validate_entries([self.workflow_entry(gate_max_age_days="2")], self.root)
        self.assertEqual((audits[0]["max_age_days"], audits[0]["gate_max_age_days"]), (8, 2))

    def test_unknown_field_rejected(self):
        self.assertTrue(self.problems(self.workflow_entry(token="ghp_x")))

    def test_field_of_other_source_rejected(self):
        self.assertTrue(self.problems(self.workflow_entry(head_glob="audit/*")))
        self.assertTrue(self.problems(self.branch_entry(workflow="sched.yml")))
        self.assertTrue(self.problems(self.branch_entry(gate_max_age_days="2")))

    def test_branch_entry_needs_glob_and_author(self):
        self.assertTrue(self.problems(self.branch_entry(author="")))
        self.assertTrue(self.problems({"name": "b", "source": "branch", "max_age_days": "8", "author": "MaxNize"}))

    def test_author_and_title_regex_checked(self):
        self.assertTrue(self.problems(self.branch_entry(author="bad name!")))
        self.assertTrue(self.problems(self.branch_entry(title_regex="(unclosed")))
        self.assertEqual(self.problems(self.branch_entry(title_regex=TECH_DEBT_REGEX)), [])

    def test_missing_workflow_file_rejected(self):
        self.assertTrue(self.problems(self.workflow_entry(workflow="nope.yml")))

    def test_workflow_without_schedule_rejected(self):
        self.assertTrue(self.problems(self.workflow_entry(workflow="push-only.yml")))

    def test_max_age_bounds(self):
        for bad in ("0", "61", "abc", ""):
            with self.subTest(max_age=bad):
                self.assertTrue(self.problems(self.workflow_entry(max_age_days=bad)))
        self.assertEqual(self.problems(self.workflow_entry(max_age_days="60")), [])

    def test_bad_source_name_and_duplicates_rejected(self):
        self.assertTrue(self.problems(self.workflow_entry(source="cron")))
        self.assertTrue(self.problems(self.workflow_entry(name="Bad Name")))
        self.assertTrue(self.problems(self.workflow_entry(), self.workflow_entry()))

    def test_real_register_is_valid(self):
        audits = aw.load_audits(REPO_ROOT / aw.DEFAULT_REGISTER, REPO_ROOT)
        self.assertEqual(
            [a["name"] for a in audits],
            ["security-scans", "trend-report", "token-expiry", "nightly-full", "tech-debt-routine"],
        )
        by_name = {a["name"]: a for a in audits}
        self.assertEqual(by_name["nightly-full"]["max_age_days"], 8)  # weekly since #946
        self.assertEqual(by_name["tech-debt-routine"]["author"], "MaxNize")


class DecideWorkflowTest(unittest.TestCase):
    def decide(self, runs, max_age_days=8, audit=None):
        return aw.decide_workflow(audit or workflow_audit(max_age_days), runs, NOW, max_age_days)

    def test_no_runs_is_overdue(self):
        self.assertEqual(self.decide([]).state, aw.OVERDUE)

    def test_push_and_pull_request_runs_do_not_count(self):
        runs = [run(timedelta(hours=1), event="push"), run(timedelta(hours=1), event="pull_request")]
        self.assertEqual(self.decide(runs).state, aw.OVERDUE)

    def test_manual_dispatch_on_main_does_not_count(self):
        runs = [run(timedelta(hours=1), event="workflow_dispatch")]
        self.assertEqual(self.decide(runs).state, aw.OVERDUE)

    def test_schedule_run_on_a_feature_branch_does_not_count(self):
        self.assertEqual(self.decide([run(timedelta(hours=1), branch="feature/x")]).state, aw.OVERDUE)

    def test_in_progress_run_is_ignored_for_the_heartbeat(self):
        runs = [run(timedelta(hours=1), conclusion=None, status="in_progress"), run(timedelta(days=3), run_id=2)]
        verdict = self.decide(runs)
        self.assertEqual(verdict.state, aw.OK)
        self.assertIn("3.0 Tagen", verdict.reason)

    def test_age_limit_is_inclusive(self):
        self.assertEqual(self.decide([run(timedelta(days=8))]).state, aw.OK)

    def test_one_second_over_the_limit_is_overdue(self):
        verdict = self.decide([run(timedelta(days=8, seconds=1))])
        self.assertEqual(verdict.state, aw.OVERDUE)
        self.assertIn("erlaubt sind 8", verdict.reason)

    def test_gate_limit_is_applied_separately(self):
        three_days = [run(timedelta(days=3))]
        self.assertEqual(self.decide(three_days, max_age_days=2).state, aw.OVERDUE)
        self.assertEqual(self.decide(three_days, max_age_days=8).state, aw.OK)

    def test_newest_scheduled_run_decides(self):
        runs = [run(timedelta(days=30), run_id=1), run(timedelta(days=2), run_id=2)]
        self.assertEqual(self.decide(runs).state, aw.OK)

    def test_failed_latest_run_is_red(self):
        verdict = self.decide([run(timedelta(days=1), conclusion="failure")])
        self.assertEqual((verdict.state, verdict.reason), (aw.RED, "letzter Lauf: failure"))

    def test_newest_red_beats_older_green(self):
        runs = [run(timedelta(days=5), run_id=1), run(timedelta(days=1), conclusion="failure", run_id=2)]
        self.assertEqual(self.decide(runs).state, aw.RED)

    def test_never_started_jobs_are_red_with_reason(self):
        jobs = [job("Backend audit (pip-audit + Bandit)", annotations=[NOT_STARTED_NOTE]),
                job("Secret Scan (gitleaks)", annotations=[NOT_STARTED_NOTE])]
        verdict = self.decide([run(timedelta(days=1), conclusion="failure", jobs=jobs)])
        self.assertEqual(verdict.state, aw.RED)
        self.assertIn("Jobs nie gestartet", verdict.reason)
        self.assertIn("Backend audit", verdict.reason)
        self.assertIn("Abrechnung oder Ausgabenlimit", verdict.reason)

    def test_never_started_without_annotation_is_still_red(self):
        verdict = self.decide([run(timedelta(days=1), conclusion="failure", jobs=[job("check")])])
        self.assertEqual(verdict.state, aw.RED)
        self.assertIn("keine Ursache", verdict.reason)

    def test_skipped_and_running_jobs_are_not_never_started(self):
        jobs = [job("optional", conclusion="skipped"), job("ran", conclusion="failure", steps=4)]
        verdict = self.decide([run(timedelta(days=1), conclusion="failure", jobs=jobs)])
        self.assertEqual(verdict.reason, "letzter Lauf: failure")

    def test_many_never_started_jobs_are_shortened(self):
        jobs = [job(f"job {i}") for i in range(5)]
        self.assertIn("und 2 weitere", self.decide([run(timedelta(days=1), conclusion="failure", jobs=jobs)]).reason)

    def test_other_conclusions_are_red(self):
        for conclusion in ("cancelled", "timed_out", "startup_failure"):
            with self.subTest(conclusion=conclusion):
                self.assertEqual(self.decide([run(timedelta(days=1), conclusion=conclusion)]).state, aw.RED)

    def test_stale_red_run_is_overdue_and_says_why(self):
        verdict = self.decide([run(timedelta(days=9), conclusion="failure")])
        self.assertEqual(verdict.state, aw.OVERDUE)
        self.assertIn("der letzte Lauf war failure", verdict.reason)


class DecideBranchTest(unittest.TestCase):
    def decide(self, pulls, audit=None):
        return aw.decide_branch(audit or branch_audit(), pulls, NOW, REPO)

    def test_no_matching_pr_is_overdue(self):
        self.assertEqual(self.decide([pr(803, "audit/2026-11-privacy", timedelta(days=1))]).state, aw.OVERDUE)

    def test_newest_matching_pr_decides(self):
        pulls = [pr(931, "audit/2026-12-tech-debt", timedelta(days=1)),
                 pr(900, "audit/2026-11-tech-debt", timedelta(days=20)),
                 pr(950, "feature/other", timedelta(hours=1))]
        verdict = self.decide(pulls)
        self.assertEqual(verdict.state, aw.OK)
        self.assertIn("#931", verdict.reason)

    def test_branch_age_limit_is_inclusive(self):
        self.assertEqual(self.decide([pr(1, "audit/a-tech-debt", timedelta(days=8))]).state, aw.OK)
        self.assertEqual(self.decide([pr(1, "audit/a-tech-debt", timedelta(days=8, seconds=1))]).state, aw.OVERDUE)

    def test_fork_and_deleted_fork_prs_do_not_count(self):
        pulls = [pr(1, "audit/a-tech-debt", timedelta(hours=1), head_repo="attacker/fork"),
                 pr(2, "audit/b-tech-debt", timedelta(hours=1), head_repo=None)]
        self.assertEqual(self.decide(pulls).state, aw.OVERDUE)

    def test_prs_against_main_do_not_count(self):
        self.assertEqual(self.decide([pr(1, "audit/a-tech-debt", timedelta(hours=1), base_ref="main")]).state,
                         aw.OVERDUE)

    def test_closed_unmerged_prs_do_not_count_but_merged_ones_do(self):
        closed = pr(1, "audit/a-tech-debt", timedelta(hours=1), state="closed", merged=False)
        merged = pr(2, "audit/b-tech-debt", timedelta(hours=2), state="closed", merged=True)
        verdict = self.decide([closed, merged])
        self.assertEqual(verdict.state, aw.OK)
        self.assertIn("#2", verdict.reason)

    def test_other_author_does_not_count_and_login_case_is_ignored(self):
        self.assertEqual(self.decide([pr(1, "audit/a-tech-debt", timedelta(hours=1), author="someone")]).state,
                         aw.OVERDUE)
        self.assertEqual(self.decide([pr(2, "audit/a-tech-debt", timedelta(hours=1), author="maxnize")]).state,
                         aw.OK)

    def test_title_regex_filters_prs(self):
        pulls = [pr(1, "audit/a-tech-debt", timedelta(hours=1), title="chore: unrelated")]
        self.assertEqual(self.decide(pulls).state, aw.OVERDUE)


class GitHubSourceTest(unittest.TestCase):
    def test_workflow_query_is_filtered_on_the_server(self):
        api = FakeApi()
        aw.GitHubSource(REPO, get_json=api).workflow_runs("security-scans.yml")
        query = parse_qs(urlsplit(api.paths[0]).query)
        self.assertEqual(query["event"], ["schedule"])
        self.assertEqual(query["branch"], ["main"])
        self.assertEqual(query["status"], ["completed"])
        self.assertLessEqual(int(query["per_page"][0]), 20)

    def test_page_of_push_runs_does_not_hide_the_schedule_run(self):
        flood = [raw_run(timedelta(hours=i), event="push", run_id=100 + i) for i in range(60)]
        schedule = raw_run(timedelta(days=2), run_id=7)
        api = FakeApi(raw_runs=flood + [schedule])
        found = aw.GitHubSource(REPO, get_json=api).workflow_runs("security-scans.yml")
        self.assertEqual([r["id"] for r in found], [7])
        self.assertEqual(aw.latest_heartbeat(found)["id"], 7)

    def test_client_side_filter_still_ignores_non_heartbeat_runs(self):
        mixed = [run(timedelta(hours=1), event="push", run_id=1), run(timedelta(days=2), run_id=2)]
        self.assertEqual(aw.latest_heartbeat(mixed)["id"], 2)

    def test_run_normalization_uses_the_attempt_start(self):
        api = FakeApi(raw_runs=[raw_run(timedelta(days=1), created_age=timedelta(days=9), run_id=3)])
        found = aw.GitHubSource(REPO, get_json=api).workflow_runs("security-scans.yml")
        self.assertEqual(found[0]["started_at"], iso(timedelta(days=1)))
        self.assertEqual(found[0]["attempts"], 1)
        self.assertEqual(aw.decide_workflow(workflow_audit(), found, NOW, 8).state, aw.OK)

    def test_missing_workflow_on_main_is_an_empty_list(self):
        def not_on_main(path):
            raise aw.GhError("gh: Not Found (HTTP 404)")

        self.assertEqual(aw.GitHubSource(REPO, get_json=not_on_main).workflow_runs("nightly-full.yml"), [])

    def test_other_api_errors_are_not_hidden(self):
        def server_error(path):
            raise aw.GhError("HTTP 500: boom")

        with self.assertRaises(aw.GhError):
            aw.GitHubSource(REPO, get_json=server_error).workflow_runs("nightly-full.yml")

    def test_annotations_only_for_failed_jobs_without_steps(self):
        jobs_path = f"/repos/{REPO}/actions/runs/7/jobs"
        api = FakeApi(
            jobs={jobs_path: [
                {"id": 70, "name": "gitleaks", "conclusion": "failure", "steps": []},
                {"id": 71, "name": "ran", "conclusion": "failure", "steps": [{"name": "s"}]},
            ]},
            annotations={f"/repos/{REPO}/check-runs/70/annotations": [{"message": NOT_STARTED_NOTE}]},
        )
        jobs = aw.GitHubSource(REPO, get_json=api).run_jobs(7)
        self.assertEqual(jobs[0]["annotations"], [NOT_STARTED_NOTE])
        self.assertEqual(jobs[1]["annotations"], [])
        self.assertFalse(any("check-runs/71" in p for p in api.paths))

    def test_missing_checks_permission_keeps_red_without_reason(self):
        api = FakeApi(
            jobs={f"/repos/{REPO}/actions/runs/7/jobs": [{"id": 70, "name": "gitleaks", "conclusion": "failure",
                                                          "steps": []}]},
            annotations={f"/repos/{REPO}/check-runs/70/annotations": aw.GhError("HTTP 403: Forbidden")},
        )
        jobs = aw.GitHubSource(REPO, get_json=api).run_jobs(7)
        self.assertEqual(jobs[0]["annotations"], [])
        self.assertEqual(jobs[0]["steps"], 0)

    def test_run_jobs_or_none_swallows_api_errors(self):
        def broken(path):
            raise aw.GhError("HTTP 500: boom")

        self.assertIsNone(aw.GitHubSource(REPO, get_json=broken).run_jobs_or_none(9))

    def test_pull_requests_are_paged_and_stop_at_the_window(self):
        pulls = [raw_pr(i, "audit/x-tech-debt", timedelta(hours=i)) for i in range(1, 151)]
        pulls.append(raw_pr(999, "audit/x-tech-debt", timedelta(days=30)))  # older than the window
        api = FakeApi(raw_pulls=pulls)
        found = aw.GitHubSource(REPO, get_json=api).pull_requests(since=NOW - timedelta(days=8))
        self.assertEqual(len(found), 150)
        self.assertNotIn(999, [p["number"] for p in found])
        self.assertEqual(len(api.paths), 2)  # page 1 full, page 2 short: no third request

    def test_pull_requests_are_capped(self):
        pulls = [raw_pr(i, "audit/x-tech-debt", timedelta(minutes=i)) for i in range(1, 1000)]
        api = FakeApi(raw_pulls=pulls)
        found = aw.GitHubSource(REPO, get_json=api).pull_requests(since=NOW - timedelta(days=365))
        self.assertEqual(len(api.paths), aw.PR_MAX_PAGES)
        self.assertEqual(len(found), aw.PR_MAX_PAGES * aw.PR_PAGE_SIZE)

    def test_pull_request_normalization_keeps_fork_and_author_facts(self):
        api = FakeApi(raw_pulls=[raw_pr(5, "audit/a-tech-debt", timedelta(hours=1), head_repo="x/fork", author=None)])
        found = aw.GitHubSource(REPO, get_json=api).pull_requests(since=NOW - timedelta(days=8))
        self.assertEqual((found[0]["head_repo"], found[0]["author"]), ("x/fork", ""))

    def test_open_issues_are_paginated_and_exclude_pull_requests(self):
        # gh --paginate --jq '.[]' prints one issue per value across all pages; no --slurp (gh 2.45 on the host).
        page_1 = json.dumps({"number": 1, "title": "a", "body": "x", "user": {"login": "github-actions[bot]"}})
        page_2 = json.dumps({"number": 2, "title": "b", "body": None, "user": None, "pull_request": {}}) + "\n" + \
            json.dumps({"number": 3, "title": "c", "body": "y", "user": {"login": "someone"}}, indent=2)
        with mock.patch.object(aw, "_run_gh", return_value=page_1 + "\n" + page_2 + "\n") as run_gh:
            issues = aw.GitHubSource(REPO).open_issues()
        args = run_gh.call_args.args[0]
        self.assertEqual(args[:4], ["api", "--paginate", "--jq", ".[]"])
        self.assertNotIn("--slurp", args)
        self.assertEqual([i["number"] for i in issues], [1, 3])
        self.assertEqual(issues[1]["author"], "someone")

    def test_open_issues_without_any_issue_is_an_empty_list(self):
        with mock.patch.object(aw, "_run_gh", return_value=""):
            self.assertEqual(aw.GitHubSource(REPO).open_issues(), [])

    def test_open_issues_failing_page_is_an_error_not_a_partial_list(self):
        with mock.patch.object(aw, "_run_gh", side_effect=aw.GhError("HTTP 500: boom")), \
                self.assertRaises(aw.GhError):
            aw.GitHubSource(REPO).open_issues()


class CollectVerdictsTest(unittest.TestCase):
    def test_read_error_is_unknown_never_ok(self):
        def failing(path):
            raise aw.GhError("HTTP 500: boom")

        verdicts = aw.collect_verdicts([workflow_audit()], NOW, aw.GitHubSource(REPO, get_json=failing))
        self.assertEqual(verdicts[0].state, aw.UNKNOWN)
        self.assertIn("boom", verdicts[0].reason)

    def test_malformed_answer_is_unknown_not_a_crash_and_others_still_run(self):
        api = FakeApi(raw_runs=[])

        def malformed_then_good(path):
            if "security-scans" in path:
                return {"unexpected": True}
            return api(path)

        verdicts = aw.collect_verdicts(
            [workflow_audit(), workflow_audit(name="trend-report")], NOW,
            aw.GitHubSource(REPO, get_json=malformed_then_good))
        self.assertEqual(verdicts[0].state, aw.UNKNOWN)
        self.assertIn("KeyError", verdicts[0].reason)
        self.assertEqual(verdicts[1].state, aw.OVERDUE)

    def test_run_jobs_are_read_only_for_the_latest_red_run(self):
        api = FakeApi(
            raw_runs=[raw_run(timedelta(days=1), conclusion="failure", run_id=2),
                      raw_run(timedelta(days=7), conclusion="success", run_id=1)],
            jobs={f"/repos/{REPO}/actions/runs/2/jobs": [{"id": 5, "name": "j", "conclusion": "failure",
                                                          "steps": []}]},
            annotations={f"/repos/{REPO}/check-runs/5/annotations": [{"message": NOT_STARTED_NOTE}]},
        )
        verdicts = aw.collect_verdicts([workflow_audit()], NOW, aw.GitHubSource(REPO, get_json=api))
        self.assertEqual(verdicts[0].state, aw.RED)
        self.assertEqual(sum("/actions/runs/2/jobs" in p for p in api.paths), 1)
        self.assertNotIn("/actions/runs/1/jobs", " ".join(api.paths))
        self.assertIn("Abrechnung", verdicts[0].reason)

    def test_manual_runs_are_extra_information_only(self):
        api = FakeApi(raw_runs=[raw_run(timedelta(days=12), run_id=1),
                                raw_run(timedelta(hours=2), event="workflow_dispatch", run_id=9)])
        verdicts = aw.collect_verdicts([workflow_audit()], NOW, aw.GitHubSource(REPO, get_json=api))
        self.assertEqual(verdicts[0].state, aw.OVERDUE)
        self.assertIn("Manuelle Läufe zählen nicht", verdicts[0].reason)

    def test_gate_mode_uses_the_gate_age_and_no_manual_note(self):
        api = FakeApi(raw_runs=[raw_run(timedelta(days=3))])
        audits = [workflow_audit(max_age_days=8, gate=2)]
        self.assertEqual(aw.collect_verdicts(audits, NOW, aw.GitHubSource(REPO, get_json=api))[0].state, aw.OK)
        gate = aw.collect_verdicts(audits, NOW, aw.GitHubSource(REPO, get_json=api), gate=True)
        self.assertEqual(gate[0].state, aw.OVERDUE)
        self.assertNotIn("Manuelle", gate[0].reason)

    def test_branch_audit_uses_the_pull_request_window(self):
        api = FakeApi(raw_pulls=[raw_pr(931, "audit/2026-12-tech-debt", timedelta(days=1))])
        verdicts = aw.collect_verdicts([branch_audit()], NOW, aw.GitHubSource(REPO, get_json=api))
        self.assertEqual(verdicts[0].state, aw.OK)


class PlanActionsTest(unittest.TestCase):
    def issue(self, number, name="trend-report", state="red", reason="letzter Lauf: failure",
              reported=f"{NOW:%Y-%m-%d}", author=aw.BOT_LOGIN, title=None):
        body = (aw.MARKER_FMT.format(name=name) + "\n"
                + aw.STATE_FMT.format(state=state, digest=aw._digest(reason), day=reported) + "\n")
        return {"number": number, "title": title or aw.ISSUE_TITLE_PREFIX + name, "body": body, "author": author}

    def plan(self, verdicts, issues=()):
        return aw.plan_actions(verdicts, list(issues), NOW)

    def test_new_problem_creates_an_issue_with_marker_and_code_wrapped_reason(self):
        actions = self.plan([aw.Verdict("trend-report", aw.RED, "letzter Lauf: @someone failure")])
        self.assertEqual([a.kind for a in actions], ["create"])
        self.assertIn("<!-- audit-watchdog:trend-report -->", actions[0].body)
        self.assertIn("`letzter Lauf: @someone failure`", actions[0].body)

    def test_unknown_never_opens_a_new_issue(self):
        self.assertEqual(self.plan([aw.Verdict("trend-report", aw.UNKNOWN, "read failed")]), [])

    def test_unknown_comments_on_an_existing_issue(self):
        actions = self.plan([aw.Verdict("trend-report", aw.UNKNOWN, "read failed")], [self.issue(41)])
        self.assertEqual([(a.kind, a.number) for a in actions], [("comment", 41), ("edit", 41)])

    def test_unchanged_problem_inside_the_week_is_silent(self):
        recent = (NOW - timedelta(days=2)).strftime("%Y-%m-%d")
        verdict = aw.Verdict("trend-report", aw.RED, "letzter Lauf: failure")
        self.assertEqual(self.plan([verdict], [self.issue(41, reported=recent)]), [])

    def test_unchanged_problem_is_reported_weekly(self):
        old = (NOW - timedelta(days=7)).strftime("%Y-%m-%d")
        verdict = aw.Verdict("trend-report", aw.RED, "letzter Lauf: failure")
        self.assertEqual([a.kind for a in self.plan([verdict], [self.issue(41, reported=old)])], ["comment", "edit"])

    def test_changed_reason_or_state_is_reported_at_once(self):
        recent = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
        new_reason = aw.Verdict("trend-report", aw.RED, "Jobs nie gestartet: x")
        self.assertEqual([a.kind for a in self.plan([new_reason], [self.issue(41, reported=recent)])],
                         ["comment", "edit"])
        new_state = aw.Verdict("trend-report", aw.OVERDUE, "letzter Lauf: failure")
        self.assertEqual([a.kind for a in self.plan([new_state], [self.issue(41, reported=recent)])],
                         ["comment", "edit"])

    def test_recovery_comments_and_closes(self):
        actions = self.plan([aw.Verdict("trend-report", aw.OK, "fine")], [self.issue(41)])
        self.assertEqual([(a.kind, a.number) for a in actions], [("comment", 41), ("close", 41)])

    def test_ok_without_issue_does_nothing(self):
        self.assertEqual(self.plan([aw.Verdict("trend-report", aw.OK, "fine")]), [])

    def test_duplicates_are_closed_and_the_oldest_is_kept(self):
        issues = [self.issue(60), self.issue(41)]
        actions = self.plan([aw.Verdict("trend-report", aw.RED, "letzter Lauf: failure")], issues)
        self.assertEqual([(a.kind, a.number) for a in actions if a.kind == "close"], [("close", 60)])
        self.assertNotIn(41, [a.number for a in actions if a.kind == "close"])

    def test_human_issue_with_the_same_title_is_not_managed(self):
        human = self.issue(9, author="someone")
        self.assertEqual([a.kind for a in self.plan([aw.Verdict("trend-report", aw.RED, "r")], [human])], ["create"])

    def test_bot_issue_without_marker_or_with_another_marker_is_not_managed(self):
        no_marker = {"number": 8, "title": "Audit überfällig: trend-report", "body": "x", "author": aw.BOT_LOGIN}
        other = self.issue(7, name="token-expiry")
        actions = self.plan([aw.Verdict("trend-report", aw.RED, "r")], [no_marker, other])
        self.assertEqual([a.kind for a in actions], ["create"])


class ReRunTest(unittest.TestCase):
    """A re-run is judged by its first attempt; the re-run's own result is information only."""

    def verdict(self, raw_runs, first_attempts, max_age=8):
        api = FakeApi(raw_runs=raw_runs, first_attempts=first_attempts)
        return aw.collect_verdicts([workflow_audit(max_age_days=max_age)], NOW, aw.GitHubSource(REPO, get_json=api))[0]

    @staticmethod
    def first(age, conclusion):
        return {"conclusion": conclusion, "run_started_at": iso(age)}

    def test_red_first_attempt_stays_red_after_a_green_rerun(self):
        v = self.verdict([raw_run(timedelta(hours=2), conclusion="success", run_id=5, attempt=2)],
                         {5: self.first(timedelta(days=1), "failure")})
        self.assertEqual(v.state, aw.RED)
        self.assertIn("Re-run (Versuch 2): success", v.reason)
        self.assertIn("ersetzt den Erstversuch nicht", v.reason)

    def test_red_rerun_after_a_green_first_attempt_is_ok_and_only_noted(self):
        v = self.verdict([raw_run(timedelta(hours=2), conclusion="failure", run_id=6, attempt=2)],
                         {6: self.first(timedelta(days=1), "success")})
        self.assertEqual(v.state, aw.OK)
        self.assertIn("Re-run (Versuch 2): failure", v.reason)

    def test_older_green_run_does_not_mask_a_newer_red_attempt(self):
        raw = [raw_run(timedelta(days=1), conclusion="failure", run_id=7),
               raw_run(timedelta(days=5), conclusion="success", run_id=5)]
        self.assertEqual(self.verdict(raw, {}).state, aw.RED)

    def test_age_comes_from_the_first_attempt_start(self):
        raw = [raw_run(timedelta(hours=1), conclusion="success", run_id=8, attempt=2, created_age=timedelta(days=9))]
        self.assertEqual(self.verdict(raw, {8: self.first(timedelta(days=1), "success")}).state, aw.OK)

    def test_unreadable_first_attempt_is_unknown_never_ok(self):
        raw = [raw_run(timedelta(hours=1), conclusion="success", run_id=9, attempt=2)]
        self.assertEqual(self.verdict(raw, {}).state, aw.UNKNOWN)

    def test_jobs_of_the_first_attempt_name_the_never_started_job(self):
        api = FakeApi(
            raw_runs=[raw_run(timedelta(days=1), conclusion="success", run_id=10, attempt=2)],
            first_attempts={10: self.first(timedelta(days=1), "failure")},
            jobs={f"repos/{REPO}/actions/runs/10/attempts/1/jobs": [
                {"id": 3, "name": "gitleaks", "conclusion": "failure", "steps": []}]},
            annotations={f"repos/{REPO}/check-runs/3/annotations": [{"message": NOT_STARTED_NOTE}]},
        )
        v = aw.collect_verdicts([workflow_audit()], NOW, aw.GitHubSource(REPO, get_json=api))[0]
        self.assertEqual(v.state, aw.RED)
        self.assertIn("gitleaks", v.reason)
        self.assertIn("Abrechnung", v.reason)


class GhRunnerTest(unittest.TestCase):
    """_run_gh never hangs and turns every failure into a GhError."""

    def test_timeout_becomes_gh_error(self):
        with mock.patch.object(aw.subprocess, "run",
                               side_effect=aw.subprocess.TimeoutExpired("gh", aw.GH_TIMEOUT_SECONDS)) as run:
            with self.assertRaises(aw.GhError) as ctx:
                aw._run_gh(["api", "repos/o/r"])
        self.assertIn("timed out", str(ctx.exception))
        self.assertEqual(run.call_args.kwargs["timeout"], aw.GH_TIMEOUT_SECONDS)

    def test_missing_gh_binary_becomes_gh_error(self):
        with mock.patch.object(aw.subprocess, "run", side_effect=FileNotFoundError(2, "No such file", "gh")):
            with self.assertRaises(aw.GhError):
                aw._run_gh(["api", "repos/o/r"])

    def test_non_zero_exit_becomes_gh_error_with_the_first_stderr_line(self):
        proc = mock.Mock(returncode=1, stderr="gh: Not Found (HTTP 404)\nmore detail\n", stdout="")
        with mock.patch.object(aw.subprocess, "run", return_value=proc):
            with self.assertRaises(aw.GhError) as ctx:
                aw._run_gh(["api", "repos/o/r"])
        self.assertEqual(str(ctx.exception), "gh: Not Found (HTTP 404)")

    def test_a_timed_out_read_makes_the_audit_unknown(self):
        def timing_out(path):
            raise aw.GhError("gh api timed out after 60 s")

        v = aw.collect_verdicts([workflow_audit()], NOW, aw.GitHubSource(REPO, get_json=timing_out))[0]
        self.assertEqual(v.state, aw.UNKNOWN)


class ApplyActionsTest(unittest.TestCase):
    def test_gh_arguments_per_action(self):
        calls = []
        actions = [aw.Action("create", "T", "Body"), aw.Action("comment", "T", "More", 41),
                   aw.Action("edit", "T", "New", 41), aw.Action("close", "T", "", 41)]
        self.assertEqual(aw.apply_actions(actions, "owner/repo", runner=lambda a: calls.append(a) or ""), [])
        self.assertEqual(calls, [
            ["issue", "create", "-R", "owner/repo", "--title", "T", "--body", "Body", "--label", "bug"],
            ["issue", "comment", "41", "-R", "owner/repo", "--body", "More"],
            ["issue", "edit", "41", "-R", "owner/repo", "--body", "New"],
            ["issue", "close", "41", "-R", "owner/repo", "--reason", "completed"],
        ])

    def test_partial_failure_continues_and_reports_at_the_end(self):
        calls = []

        def runner(args):
            calls.append(args[1])
            if args[1] == "comment":
                raise aw.GhError("HTTP 422: Validation Failed")
            return ""

        actions = [aw.Action("create", "T", "B"), aw.Action("comment", "T", "C", 41), aw.Action("close", "T", "", 41)]
        errors = aw.apply_actions(actions, "o/r", runner=runner)
        self.assertEqual(calls, ["create", "comment", "close"])  # the close still ran
        self.assertEqual(len(errors), 1)
        self.assertIn("comment T #41", errors[0])
        self.assertIn("422", errors[0])

    def test_unexpected_exceptions_are_collected_too(self):
        def runner(args):
            raise OSError("gh not installed")

        errors = aw.apply_actions([aw.Action("create", "T", "B"), aw.Action("close", "T", "", 3)], "o/r", runner)
        self.assertEqual(len(errors), 2)
        self.assertIn("OSError", errors[0])


class WatchEndToEndTest(unittest.TestCase):
    def audits(self):
        return [workflow_audit(name="security-scans"), workflow_audit(name="trend-report"), branch_audit()]

    def api(self):
        return FakeApi(
            raw_runs={
                "security-scans.yml": [raw_run(timedelta(days=1), conclusion="failure", run_id=5)] + [
                    raw_run(timedelta(hours=i), event="push", run_id=100 + i) for i in range(30)],
                "trend-report.yml": [],
            },
            jobs={f"/repos/{REPO}/actions/runs/5/jobs": [
                {"id": 50, "name": "gitleaks", "conclusion": "failure", "steps": []}]},
            annotations={f"/repos/{REPO}/check-runs/50/annotations": [{"message": NOT_STARTED_NOTE}]},
            raw_pulls=[raw_pr(931, "audit/2026-12-tech-debt", timedelta(days=1))],
        )

    def test_full_run_opens_one_issue_per_problem_and_none_for_ok(self):
        calls = []
        source = FakeSource(self.api())
        result = aw.run_watch(self.audits(), NOW, source, apply=True, runner=lambda a: calls.append(a) or "")
        states = {v.name: v.state for v in result.verdicts}
        self.assertEqual(states, {"security-scans": aw.RED, "trend-report": aw.OVERDUE,
                                  "tech-debt-routine": aw.OK})
        creates = [c for c in calls if c[1] == "create"]
        self.assertEqual(len(creates), 2)
        self.assertEqual(result.errors, [])

    def test_second_run_with_the_issues_in_place_comments_not_creates(self):
        source = FakeSource(self.api())
        first = aw.run_watch(self.audits(), NOW, source, apply=False)
        bodies = {a.title: a.body for a in first.actions if a.kind == "create"}
        issues = [{"number": 10 + i, "title": title, "body": body, "author": aw.BOT_LOGIN}
                  for i, (title, body) in enumerate(bodies.items())]
        second_source = FakeSource(self.api(), issues=issues)
        calls = []
        result = aw.run_watch(self.audits(), NOW, second_source, apply=True, runner=lambda a: calls.append(a) or "")
        self.assertEqual(result.errors, [])
        self.assertEqual(calls, [])  # same state, same reason, reported today: silent

    def test_dry_run_changes_nothing(self):
        calls = []
        result = aw.run_watch(self.audits(), NOW, FakeSource(self.api()), apply=False,
                              runner=lambda a: calls.append(a) or "")
        self.assertEqual(calls, [])
        self.assertTrue(result.actions)

    def test_a_failing_issue_change_does_not_stop_the_others(self):
        def runner(args):
            if args[1] == "create" and "security-scans" in args[args.index("--title") + 1]:
                raise aw.GhError("HTTP 500: boom")
            return ""

        result = aw.run_watch(self.audits(), NOW, FakeSource(self.api()), apply=True, runner=runner)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("security-scans", result.errors[0])

    def test_validate_command_on_the_real_register(self):
        self.assertEqual(aw.main(["validate", "--register", str(REPO_ROOT / aw.DEFAULT_REGISTER),
                                  "--repo-root", str(REPO_ROOT)]), 0)


class WatchdogWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = (REPO_ROOT / ".github" / "workflows" / "audit-watchdog.yml").read_text(encoding="utf-8")

    def test_runs_on_schedule_and_manual_start_only(self):
        self.assertIn("schedule:", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        for trigger in ("pull_request", "pull_request_target", "push:"):
            self.assertNotIn(trigger, self.text)

    def test_only_the_issue_scope_may_write(self):
        code = [line.split("#")[0].strip() for line in self.text.splitlines()]
        self.assertEqual([line for line in code if line.endswith(": write")], ["issues: write"])

    def test_declares_the_read_scopes_it_uses(self):
        for scope in ("actions: read", "checks: read", "pull-requests: read", "contents: read"):
            self.assertIn(scope, self.text)

    def test_watch_refuses_issue_changes_outside_main(self):
        # Checked in the script, before any GitHub call: works whatever the workflow file says.
        with mock.patch.dict("os.environ", {"GITHUB_REF": "refs/heads/feature/x"}):
            code = aw.main(["watch", "--repo", REPO, "--register", str(REPO_ROOT / aw.DEFAULT_REGISTER),
                            "--repo-root", str(REPO_ROOT)])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
