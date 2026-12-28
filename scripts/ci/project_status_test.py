"""Tests for scripts/ci/project_status.py (AT-276). Run: python3 -m unittest scripts/ci/project_status_test.py

No network: ``gh`` is replaced by FakeGh, ``git`` runs against a throwaway repository in a
temp directory.
"""

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_status as ps

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "project-status.yml"
REPO = "mueller-schoebel/akt"
OPTION_NAMES = {"o-todo": "Todo", "o-ip": "In Progress", "o-dev": "On dev", "o-done": "Done"}
OPTION_IDS = {name: oid for oid, name in OPTION_NAMES.items()}
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
ENV = {"GITHUB_REPOSITORY": REPO, "PROJECT_TOKEN": "project-token", "GITHUB_TOKEN": "repo-token"}


def raw(issue, status, item_id=None):
    """A board item as ``gh project item-list`` returns it, with readable content."""
    return {
        "id": item_id or f"I{issue}",
        "status": status,
        "content": {"type": "Issue", "number": issue, "repository": REPO},
    }


def pr(number, body, base="dev", state="open", merged=False):
    return {"number": number, "body": body, "base": base, "state": state, "merged": merged}


def board_items(statuses):
    return {issue: {"id": f"I{issue}", "status": status} for issue, status in statuses.items()}


class FakeGh:
    """Stands in for the gh CLI. Records every call and keeps a small mutable board."""

    def __init__(self, raw_items, merged=(), open_prs=(), open_issues=(), fail_edit=False):
        self.raw_items = [dict(item) for item in raw_items]
        self.merged = {p["number"]: p for p in merged}
        self.open_prs = list(open_prs)
        self.open_issues = set(open_issues)
        self.fail_edit = fail_edit
        self.calls = []

    def __call__(self, argv, env):
        self.calls.append(list(argv))
        if argv[:3] == ["gh", "project", "item-list"]:
            return json.dumps({"items": self.raw_items})
        if argv[:3] == ["gh", "project", "view"]:
            return json.dumps({"id": "PVT"})
        if argv[:3] == ["gh", "project", "field-list"]:
            options = [{"id": oid, "name": name} for oid, name in OPTION_NAMES.items()]
            return json.dumps({"fields": [{"id": "FLD", "name": "Status", "options": options}]})
        if argv[:3] == ["gh", "project", "item-edit"]:
            if self.fail_edit:
                raise subprocess.CalledProcessError(1, argv)
            item_id = argv[argv.index("--id") + 1]
            option = argv[argv.index("--single-select-option-id") + 1]
            for item in self.raw_items:
                if item["id"] == item_id:
                    item["status"] = OPTION_NAMES[option]
            return ""
        if argv[:3] == ["gh", "pr", "list"]:
            return json.dumps(self.open_prs)
        if argv[:3] == ["gh", "api", "graphql"]:
            number = int(next(a for a in argv if a.startswith("number=")).split("=", 1)[1])
            if number not in self.merged:
                raise subprocess.CalledProcessError(1, argv, "", f"gh: Could not resolve to a PullRequest with the number of {number}.")
            return json.dumps({"data": {"repository": {"pullRequest": self.merged[number]}}})
        if argv[:3] == ["gh", "issue", "view"]:
            return json.dumps({"state": "OPEN" if int(argv[3]) in self.open_issues else "CLOSED"})
        if argv[:3] == ["gh", "issue", "close"]:
            self.open_issues.discard(int(argv[3]))
            return ""
        raise AssertionError(f"unexpected gh call: {argv}")


def writes(calls):
    """The gh calls that change GitHub state."""
    return [c for c in calls if c[:3] in (["gh", "project", "item-edit"], ["gh", "issue", "close"])]


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env={**os.environ, **GIT_ENV}).stdout


def combined(cwd, fake):
    """Runner for main() and run_release(): git runs in ``cwd``, gh goes to the fake."""

    def run(argv, env):
        if argv[0] == "git":
            return git(cwd, *argv[1:])
        return fake(argv, env)

    return run


def merge_feature(root, branch, number, *commits):
    """Branch off dev, add commits, merge back with --no-ff and a GitHub merge subject."""
    git(root, "checkout", "-q", "-b", branch, "dev")
    for message in commits:
        git(root, "commit", "-q", "--allow-empty", "-m", message)
    git(root, "checkout", "-q", "dev")
    git(root, "merge", "-q", "--no-ff", branch, "-m", f"Merge pull request #{number} from MaxNize/{branch}")


