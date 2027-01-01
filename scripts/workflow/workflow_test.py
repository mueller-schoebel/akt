"""Tests for scripts/workflow/workflow.py (#35). Run: python3 -m unittest scripts/workflow/workflow_test.py

No network and no repository: ``gh``, ``git`` and ``npx`` are replaced by FakeRun. All data is synthetic.
"""

import contextlib
import io
import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf

REPO = "example-org/example"
NOW = datetime(2030, 1, 10, tzinfo=timezone.utc)
FIELDS = {
    "Status": ("F-status", ["Todo", "In Progress", "On dev", "Done"]),
    "Worked by": ("F-worked", ["human", "agent"]),
}


def raw(number, status="Todo", priority="P2 normal", repo=REPO, **extra):
    return {
        "id": f"I{number}",
        "status": status,
        "priority": priority,
        "title": f"Title {number}",
        "content": {"type": "Issue", "number": number, "repository": repo},
        **extra,
    }


def issue(number=7, title="[AB-1] Übernahme: neue Sache", state="OPEN", labels=(), assignees=()):
    return {
        "number": number,
        "title": title,
        "state": state,
        "url": f"https://example.invalid/{number}",
        "labels": [{"name": n} for n in labels],
        "assignees": [{"login": a} for a in assignees],
    }


def pull(number, body="Refs #7", head="feat/x", base="dev", draft=True, **extra):
    return {
        "number": number,
        "body": body,
        "headRefName": head,
        "baseRefName": base,
        "isDraft": draft,
        "updatedAt": "2030-01-09T00:00:00Z",
        "title": "feat: something (#7)",
        "state": "OPEN",
        "isCrossRepository": False,
        **extra,
    }


class FakeRun:
    """Stands in for gh, git and npx. Keeps board values, assignees and branches; records writes."""

    def __init__(self, items=None, the_issue=None, open_prs=(), merged_prs=(), branches=None, issues=(), fail=None):
        self.items = [raw(7)] if items is None else items
        self.issue = the_issue or issue()
        self.open_prs = list(open_prs)
        self.merged_prs = list(merged_prs)
        self.branches = dict(branches or {})
        self.issues = list(issues)
        self.fail = fail  # predicate on argv: this call raises
        self.writes = []
        self.calls = []
        self.assignees = {a["login"] for a in self.issue["assignees"]}
        self.values = {(i["id"], "Status"): i["status"] for i in self.items}
        self.current_branch = "feat/x"
        self.dirty = ""
        self.changed = "file\n"

    def __call__(self, argv):
        self.calls.append(argv)
        write = (
            argv[:2] == ["git", "push"]
            or argv[:3] in (["gh", "project", "item-edit"], ["gh", "project", "item-add"], ["gh", "pr", "create"], ["gh", "pr", "ready"])
            or argv[:3] == ["gh", "api", "-X"]
        )
        if self.fail and self.fail(argv):
            raise subprocess.CalledProcessError(1, argv, "hook output", "boom")
        if write:
            self.writes.append(argv)
        return self.answer(argv)

    def answer(self, argv):
        head = argv[:3]
        if head == ["gh", "api", "user"]:
            return "me\n"
        if head == ["gh", "api", "-X"]:
            login = argv[-1].split("=", 1)[1]
            (self.assignees.add if argv[3] == "POST" else self.assignees.discard)(login)
            return ""
        if head == ["gh", "issue", "view"]:
            return json.dumps(self.issue)
        if head == ["gh", "api", "--paginate"]:
            listed = self.issues or [
                {"number": i["content"]["number"], "state": "open", "state_reason": None, "assignees": i.get("assigned", [])}
                for i in self.items
            ]
            return "".join(json.dumps(entry) + "\n" for entry in listed)
        if head == ["gh", "project", "item-list"]:
            return json.dumps({"items": self.items})
        if head == ["gh", "project", "view"]:
            return json.dumps({"id": "PVT"})
        if head == ["gh", "project", "field-list"]:
            fields = [{"id": fid, "name": n, "options": [{"id": o, "name": o} for o in opts]} for n, (fid, opts) in FIELDS.items()]
            return json.dumps({"fields": [{"id": "F-title", "name": "Title"}, *fields]})
        if head == ["gh", "project", "item-add"]:
            return json.dumps({"id": "I-new"})
        if head == ["gh", "project", "item-edit"]:
            item = argv[argv.index("--id") + 1]
            field_id = argv[argv.index("--field-id") + 1]
            name = next(n for n, (fid, _) in FIELDS.items() if fid == field_id)
            self.values[(item, name)] = None if "--clear" in argv else argv[-1]
            return ""
        if head == ["gh", "pr", "list"]:
            state = argv[argv.index("--state") + 1]
            return json.dumps(self.open_prs if state == "open" else self.merged_prs)
        if head == ["gh", "pr", "view"]:
            return json.dumps(self.open_prs[0])
        if head == ["gh", "pr", "create"]:
            return "https://example.invalid/pull/9\n"
        if argv[:2] == ["git", "ls-remote"]:
            wanted = argv[-1] if argv[-1].startswith("refs/") else None
            return "".join(
                f"{sha}\trefs/heads/{name}\n" for name, sha in self.branches.items() if not wanted or wanted == f"refs/heads/{name}"
            )
        if argv[:2] == ["git", "commit-tree"]:
            return "c" * 40 + "\n"
        if argv[:2] == ["git", "push"]:
            if "--delete" in argv:
                self.branches.pop(argv[-1])
            else:
                sha, ref = argv[-1].split(":", 1)
                self.branches[ref.removeprefix("refs/heads/")] = sha
            return ""
        if argv[:2] == ["git", "symbolic-ref"]:
            return self.current_branch + "\n"
        if argv[:2] == ["git", "status"]:
            return self.dirty
        if argv[:2] == ["git", "diff"]:
            return self.changed
        if argv[:2] == ["git", "rev-parse"]:
            return "h" * 40 + "\n"
        return ""