def make_release_repo(root, first_release=False, release_commit=False):
    """A repository shaped like the real flow: PRs merged into dev, dev merged into main, tagged v1.1.0, then one unreleased dev PR.

    Feature branch ``feat-a`` carries spoofed subjects (a squash-style ``(#97)`` and a
    nested ``Merge pull request #98`` merge); only first-parent merges of dev count.
    """
    git(root, "init", "-q", "-b", "main")
    git(root, "commit", "-q", "--allow-empty", "-m", "initial")
    if not first_release:
        git(root, "tag", "v1.0.0")
    git(root, "checkout", "-q", "-b", "dev")
    git(root, "checkout", "-q", "-b", "evil", "dev")
    git(root, "commit", "-q", "--allow-empty", "-m", "evil side")
    git(root, "checkout", "-q", "-b", "feat-a", "dev")
    git(root, "commit", "-q", "--allow-empty", "-m", "feat: a (#97)")
    git(root, "merge", "-q", "--no-ff", "evil", "-m", "Merge pull request #98 from evil/x")
    git(root, "checkout", "-q", "dev")
    git(root, "merge", "-q", "--no-ff", "feat-a", "-m", "Merge pull request #11 from MaxNize/feat-a")
    merge_feature(root, "feat-b", 12, "feat: b")
    git(root, "checkout", "-q", "main")
    git(root, "merge", "-q", "--no-ff", "dev", "-m", "Merge pull request #13 from MaxNize/dev")
    release_merge = git(root, "rev-parse", "HEAD").strip()
    if release_commit:
        git(root, "commit", "-q", "--allow-empty", "-m", "chore(release): 1.1.0 [skip ci]")
    git(root, "tag", "v1.1.0")
    git(root, "checkout", "-q", "dev")
    merge_feature(root, "feat-c", 14, "feat: c")
    return release_merge


RELEASE_ITEMS = [
    raw(101, "On dev"),
    raw(102, "On dev"),
    raw(103, "Todo"),
    raw(104, "On dev"),
    raw(105, "Done"),
    raw(106, "On dev"),
    {"id": "X1", "status": "Todo", "content": None},
]
MERGED_AT = "2026-11-20T10:00:00Z"


def merged_pr(number, body, base="dev", head="feat", last_edited=None, state="MERGED"):
    """A pull request as the GraphQL query of Board.pull_request returns it."""
    return {"number": number, "body": body, "baseRefName": base, "headRefName": head, "mergedAt": MERGED_AT, "lastEditedAt": last_edited, "state": state}


RELEASE_PRS = [
    merged_pr(11, "Refs #101"),
    merged_pr(12, "Closes #102, #103\nFixes #105"),
    merged_pr(13, "Release 1.1\nKeep-open: #104\nRefs #104\nRefs #107", base="main", head="dev"),
    merged_pr(14, "Refs #106"),
    merged_pr(97, "Refs #104"),
    merged_pr(98, "Refs #104"),
]


class ReferenceParsingTest(unittest.TestCase):
    def test_keywords_and_lists_are_references(self):
        body = "Refs #1\nCloses #2, #3 and #4\nFixes: #5\nResolved #6"
        self.assertEqual(ps.referenced_issues(body), [1, 2, 3, 4, 5, 6])

    def test_plain_mentions_are_not_references(self):
        self.assertEqual(ps.referenced_issues("see #9, prefs #4, AT-123, Refs AT-5"), [])

    def test_none_and_duplicates(self):
        self.assertEqual(ps.referenced_issues(None), [])
        self.assertEqual(ps.referenced_issues("Refs #1\nCloses #1"), [1])

    def test_keep_open_line(self):
        self.assertEqual(ps.keep_open("intro\nKeep-open: #104, #105\nRefs #104"), {104, 105})
        self.assertEqual(ps.keep_open(None), set())

    def test_pr_numbers_only_from_merge_subjects(self):
        subjects = [
            "Merge pull request #11 from MaxNize/feat-a",
            "Title of a squashed change (#12)",
            "chore(release): 1.1.0 [skip ci]",
            "Merge pull request #11 from MaxNize/feat-a",
        ]
        self.assertEqual(ps.pr_numbers(subjects), [11])

    def test_references_in_code_blocks_quotes_and_code_spans_are_ignored(self):
        body = "Refs #1\n```\nRefs #2\n```\n~~~text\nCloses #3\n~~~\n> Fixes #4\n  > Refs #5\nsee `Refs #6`\nRefs #7"
        self.assertEqual(ps.referenced_issues(body), [1, 7])

    def test_keep_open_in_code_blocks_and_quotes_is_ignored(self):
        body = "```\nKeep-open: #1\n```\n> Keep-open: #2\nKeep-open: #3"
        self.assertEqual(ps.keep_open(body), {3})


class EventRowsTest(unittest.TestCase):
    def setUp(self):
        self.items = board_items({1: "Todo", 2: "In Progress", 3: "On dev", 4: "Done"})

    def test_opened_or_draft_moves_todo_to_in_progress(self):
        for action in ("opened", "reopened", "edited", "ready_for_review", "converted_to_draft"):
            rows = ps.event_rows(action, pr(7, "Refs #1"), self.items, set())
            self.assertEqual([(r.issue, r.new) for r in rows], [(1, "In Progress")], action)

    def test_opened_never_touches_other_statuses(self):
        rows = ps.event_rows("opened", pr(7, "Refs #2, #3, #4"), self.items, set())
        self.assertEqual(rows, [])

    def test_merge_into_dev_sets_on_dev_but_never_downgrades_done(self):
        rows = ps.event_rows("closed", pr(7, "Closes #1, #2, #3, #4", merged=True, state="closed"), self.items, set())
        self.assertEqual([(r.issue, r.new) for r in rows], [(1, "On dev"), (2, "On dev")])

    def test_closed_without_merge_sends_in_progress_back_to_todo(self):
        rows = ps.event_rows("closed", pr(7, "Refs #2", merged=False, state="closed"), self.items, set())
        self.assertEqual([(r.issue, r.new) for r in rows], [(2, "Todo")])

    def test_closed_without_merge_keeps_in_progress_if_another_open_pr_names_it(self):
        rows = ps.event_rows("closed", pr(7, "Refs #2", merged=False, state="closed"), self.items, {2})
        self.assertEqual(rows, [])

    def test_only_pull_requests_into_dev_count(self):
        rows = ps.event_rows("closed", pr(7, "Refs #1", base="main", merged=True, state="closed"), self.items, set())
        self.assertEqual(rows, [])

    def test_unknown_issues_are_ignored(self):
        self.assertEqual(ps.event_rows("opened", pr(7, "Refs #99"), self.items, set()), [])

    def test_body_edit_after_merge_moves_nothing(self):
        # A reference added to the body after the merge must not reach On dev (and thus a release close).
        rows = ps.event_rows("edited", pr(7, "Refs #1", merged=True, state="closed"), self.items, set())
        self.assertEqual(rows, [])

    def test_coalesced_edit_after_unmerged_close_still_sends_back_to_todo(self):
        rows = ps.event_rows("edited", pr(7, "Refs #2", merged=False, state="closed"), self.items, set())
        self.assertEqual([(r.issue, r.new) for r in rows], [(2, "Todo")])

    def test_applying_the_rows_makes_a_second_run_a_no_op(self):
        rows = ps.event_rows("closed", pr(7, "Refs #1, #2", merged=True, state="closed"), self.items, set())
        for row in rows:
            self.items[row.issue]["status"] = row.new
        self.assertEqual(ps.event_rows("closed", pr(7, "Refs #1, #2", merged=True, state="closed"), self.items, set()), [])


class ReleaseRowsTest(unittest.TestCase):
    def test_on_dev_open_issue_is_closed_and_done(self):
        rows = ps.release_rows([101], set(), board_items({101: "On dev"}), {101}, "1.1.0 (main abc)")
        self.assertEqual(rows, [ps.Row(101, "On dev", "Done", True, "released in 1.1.0 (main abc)")])

    def test_already_closed_issue_is_only_set_to_done(self):
        rows = ps.release_rows([101], set(), board_items({101: "On dev"}), set(), "1.1.0 (main abc)")
        self.assertFalse(rows[0].close)
        self.assertEqual(rows[0].new, "Done")

    def test_keep_open_and_other_statuses_stay_unchanged(self):
        items = board_items({101: "On dev", 102: "Todo", 103: "On dev", 104: "Done"})
        rows = ps.release_rows([101, 102, 103, 104, 105], {103}, items, {101, 102, 103}, "x")
        self.assertEqual([r.new for r in rows], ["Done", None, None, None, None])
        self.assertEqual(rows[2].reason, "Keep-open")
        self.assertEqual(rows[4].reason, "not on the board")

    def test_candidates_only_from_dev_prs_keep_open_only_from_the_release_pr(self):
        by_number = {p["number"]: p for p in RELEASE_PRS}
        issues, keep, warnings = ps.release_candidates([by_number[11], by_number[12]], [by_number[13]])
        self.assertEqual(issues, [101, 102, 103, 105])
        self.assertEqual(keep, {104})
        self.assertEqual(warnings, [])

    def test_keep_open_from_a_pr_into_main_that_is_not_from_dev_is_ignored(self):
        hotfix = merged_pr(20, "Keep-open: #101", base="main", head="hotfix/x")
        issues, keep, _ = ps.release_candidates([merged_pr(11, "Refs #101")], [hotfix])
        self.assertEqual((issues, keep), ([101], set()))

    def test_keep_open_in_a_dev_pr_is_ignored(self):
        issues, keep, _ = ps.release_candidates([merged_pr(11, "Refs #101\nKeep-open: #101")], [])
        self.assertEqual((issues, keep), ([101], set()))

    def test_body_edited_after_merge_gives_no_candidates_and_a_warning(self):
        edited = merged_pr(11, "Refs #101", last_edited="2026-11-21T08:00:00Z")
        before = merged_pr(12, "Refs #102", last_edited="2026-11-19T08:00:00Z")
        issues, _, warnings = ps.release_candidates([edited, before], [])
        self.assertEqual(issues, [102])
        self.assertEqual(len(warnings), 1)
        self.assertIn("#11", warnings[0])

    def test_unmerged_or_main_based_pr_gives_no_candidates(self):
        issues, _, warnings = ps.release_candidates([merged_pr(11, "Refs #101", state="CLOSED"), merged_pr(12, "Refs #102", base="main")], [])
        self.assertEqual(issues, [])
        self.assertEqual(len(warnings), 2)