def make_board(fake):
    return wf.Board(fake, REPO, "example-org", "1")


def do_claim(fake, **kwargs):
    lines = []
    branch = wf.claim(make_board(fake), fake, 7, worked_by=kwargs.pop("worked_by", "agent"), log=lines.append, **kwargs)
    return branch, lines


class ClaimTest(unittest.TestCase):
    def test_names_are_ascii_and_commitlint_sized(self):
        self.assertEqual(wf.branch_name(7, "[AB-1] Übernahme: neue Sache", set()), "feat/issue-7-uebernahme-neue-sache")
        title = wf.pr_title(7, "[AB-1] Lang " + "x" * 200, {"bug"})
        self.assertTrue(title.startswith("fix: lang "))
        self.assertLessEqual(len(title), 100)
        self.assertTrue(title.endswith(" (#7)"))

    def test_title_keeps_acronyms(self):
        self.assertEqual(wf.pr_title(7, "CI/Deploy: Images", set()), "feat: CI/Deploy: Images (#7)")
        self.assertEqual(wf.pr_title(7, "Neue Sache", set()), "feat: neue Sache (#7)")

    def test_claim_writes_branch_assignee_fields_and_draft_pr(self):
        fake = FakeRun()
        branch, _ = do_claim(fake)
        self.assertEqual(fake.branches, {branch: "c" * 40})
        self.assertEqual(fake.assignees, {"me"})
        self.assertEqual(fake.values[("I7", "Status")], "In Progress")
        self.assertEqual(fake.values[("I7", "Worked by")], "agent")
        create = fake.writes[-1]
        self.assertIn("--draft", create)
        self.assertEqual(create[create.index("--base") + 1], "dev")
        self.assertTrue(create[create.index("--body") + 1].startswith("Refs #7\n"))
        self.assertEqual(fake.writes[0][:3], ["git", "push", "origin"], "the branch is the lock and comes first")

    def test_issue_not_on_the_board_is_added(self):
        fake = FakeRun(items=[])
        do_claim(fake)
        self.assertEqual(fake.values[("I-new", "Status")], "In Progress")

    def test_refusals_write_nothing(self):
        cases = {
            "human-only": FakeRun(the_issue=issue(labels=["human-only"])),
            "closed": FakeRun(the_issue=issue(state="CLOSED")),
            "other assignee": FakeRun(the_issue=issue(assignees=["them"])),
            "open PR, same login": FakeRun(the_issue=issue(assignees=["me"]), open_prs=[pull(3)]),
            "branch, same login": FakeRun(the_issue=issue(assignees=["me"]), branches={"feat/issue-7-old": "a"}),
            "on dev": FakeRun(items=[raw(7, "On dev")]),
            "done": FakeRun(items=[raw(7, "Done")]),
            "in progress, not mine": FakeRun(items=[raw(7, "In Progress")]),
        }
        for name, fake in cases.items():
            with self.subTest(name):
                with self.assertRaises(wf.Refused):
                    do_claim(fake)
                self.assertEqual(fake.writes, [])

    def test_resume_follow_up_and_unrelated_numbers_are_free(self):
        do_claim(FakeRun(the_issue=issue(assignees=["me"]), items=[raw(7, "In Progress")]))
        do_claim(FakeRun(items=[raw(7, "On dev")]), follow_up=True)
        do_claim(FakeRun(branches={"feat/issue-70-x": "a"}, open_prs=[pull(3, body="Refs #70")]))

    def test_dry_run_writes_nothing(self):
        fake = FakeRun()
        do_claim(fake, dry_run=True)
        self.assertEqual(fake.writes, [])

    def test_priority_is_only_a_hint(self):
        items = [raw(7, priority=None), raw(8, priority="P0 critical"), raw(9, priority="P0 critical", labels=["human-only"])]
        fake = FakeRun(items=items)
        branch, lines = do_claim(fake)
        self.assertTrue(branch)
        self.assertIn("hint: #7 has no priority on the board", lines)
        self.assertIn("hint: higher priority still free: #8 (P0)", lines)

    def test_each_failed_write_restores_the_old_state(self):
        def edit_of(field_id):
            return lambda a: a[:3] == ["gh", "project", "item-edit"] and field_id in a and a[-1] in ("In Progress", "agent")

        cases = {
            "push": lambda a: a[:2] == ["git", "push"],
            "assign": lambda a: a[:4] == ["gh", "api", "-X", "POST"],
            "status": edit_of("F-status"),
            "worked by": edit_of("F-worked"),
            "pr": lambda a: a[:3] == ["gh", "pr", "create"],
        }
        for name, fail in cases.items():
            with self.subTest(name):
                fake = FakeRun(items=[raw(7, "Todo", **{"worked by": "human"})], fail=fail)
                with self.assertRaises(subprocess.CalledProcessError):
                    do_claim(fake)
                self.assertEqual(fake.branches, {})
                self.assertEqual(fake.assignees, set())
                self.assertEqual(fake.values[("I7", "Status")], "Todo")
                self.assertEqual(fake.values.get(("I7", "Worked by"), "human"), "human")

    def test_rollback_keeps_a_branch_that_moved(self):
        fake = FakeRun()

        def fail(argv):
            if argv[:3] != ["gh", "pr", "create"]:
                return False
            fake.branches = {name: "other" for name in fake.branches}
            return True

        fake.fail = fail
        with self.assertRaises(subprocess.CalledProcessError):
            do_claim(fake)
        self.assertEqual(list(fake.branches.values()), ["other"])