class DryRunAndIdempotencyTest(unittest.TestCase):
    def test_event_dry_run_makes_no_write_call(self):
        fake = FakeGh([raw(7, "Todo")])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "Refs #7", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ps.main(["event", str(event), "--dry-run"], run=fake, env=ENV), 0)
        self.assertEqual(writes(fake.calls), [])

    def test_release_dry_run_makes_no_write_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            fake = FakeGh(RELEASE_ITEMS, merged=RELEASE_PRS, open_issues={101, 102, 103, 104, 106})
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ps.main(["release", "--head-sha", release_merge, "--dry-run"], run=combined(tmp, fake), env=ENV), 0)
        self.assertEqual(writes(fake.calls), [])

    def test_release_run_closes_then_sets_done_and_second_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            fake = FakeGh(RELEASE_ITEMS, merged=RELEASE_PRS, open_issues={101, 102, 103, 104, 106})
            run = combined(tmp, fake)
            with contextlib.redirect_stdout(io.StringIO()):
                ps.main(["release", "--head-sha", release_merge], run=run, env=ENV)
                first = writes(fake.calls)
                fake.calls.clear()
                ps.main(["release", "--head-sha", release_merge], run=run, env=ENV)
        self.assertEqual([c[:3] for c in first], [["gh", "issue", "close"], ["gh", "project", "item-edit"], ["gh", "issue", "close"], ["gh", "project", "item-edit"]])
        self.assertEqual([c[3] for c in first if c[:3] == ["gh", "issue", "close"]], ["101", "102"])
        self.assertIn("Released in 1.1.0 (main ", first[0][first[0].index("--comment") + 1])
        self.assertEqual(writes(fake.calls), [])

    def test_rerun_after_a_partial_failure_still_finishes_the_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            fake = FakeGh(RELEASE_ITEMS, merged=RELEASE_PRS, open_issues={101, 102, 103, 104, 106}, fail_edit=True)
            run = combined(tmp, fake)
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(subprocess.CalledProcessError):
                ps.main(["release", "--head-sha", release_merge], run=run, env=ENV)
            fake.fail_edit = False
            fake.calls.clear()
            with contextlib.redirect_stdout(io.StringIO()):
                ps.main(["release", "--head-sha", release_merge], run=run, env=ENV)
        self.assertEqual([c[3] for c in fake.calls if c[:3] == ["gh", "issue", "close"]], ["102"])
        statuses = {item["id"]: item["status"] for item in fake.raw_items}
        self.assertEqual(statuses["I101"], "Done")
        self.assertEqual(statuses["I102"], "Done")
        self.assertEqual(statuses["I104"], "On dev")


class GitRangeTest(unittest.TestCase):
    def test_release_tag_and_previous_range_come_from_real_git(self):
        # #102: the tag sits on the merge commit; older releases tagged a chore(release) commit on top.
        for release_commit in (False, True):
            with self.subTest(release_commit=release_commit), tempfile.TemporaryDirectory() as tmp:
                release_merge = make_release_repo(tmp, release_commit=release_commit)
                run = combined(tmp, FakeGh([]))
                self.assertEqual(ps.release_tag(run, release_merge, None), "v1.1.0")
                unreleased = git(tmp, "rev-parse", "dev").strip()
                self.assertIsNone(ps.release_tag(run, unreleased, None))
                self.assertEqual(ps.release_tag(run, None, "v1.0.0"), "v1.0.0")
                tag_sha = run(["git", "rev-list", "-n1", "v1.1.0"], {}).strip()
                self.assertEqual(ps.previous_tag_sha(run, tag_sha), git(tmp, "rev-list", "-n1", "v1.0.0").strip())
                prev_sha = ps.previous_tag_sha(run, tag_sha)
                # Spoofed subjects inside feat-a (#97 squash style, #98 nested merge) do not count.
                self.assertEqual(ps.release_pr_numbers(run, prev_sha, tag_sha), ([13], [11, 12]))

    def test_first_release_without_previous_tag_uses_the_full_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_release_repo(tmp, first_release=True)
            run = combined(tmp, FakeGh([]))
            tag_sha = run(["git", "rev-list", "-n1", "v1.1.0"], {}).strip()
            self.assertIsNone(ps.previous_tag_sha(run, tag_sha))
            self.assertEqual(ps.release_pr_numbers(run, None, tag_sha), ([13], [11, 12]))

    def test_first_release_run_closes_without_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp, first_release=True)
            fake = FakeGh(RELEASE_ITEMS, merged=RELEASE_PRS, open_issues={101, 102})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ps.main(["release", "--head-sha", release_merge], run=combined(tmp, fake), env=ENV), 0)
        self.assertEqual([c[3] for c in fake.calls if c[:3] == ["gh", "issue", "close"]], ["101", "102"])
        self.assertIn("no previous v* tag", out.getvalue())

    def test_missing_pr_is_a_warning_not_an_abort(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            prs = [p for p in RELEASE_PRS if p["number"] != 12]
            fake = FakeGh(RELEASE_ITEMS, merged=prs, open_issues={101, 102})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ps.main(["release", "--head-sha", release_merge], run=combined(tmp, fake), env=ENV), 0)
        self.assertEqual([c[3] for c in fake.calls if c[:3] == ["gh", "issue", "close"]], ["101"])
        self.assertIn("PR #12 not found", out.getvalue())

    def test_other_gh_failures_still_abort(self):
        seen = []

        def failing(argv, env):
            seen.append(argv)
            raise subprocess.CalledProcessError(1, argv, "", "HTTP 401: Bad credentials")

        board = ps.Board(failing, REPO, "p", "r")
        with self.assertRaises(subprocess.CalledProcessError):
            board.pull_request(11)
        self.assertEqual(len(seen), 1)