class BoardTest(unittest.TestCase):
    ITEMS = [
        raw(7, "In Progress", assigned=["me"]),
        raw(8, "In Progress"),
        raw(5, "Todo", repo="other/private", priority="P0 critical"),
    ]

    def test_flags_and_foreign_repositories(self):
        fake = FakeRun(items=self.ITEMS, open_prs=[pull(3, updatedAt="2030-01-01T00:00:00Z")])
        lines = []
        wf.show_board(make_board(fake), log=lines.append, now=NOW)
        text = "\n".join(lines)
        self.assertIn("me | - | PR#3 draft | STALE", text)
        self.assertIn("NO-PR", text)
        self.assertNotIn("Title 5", text)
        self.assertEqual(fake.writes, [])

    def findings(self, items, state="open", open_prs=(), merged_prs=()):
        issues = [{"number": 7, "state": state, "state_reason": None, "assignees": []}]
        fake = FakeRun(items=items, issues=issues, open_prs=open_prs, merged_prs=merged_prs)
        lines = []
        code = wf.status_check(make_board(fake), log=lines.append)
        self.assertEqual(fake.writes, [])
        return code, "\n".join(lines)

    def test_drift_cases(self):
        cases = {
            "not on the board": ([], {}),
            "no status": ([raw(7, None)], {}),
            "todo with open PR": ([raw(7, "Todo")], {"open_prs": [pull(3)]}),
            "merged but in progress": ([raw(7, "In Progress")], {"merged_prs": [pull(3)]}),
            "done but open": ([raw(7, "Done")], {}),
            "closed but not done": ([raw(7, "On dev")], {"state": "closed"}),
        }
        for name, (items, kwargs) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.findings(items, **kwargs)[0], 1)

    def test_closed_as_duplicate_or_not_planned_is_no_drift(self):
        for reason in ("duplicate", "not_planned"):
            fake = FakeRun(items=[raw(7)], issues=[{"number": 7, "state": "closed", "state_reason": reason, "assignees": []}])
            self.assertEqual(wf.status_check(make_board(fake), log=lambda _: None), 0)

    def test_hints_do_not_fail(self):
        code, text = self.findings([raw(7, "In Progress", priority=None)])
        self.assertEqual(code, 0)
        self.assertIn("hint: #7 has no priority", text)
        self.assertIn("without an open PR", text)


class ReadyTest(unittest.TestCase):
    def ready(self, fake, number=None):
        return wf.ready(make_board(fake), fake, number, log=lambda _: None)

    PUSH = ["git", "push", "origin", "HEAD:refs/heads/feat/x"]
    READY = ["gh", "pr", "ready", "3", "--repo", REPO]

    def test_marks_ready_before_it_pushes_the_own_branch(self):
        # Pushing a draft first starts a second run that can cancel the ready one (#131).
        fake = FakeRun(open_prs=[pull(3, head="feat/x")])
        self.assertEqual(self.ready(fake), 0)
        self.assertEqual(fake.writes, [self.READY, self.PUSH])

    def test_ready_pr_is_only_pushed(self):
        fake = FakeRun(open_prs=[pull(3, head="feat/x", isDraft=False)])
        self.assertEqual(self.ready(fake), 0)
        self.assertEqual(fake.writes, [self.PUSH])

    def test_failed_push_turns_the_pr_back_into_a_draft(self):
        fake = FakeRun(open_prs=[pull(3, head="feat/x")], fail=lambda a: a[:2] == ["git", "push"])
        with self.assertRaises(subprocess.CalledProcessError):
            self.ready(fake)
        self.assertEqual(fake.writes, [self.READY, [*self.READY, "--undo"]])

    def test_failed_push_leaves_a_ready_pr_ready(self):
        fake = FakeRun(open_prs=[pull(3, head="feat/x", isDraft=False)], fail=lambda a: a[:2] == ["git", "push"])
        with self.assertRaises(subprocess.CalledProcessError):
            self.ready(fake)
        self.assertEqual(fake.writes, [])

    def test_failed_undo_is_reported_and_the_push_error_stays(self):
        fake = FakeRun(open_prs=[pull(3, head="feat/x")], fail=lambda a: a[:2] == ["git", "push"] or "--undo" in a)
        lines = []
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            wf.ready(make_board(fake), fake, None, log=lines.append)
        self.assertEqual(raised.exception.cmd[:2], ["git", "push"])
        self.assertIn("gh pr ready 3 --undo", "\n".join(lines))

    def test_nothing_is_pushed_when_marking_ready_fails(self):
        fake = FakeRun(open_prs=[pull(3, head="feat/x")], fail=lambda a: a[:3] == ["gh", "pr", "ready"])
        with self.assertRaises(subprocess.CalledProcessError):
            self.ready(fake)
        self.assertNotIn(self.PUSH, fake.calls)

    def test_refusals_write_nothing(self):
        def with_branch(name, **kwargs):
            fake = FakeRun(open_prs=[pull(3, **kwargs)])
            fake.current_branch = name
            return fake

        dirty = FakeRun(open_prs=[pull(3)])
        dirty.dirty = " M x\n"
        empty = FakeRun(open_prs=[pull(3)])
        empty.changed = ""
        cases = {
            "dev": (with_branch("dev", head="dev"), None),
            "main": (with_branch("main", head="main"), None),
            "dirty": (dirty, None),
            "no change": (empty, None),
            "base main": (with_branch("feat/x", base="main"), 3),
            "other branch": (with_branch("feat/y"), 3),
            "no Refs": (with_branch("feat/x", body="text"), None),
            "claim text": (with_branch("feat/x", body=wf.pr_body(7, "feat/x")), None),
            "title": (FakeRun(open_prs=[pull(3)], fail=lambda a: a[0] == "npx"), None),
        }
        for name, (fake, number) in cases.items():
            with self.subTest(name):
                with self.assertRaises(wf.Refused):
                    self.ready(fake, number)
                self.assertEqual(fake.writes, [])


class MainTest(unittest.TestCase):
    def test_refusal_exits_1_and_bad_numbers_exit_2(self):
        fake = FakeRun(the_issue=issue(labels=["human-only"]))
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self.assertEqual(wf.main(["claim", "7"], run=fake, env={"GITHUB_REPOSITORY": REPO}), 1)
            with self.assertRaises(SystemExit) as raised:
                wf.main(["claim", "7; rm"], run=fake, env={})
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("human-only", errors.getvalue())
        self.assertEqual(fake.writes, [])


if __name__ == "__main__":
    unittest.main()