class GuardsTest(unittest.TestCase):
    def test_pr_without_references_makes_no_gh_call_and_needs_no_token(self):
        fake = FakeGh([])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "no refs", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ps.main(["event", str(event)], run=fake, env={"GITHUB_REPOSITORY": REPO}), 0)
        self.assertEqual(fake.calls, [])

    def test_referenced_pr_without_project_token_fails_before_any_call(self):
        fake = FakeGh([])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "Refs #7", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            with self.assertRaises(SystemExit):
                ps.main(["event", str(event)], run=fake, env={"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": "repo-token"})
        self.assertEqual(fake.calls, [])

    def test_unreadable_board_items_are_counted_not_guessed(self):
        items, unreadable = ps.items_by_issue(
            [raw(1, "Todo"), {"id": "X", "status": "Todo", "content": None}, {"id": "D", "status": "Todo", "content": {"type": "DraftIssue"}}],
            REPO,
        )
        self.assertEqual(list(items), [1])
        self.assertEqual(unreadable, 1)

    def test_release_without_project_token_returns_1(self):
        fake = FakeGh([])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ps.main(["release"], run=fake, env={"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": "r"}), 1)
        self.assertEqual(fake.calls, [])

    def test_set_status_with_unknown_option_fails(self):
        board = ps.Board(FakeGh([]), REPO, "p", "r")
        with self.assertRaises(SystemExit):
            board.set_status("I1", "Blocked", ("PVT", "FLD", OPTION_IDS))

    def test_tag_must_look_like_a_version(self):
        for bad in ("main", "v1.2", "v1.2.3;rm -rf /", "--dry-run", "v1.2.3 x"):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                ps.main(["release", f"--tag={bad}"], run=FakeGh([]), env=ENV)
        self.assertEqual(ps.version_tag("v1.2.3-rc.1"), "v1.2.3-rc.1")

    def test_closed_unmerged_pr_event_asks_open_prs_and_keeps_named_issue(self):
        fake = FakeGh([raw(7, "In Progress"), raw(8, "In Progress")], open_prs=[{"number": 10, "body": "Refs #7"}, {"number": 9, "body": "Refs #8"}])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "closed", "pull_request": {"number": 9, "body": "Refs #7, #8", "base": {"ref": "dev"}, "state": "closed", "merged": False}}))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ps.main(["event", str(event)], run=fake, env=ENV), 0)
        self.assertTrue(any(c[:3] == ["gh", "pr", "list"] for c in fake.calls))
        statuses = {item["id"]: item["status"] for item in fake.raw_items}
        self.assertEqual(statuses, {"I7": "In Progress", "I8": "Todo"})

    def test_item_list_at_the_limit_aborts(self):
        fake = FakeGh([raw(n, "Todo") for n in range(1, 4)])
        board = ps.Board(fake, REPO, "p", "r")
        with mock.patch.object(ps, "ITEM_LIMIT", 3), self.assertRaises(SystemExit) as ctx:
            board.items()
        self.assertIn("limit", str(ctx.exception))

    def test_open_pr_list_at_the_limit_aborts(self):
        fake = FakeGh([], open_prs=[{"number": n, "body": ""} for n in range(1, 3)])
        board = ps.Board(fake, REPO, "p", "r")
        with mock.patch.object(ps, "OPEN_PR_LIMIT", 2), self.assertRaises(SystemExit):
            board.open_pr_refs(99)

    def test_issue_state_is_asked_per_issue(self):
        fake = FakeGh([], open_issues={5})
        board = ps.Board(fake, REPO, "p", "r")
        self.assertTrue(board.issue_open(5))
        self.assertFalse(board.issue_open(6))

    def test_repository_match_ignores_case_and_foreign_items_are_skipped(self):
        foreign = {"id": "F", "status": "Todo", "content": {"type": "Issue", "number": 2, "repository": "someone/else"}}
        upper = {"id": "U", "status": "Todo", "content": {"type": "Issue", "number": 3, "repository": REPO.upper()}}
        items, unreadable = ps.items_by_issue([foreign, upper], REPO)
        self.assertEqual(list(items), [3])
        self.assertEqual(unreadable, 0)

    def test_no_board_items_for_the_repo_is_a_warning(self):
        foreign = {"id": "F", "status": "Todo", "content": {"type": "Issue", "number": 7, "repository": "someone/else"}}
        fake = FakeGh([foreign])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "Refs #7", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ps.main(["event", str(event)], run=fake, env=ENV), 0)
        self.assertIn(f"no board items of {REPO}", out.getvalue())
        self.assertEqual(writes(fake.calls), [])

    def test_gh_failure_prints_stderr(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(subprocess.CalledProcessError):
            ps.run_subprocess([sys.executable, "-c", "import sys; sys.stderr.write('boom'); sys.exit(3)"], {})
        self.assertIn("boom", err.getvalue())

    def test_unknown_mode_is_a_usage_error(self):
        with self.assertRaises(SystemExit):
            ps.main([], run=FakeGh([]), env=ENV)


class HardenedParserTest(unittest.TestCase):
    def test_references_in_html_comments_are_ignored(self):
        body = "Refs #1 <!-- Refs #2 -->\n<!--\nCloses #3\n-->\nRefs #4\n<!-- a\nb --> Refs #5"
        self.assertEqual(ps.referenced_issues(body), [1, 4, 5])
        self.assertEqual(ps.keep_open("<!--\nKeep-open: #1\n-->\nKeep-open: #2"), {2})

    def test_comment_markers_in_code_or_without_an_end_hide_nothing(self):
        self.assertEqual(ps.referenced_issues("```\n<!--\n```\nRefs #1\n-->"), [1])
        self.assertEqual(ps.referenced_issues("the `<!--` marker\nRefs #2\n-->"), [2])
        self.assertEqual(ps.referenced_issues("an open <!-- marker\nRefs #3"), [3])
        self.assertEqual(ps.keep_open("an open <!-- marker\nKeep-open: #4"), {4})

    def test_only_ascii_digits_are_issue_numbers(self):
        self.assertEqual(ps.referenced_issues("Refs #\u0661\u0662\nRefs #3"), [3])
        self.assertEqual(ps.keep_open("Keep-open: #\u0661, #4"), {4})

    def test_negated_keywords_are_not_references(self):
        for body in ("does not fix #9", "This doesn't close #9", "won\u2019t resolve #9", "never fixes #9", "cannot close #9", "does **not** fix #9"):
            with self.subTest(body=body):
                self.assertEqual(ps.referenced_issues(body), [])
        self.assertEqual(ps.referenced_issues("not only that: fixes #9\nwhether or not\nRefs #10\nknot fix #11"), [9, 10, 11])

    def test_lists_with_spaces_around_separators_still_parse(self):
        self.assertEqual(ps.referenced_issues("Refs #1 , #2 and#3 & #4 #5,#6"), [1, 2, 3, 4, 5, 6])

    def test_long_whitespace_runs_parse_in_linear_time(self):
        started = time.perf_counter()
        self.assertEqual(ps.referenced_issues("Refs #1" + " " * 60_000 + "x"), [1])
        self.assertEqual(ps.keep_open("\n" * 60_000 + "x"), set())
        self.assertEqual(ps.referenced_issues("<!--" * 15_000 + "\nRefs #1"), [1])
        self.assertLess(time.perf_counter() - started, 1.0)


class HardenedReleaseTest(unittest.TestCase):
    def test_tag_with_a_trailing_newline_is_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            ps.version_tag("v1.2.3\n")

    def test_merged_pr_without_merge_time_gives_no_candidates(self):
        broken = {**merged_pr(11, "Refs #101", last_edited="2026-11-21T08:00:00Z"), "mergedAt": None}
        issues, _, warnings = ps.release_candidates([broken, merged_pr(12, "Refs #102")], [])
        self.assertEqual(issues, [102])
        self.assertIn("#11", warnings[0])

    def test_prerelease_tags_sort_before_the_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            git(tmp, "tag", "v1.1.0-rc.1", "v1.1.0")
            self.assertEqual(ps.release_tag(combined(tmp, FakeGh([])), release_merge, None), "v1.1.0-rc.1")

    def test_tag_that_is_not_on_main_is_refused_before_any_gh_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_release_repo(tmp)
            git(tmp, "tag", "v9.0.0", "dev")
            fake = FakeGh([])
            with self.assertRaises(SystemExit) as ctx:
                ps.main(["release", "--tag=v9.0.0"], run=combined(tmp, fake), env=ENV)
        self.assertIn("not on main", str(ctx.exception))
        self.assertEqual(fake.calls, [])

    def test_tags_are_resolved_as_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_release_repo(tmp)
            fake = FakeGh([], merged=RELEASE_PRS)
            seen = []
            run = combined(tmp, fake)

            def recording(argv, env):
                seen.append(argv)
                return run(argv, env)

            with contextlib.redirect_stdout(io.StringIO()):
                ps.main(["release", "--tag=v1.1.0", "--dry-run"], run=recording, env=ENV)
        resolved = [argv[-1] for argv in seen if argv[:2] == ["git", "rev-list"]]
        self.assertEqual(resolved, ["refs/tags/v1.1.0", "refs/tags/v1.0.0"])

    def test_release_warns_about_referenced_issues_that_never_reached_on_dev(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_merge = make_release_repo(tmp)
            items = [raw(101, "In Progress"), raw(102, "On dev"), raw(103, "Todo"), raw(105, "Done")]
            fake = FakeGh(items, merged=RELEASE_PRS, open_issues={102})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                ps.main(["release", "--head-sha", release_merge, "--dry-run"], run=combined(tmp, fake), env=ENV)
        warnings = [line for line in out.getvalue().splitlines() if line.startswith("::warning::")]
        self.assertEqual(len(warnings), 2)
        self.assertIn("#101 is still In Progress", warnings[0])
        self.assertIn("#103 is still Todo", warnings[1])

    def test_release_without_merge_commits_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q", "-b", "main")
            git(tmp, "commit", "-q", "--allow-empty", "-m", "initial")
            git(tmp, "tag", "v1.0.0")
            git(tmp, "commit", "-q", "--allow-empty", "-m", "squashed release (#5)")
            git(tmp, "tag", "v1.1.0")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ps.main(["release"], run=combined(tmp, FakeGh([raw(1, "Todo")])), env=ENV), 0)
        self.assertIn("::warning::no release pull request merge commit", out.getvalue())


class IssueStateRetryTest(unittest.TestCase):
    @staticmethod
    def board(errors):
        """A board whose first ``len(errors)`` gh calls fail with these stderr texts."""
        pending, calls, sleeps = list(errors), [], []

        def run(argv, env):
            calls.append(argv)
            if pending:
                raise subprocess.CalledProcessError(1, argv, "", pending.pop(0))
            return json.dumps({"state": "OPEN"})

        return ps.Board(run, REPO, "p", "r", sleep=sleeps.append), calls, sleeps

    def test_rate_limit_is_retried_with_backoff(self):
        board, calls, sleeps = self.board(["API rate limit exceeded", "You have exceeded a secondary rate limit"])
        self.assertTrue(board.issue_open(5))
        self.assertEqual((len(calls), sleeps), (3, [10, 30]))

    def test_lasting_rate_limit_and_other_errors_are_raised(self):
        for errors, attempts in ((["API rate limit exceeded"] * 4, 4), (["HTTP 401: Bad credentials"], 1)):
            with self.subTest(errors=errors):
                board, calls, _ = self.board(errors)
                with self.assertRaises(subprocess.CalledProcessError):
                    board.issue_open(5)
                self.assertEqual(len(calls), attempts)


class WorkflowConditionsTest(unittest.TestCase):
    """Conditions of project-status.yml the script relies on. Text checks: no YAML parser in the stdlib."""

    text = WORKFLOW.read_text(encoding="utf-8")

    def job(self, name):
        return re.split(r"\n  (?=[a-z-]+:\n)", self.text.split(f"\n  {name}:\n", 1)[1])[0]

    def test_pr_events_do_not_include_edited(self):
        # An ``edited`` run could replace the queued ``closed`` run of a merge, the only one that sets On dev.
        types = re.search(r"pull_request_target:.*?types: \[([^\]]*)\]", self.text, re.DOTALL).group(1)
        self.assertEqual([t.strip() for t in types.split(",")], ["opened", "reopened", "ready_for_review", "converted_to_draft", "closed"])

    def test_release_runs_queue_per_release(self):
        # One group for all releases lets a third run replace the waiting second one.
        self.assertIn(
            "group: project-status-release-${{ github.event.workflow_run.head_sha || inputs.tag || github.run_id }}\n"
            "      cancel-in-progress: false\n",
            self.job("release-status"),
        )

    def test_release_job_runs_only_for_this_repository_and_main(self):
        job = self.job("release-status")
        for condition in (
            "github.event.workflow_run.head_repository.full_name == github.repository",
            "github.event.workflow_run.head_branch == 'main'",
            "github.event.workflow_run.conclusion == 'success'",
        ):
            self.assertIn(condition, job)

    def test_pr_job_skips_forks(self):
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", self.job("pr-status"))


SECRET_ENV = {
    **ENV,
    "BOARD_OWNER": "MaxNize",
    "BOARD_NUMBER": "7",
    "PROJECT_TOKEN": "ghp_LEAKCHECK958",
    "GITHUB_TOKEN": "ghs_LEAKCHECK958",
}


def failing_on(prefix, stderr):
    """A runner for Board: gh calls whose argv starts with ``prefix`` fail with ``stderr``, the rest goes to FakeGh."""
    fake = FakeGh([raw(7, "Todo")])

    def run(argv, env):
        if argv[: len(prefix)] == prefix:
            raise subprocess.CalledProcessError(1, argv, "", stderr)
        return fake(argv, env)

    return run, fake


class ProjectTokenHintTest(unittest.TestCase):
    """gh answers "unknown owner type" when the project token cannot resolve the board owner (issue #958)."""

    OWNER_ERROR = "unknown owner type\n"

    def assertTokenHint(self, message, command):
        self.assertIn("::error::", message)
        self.assertIn(command, message)
        self.assertIn('both scopes "repo" and "project"', message)
        self.assertIn("read:org", message)
        self.assertIn("PROJECT_TOKEN", message)
        self.assertIn("project-status", message)
        self.assertIn("gh auth status", message)
        self.assertIn("gh api user", message)
        for secret in ("ghp_LEAKCHECK958", "ghs_LEAKCHECK958"):
            self.assertNotIn(secret, message)

    def test_event_path_with_unknown_owner_type_gives_the_hint(self):
        run, fake = failing_on(["gh", "project", "item-list"], self.OWNER_ERROR)
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "Refs #7", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                ps.main(["event", str(event)], run=run, env=SECRET_ENV)
        self.assertTokenHint(str(ctx.exception), "gh project item-list 7 --owner MaxNize")
        self.assertEqual(writes(fake.calls), [])

    def test_every_project_call_gives_the_hint(self):
        cases = [
            (["gh", "project", "view"], "gh project view 7 --owner MaxNize", lambda board: board.status_ids()),
            (["gh", "project", "field-list"], "gh project field-list 7 --owner MaxNize", lambda board: board.status_ids()),
            (["gh", "project", "item-list"], "gh project item-list 7 --owner MaxNize", lambda board: board.items()),
            (
                ["gh", "project", "item-edit"],
                "gh project item-edit",
                lambda board: board.set_status("I7", "Done", ("PVT", "FLD", OPTION_IDS)),
            ),
        ]
        for prefix, command, call in cases:
            with self.subTest(command=command):
                run, _ = failing_on(prefix, self.OWNER_ERROR)
                board = ps.Board(run, REPO, "ghp_LEAKCHECK958", "ghs_LEAKCHECK958", owner="MaxNize", number="7")
                with self.assertRaises(SystemExit) as ctx:
                    call(board)
                self.assertTokenHint(str(ctx.exception), command)

    def test_argv_never_holds_the_token(self):
        seen = []

        def run(argv, env):
            seen.append(list(argv))
            raise subprocess.CalledProcessError(1, argv, "", self.OWNER_ERROR)

        board = ps.Board(run, REPO, "ghp_LEAKCHECK958", "ghs_LEAKCHECK958", owner="MaxNize", number="7")
        with self.assertRaises(SystemExit):
            board.items()
        self.assertEqual(
            seen,
            [["gh", "project", "item-list", "7", "--owner", "MaxNize", "--limit", "1000", "--format", "json"]],
        )
        self.assertNotIn("LEAKCHECK958", " ".join(seen[0]))

    def test_other_project_failures_keep_the_original_error(self):
        for stderr in ("HTTP 401: Bad credentials\n", None):
            with self.subTest(stderr=stderr):
                run, _ = failing_on(["gh", "project", "item-list"], stderr)
                board = ps.Board(run, REPO, "p", "r", owner="MaxNize", number="7")
                with self.assertRaises(subprocess.CalledProcessError):
                    board.items()


class BoardTargetTest(unittest.TestCase):
    """BOARD_OWNER / BOARD_NUMBER select the board; unset or empty keeps the old org board."""

    @staticmethod
    def project_calls(env):
        fake = FakeGh([raw(7, "Todo")])
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "opened", "pull_request": {"number": 9, "body": "Refs #7", "base": {"ref": "dev"}, "state": "open", "merged": False}}))
            with contextlib.redirect_stdout(io.StringIO()):
                ps.main(["event", str(event)], run=fake, env=env)
        return [c for c in fake.calls if c[:2] == ["gh", "project"] and c[2] != "item-edit"]

    def test_defaults_are_the_old_org_board(self):
        self.assertEqual(ps.board_target({}), ("mueller-schoebel", "1"))
        self.assertEqual(ps.board_target({"BOARD_OWNER": "", "BOARD_NUMBER": ""}), ("mueller-schoebel", "1"))
        calls = self.project_calls(ENV)
        self.assertTrue(calls)
        for call in calls:
            self.assertEqual(call[3], "1")
            self.assertEqual(call[call.index("--owner") + 1], "mueller-schoebel")

    def test_environment_overrides_owner_and_number(self):
        calls = self.project_calls({**ENV, "BOARD_OWNER": "MaxNize", "BOARD_NUMBER": "7"})
        self.assertEqual({c[2] for c in calls}, {"item-list", "view", "field-list"})
        for call in calls:
            self.assertEqual(call[3], "7")
            self.assertEqual(call[call.index("--owner") + 1], "MaxNize")

    def test_invalid_owner_or_number_stops_before_any_call(self):
        bad_values = [
            {"BOARD_OWNER": "a b"},
            {"BOARD_OWNER": "MaxNize\n"},
            {"BOARD_OWNER": "owner;x"},
            {"BOARD_OWNER": "../x"},
            {"BOARD_NUMBER": "1a"},
            {"BOARD_NUMBER": "-1"},
            {"BOARD_NUMBER": "7\n"},
            {"BOARD_NUMBER": " 7"},
        ]
        for bad in bad_values:
            with self.subTest(bad=bad):
                fake = FakeGh([raw(7, "Todo")])
                with self.assertRaises(SystemExit) as ctx:
                    ps.main(["release", "--dry-run"], run=fake, env={**ENV, **bad})
                self.assertIn("BOARD_", str(ctx.exception))
                self.assertEqual(fake.calls, [])


if __name__ == "__main__":
    unittest.main()
