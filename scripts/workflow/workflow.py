#!/usr/bin/env python3
"""Workflow tooling behind ``make claim``, ``board``, ``status-check`` and ``pr`` (issue #35).

* ``claim <issue>``: refuse duplicate work, then push the branch ``<type>/issue-<n>-<slug>``
  (one empty commit on origin/dev), assign the issue, set Status and Worked by on the board
  and open a draft pull request into dev with ``Refs #n``. A failed step undoes the earlier ones.
* ``board``: who works on which item of this repository; flags STALE, DOUBLE and NO-PR.
* ``status-check``: compare the board with issues and pull requests; exit 1 on drift.
* ``pr [<number>]``: mark the draft pull request of the current branch ready, then push.

Priority findings are hints: they never block and never change the exit code.
Only items of this repository are read into the output; the board also holds other repositories.

Stdlib only. GitHub is reached through the ``gh`` CLI with your own login, the repository
through ``git``. Rules: Docs/documentation/strategy/process/workflows/issue-tracking.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ci"))
import project_status as ps  # noqa: E402

Runner = Callable[[list[str]], str]

HUMAN_ONLY = "human-only"
WORKED_BY_FIELD = "Worked by"
WORKED_BY = ("agent", "human")
STALE_HOURS = 48  # starting value, not measured
MERGED_PR_LIMIT = 500
TITLE_LIMIT = 100  # commitlint header-max-length
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
# The old Jira key in front of a migrated title, e.g. "[AT-278] ".
KEY_PREFIX_RE = re.compile(r"^\s*(\[[A-Za-z]+-\d+\]\s*)+")
CLAIM_PLACEHOLDER = "claimed with `make claim`, nothing built yet"


class Refused(Exception):
    """The command must not run. Nothing was written."""


def run_command(argv: list[str]) -> str:
    """Run one command with the caller's own environment and return stdout."""
    return ps.run_subprocess(argv, {})


# --- pure rules ---------------------------------------------------------------------------


def clean_title(title: str) -> str:
    """Return the issue title without the old ``[AT-n]`` key."""
    return KEY_PREFIX_RE.sub("", title).strip() or title.strip()


def slug_of(title: str) -> str:
    """Return up to four words of the title as an ASCII branch slug of at most 30 characters."""
    words = [w for w in re.split(r"[^a-z0-9]+", clean_title(title).lower().translate(UMLAUTS)) if w]
    slug = ""
    for word in words[:4]:
        candidate = f"{slug}-{word}" if slug else word
        if len(candidate) > 30:
            break
        slug = candidate
    return slug or (words[0][:30] if words else "work")


def commit_type(labels: set[str]) -> str:
    """Return the Conventional Commit type for the issue labels."""
    if "bug" in labels:
        return "fix"
    return "chore" if "enabler" in labels else "feat"


def branch_name(number: int, title: str, labels: set[str]) -> str:
    """Return ``<type>/issue-<n>-<slug>``."""
    return f"{commit_type(labels)}/issue-{number}-{slug_of(title)}"


def pr_title(number: int, title: str, labels: set[str]) -> str:
    """Return a commitlint-valid pull request title of at most ``TITLE_LIMIT`` characters."""
    subject = clean_title(title).rstrip(". ")
    if subject[1:2].islower():  # keep acronyms such as "CI" or "E-Mail"
        subject = subject[:1].lower() + subject[1:]
    head, tail = f"{commit_type(labels)}: ", f" (#{number})"
    return head + subject[: TITLE_LIMIT - len(head) - len(tail)].rstrip(". ") + tail


def carries_issue(branch: str, number: int) -> bool:
    """Return whether the branch name carries ``issue-<number>``."""
    return re.search(rf"(?<![a-z0-9])issue-{number}(?![0-9])", branch.lower()) is not None


def prs_for(number: int, prs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the pull requests into dev that name the issue in the body or the branch."""
    return [
        pr
        for pr in prs
        if pr.get("baseRefName") == "dev"
        and (number in ps.referenced_issues(pr.get("body")) or carries_issue(pr.get("headRefName", ""), number))
    ]


def claim_conflicts(
    issue: dict[str, Any],
    status: str | None,
    open_prs: list[dict[str, Any]],
    branches: list[str],
    login: str,
    follow_up: bool,
) -> list[str]:
    """Return every reason why the issue must not be claimed; an empty list means it is free.

    An own assignment alone is a half claim and does not block. An open pull request or an
    ``issue-<n>`` branch always blocks, also for the same login: parallel agents share it.
    ``follow_up`` waives only the On dev and Done status of a reopened or partly done issue.
    """
    number = issue["number"]
    found: list[str] = []
    if issue["state"] != "OPEN":
        found.append(f"issue #{number} is {issue['state']}")
    if HUMAN_ONLY in {label["name"] for label in issue.get("labels", [])}:
        found.append(f"issue #{number} is labelled {HUMAN_ONLY}: agents and tools do not pick it up")
    others = [a["login"] for a in issue.get("assignees", []) if a["login"] != login]
    if others:
        found.append(f"issue #{number} is assigned to {', '.join(others)}")
    for pr in prs_for(number, open_prs):
        found.append(f"open PR #{pr['number']} ({pr.get('headRefName')}) already names it")
    found += [f"branch origin/{b} already carries issue-{number}" for b in branches if carries_issue(b, number)]
    if status in (ps.ON_DEV, ps.DONE) and not follow_up:
        found.append(f'board status is "{status}": the work is merged (follow-up work: FOLLOW_UP=1)')
    mine = any(a["login"] == login for a in issue.get("assignees", []))
    if status == ps.IN_PROGRESS and not mine:
        found.append(f'board status is "{ps.IN_PROGRESS}" and you are not assigned: ask who works on it')
    return found


def rank(priority: str | None) -> int:
    """Return 0 for P0 to 3 for P3, 9 without a priority."""
    match = re.match(r"P([0-9])", priority or "")
    return int(match.group(1)) if match else 9


def priority_hints(number: int, items: dict[int, dict[str, Any]]) -> list[str]:
    """Return hints about the priority of the claimed issue. Never a refusal."""
    own = items.get(number, {}).get("priority")
    hints = [] if own else [f"#{number} has no priority on the board"]
    higher = sorted(
        (rank(item["priority"]), n)
        for n, item in items.items()
        if n != number
        and item["status"] == ps.TODO
        and rank(item["priority"]) < min(rank(own), 2)  # only free P0 and P1 are worth a hint
        and not item["assignees"]
        and HUMAN_ONLY not in item["labels"]
    )
    if higher:
        hints.append("higher priority still free: " + ", ".join(f"#{n} (P{r})" for r, n in higher[:5]))
    return hints


def pr_body(number: int, branch: str) -> str:
    """Return the body of the draft pull request a claim opens."""
    return "\n".join(
        [
            f"Refs #{number}",
            "",
            "## Goal and context",
            "",
            f"See the issue. Branch `{branch}`.",
            "",
            "## Handoff",
            "",
            f"- State: {CLAIM_PLACEHOLDER}",
            "- Open decisions: none yet",
            "",
            "## Test evidence",
            "",
            "Not yet.",
        ]
    )


def age_hours(iso: str, now: datetime) -> int:
    """Return the whole hours between an ISO timestamp and ``now``."""
    return max(0, int((now - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() // 3600))


def board_lines(items: dict[int, dict[str, Any]], open_prs: list[dict[str, Any]], now: datetime, stale_hours: int) -> list[str]:
    """Return the board of this repository as text lines, one section per status."""
    lines: list[str] = []
    for status in (ps.IN_PROGRESS, ps.ON_DEV, ps.TODO):
        numbers = sorted((n for n, i in items.items() if i["status"] == status), key=lambda n: (rank(items[n]["priority"]), n))
        lines.append(f"{status} ({len(numbers)})")
        for number in numbers:
            item = items[number]
            prs = prs_for(number, open_prs)
            flags = [HUMAN_ONLY] if HUMAN_ONLY in item["labels"] else []
            if status == ps.IN_PROGRESS:
                if not prs:
                    flags.append("NO-PR")
                if len(prs) > 1 or len(item["assignees"]) > 1:
                    flags.append("DOUBLE")
                if prs and all(age_hours(pr["updatedAt"], now) > stale_hours for pr in prs):
                    flags.append("STALE")
            details = [
                f"P{rank(item['priority'])}" if rank(item["priority"]) < 9 else "P-",
                ",".join(item["assignees"]) or "-",
                item["worked_by"] or "-",
                ",".join(f"PR#{pr['number']}{' draft' if pr.get('isDraft') else ''}" for pr in prs) or "-",
                *flags,
            ]
            lines.append(f"  #{number:<4} {' | '.join(details)} | {item['title'][:70]}")
    done = sum(1 for i in items.values() if i["status"] == ps.DONE)
    lines.append(f"{ps.DONE}: {done} item(s) not listed.")
    return lines


def status_findings(
    items: dict[int, dict[str, Any]],
    issues: list[dict[str, Any]],
    open_prs: list[dict[str, Any]],
    merged_prs: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """Return (drift, hints). Drift fails ``status-check``; hints never do."""
    drift: list[str] = []
    hints: list[str] = []
    for issue in sorted(issues, key=lambda i: i["number"]):
        number, is_open = issue["number"], issue["state"] == "OPEN"
        item = items.get(number)
        if item is None:
            if is_open:
                drift.append(f"#{number} is open but not on the board")
            continue
        status = item["status"]
        if not is_open:
            if status != ps.DONE and issue.get("stateReason") not in ("NOT_PLANNED", "DUPLICATE"):
                drift.append(f'#{number} is closed but its status is "{status or "-"}"')
            continue
        if status is None:
            drift.append(f"#{number} has no status")
            continue
        if not item["priority"]:
            hints.append(f"#{number} has no priority")
        open_named = prs_for(number, open_prs)
        merged = [p for p in merged_prs if p.get("baseRefName") == "dev" and number in ps.referenced_issues(p.get("body"))]
        if status == ps.DONE:
            drift.append(f'#{number} is open but its status is "{ps.DONE}"')
        elif status == ps.TODO and open_named:
            drift.append(f'#{number} is "{ps.TODO}" but PR #{open_named[0]["number"]} is open')
        elif status in (ps.TODO, ps.IN_PROGRESS) and merged and not open_named:
            drift.append(f'#{number} is "{status}" but PR #{merged[0]["number"]} is merged into dev (expected "{ps.ON_DEV}")')
        elif status == ps.IN_PROGRESS and not open_named:
            hints.append(f'#{number} is "{ps.IN_PROGRESS}" without an open PR into dev')
    return drift, hints


# --- GitHub and git -----------------------------------------------------------------------


class Board(ps.Board):
    """The calls of ``project_status.Board`` plus what the workflow commands need."""

    def __init__(self, run: Runner, repo: str, owner: str, number: str) -> None:
        super().__init__(lambda argv, _env: run(argv), repo, "", "", owner=owner, number=number)

    def detailed_items(self, issues: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
        """Return this repository's board items with status, priority, worked by and labels.

        ``gh project item-list`` has no assignees, so they come from ``issues``.
        """
        data = self._project_json(
            ["project", "item-list", self.number, "--owner", self.owner, "--limit", str(ps.ITEM_LIMIT), "--format", "json"]
        )
        raw_items = data.get("items", [])
        if len(raw_items) >= ps.ITEM_LIMIT:
            raise SystemExit(f"the board has {ps.ITEM_LIMIT} or more items (item-list limit reached)")
        own, _ = ps.items_by_issue(raw_items, self.repo)
        by_id = {raw["id"]: raw for raw in raw_items}
        assignees = {i["number"]: i["assignees"] for i in issues}
        result: dict[int, dict[str, Any]] = {}
        for number, item in own.items():
            raw = by_id[item["id"]]
            result[number] = {
                **item,
                "priority": raw.get("priority"),
                "worked_by": raw.get("worked by"),
                "labels": raw.get("labels") or [],
                "assignees": assignees.get(number, []),
                "title": raw.get("title") or (raw.get("content") or {}).get("title", ""),
            }
        return result

    def fields(self) -> tuple[str, dict[str, tuple[str, dict[str, str]]]]:
        """Return (project id, field name -> (field id, option id by name)) for single-select fields."""
        project = self._project_json(["project", "view", self.number, "--owner", self.owner, "--format", "json"])
        data = self._project_json(["project", "field-list", self.number, "--owner", self.owner, "--format", "json"])
        fields = {f["name"]: (f["id"], {o["name"]: o["id"] for o in f["options"]}) for f in data["fields"] if "options" in f}
        return project["id"], fields

    def set_field(self, item_id: str, name: str, value: str | None, meta: tuple[str, dict]) -> None:
        """Write one single-select value to a board item; None clears it."""
        project_id, fields = meta
        field_id, options = fields[name]
        argv = ["project", "item-edit", "--id", item_id, "--project-id", project_id, "--field-id", field_id]
        argv += ["--clear"] if value is None else ["--single-select-option-id", options[value]]
        self._project(argv)

    def add_item(self, url: str) -> str:
        """Add an issue to the board and return the item id."""
        return self._project_json(["project", "item-add", self.number, "--owner", self.owner, "--url", url, "--format", "json"])["id"]

    def prs(self, state: str, limit: int, base: str | None = "dev") -> list[dict[str, Any]]:
        """Return pull requests of one state."""
        argv = ["pr", "list", "--repo", self.repo, "--state", state, "--limit", str(limit)]
        argv += ["--base", base] if base else []
        argv += ["--json", "number,body,headRefName,baseRefName,isDraft,updatedAt"]
        found = self._json(argv, {})
        if state == "open" and len(found) >= limit:
            raise SystemExit(f"{limit} or more open PRs (pr list limit reached)")
        return found

    def issue(self, number: int) -> dict[str, Any]:
        """Return one issue."""
        return self._json(["issue", "view", str(number), "--repo", self.repo, "--json", "number,title,state,labels,assignees,url"], {})

    def issues(self) -> list[dict[str, Any]]:
        """Return all issues of the repository, open and closed, over REST (which knows the close reason)."""
        out = self.run(
            [
                "gh",
                "api",
                "--paginate",
                f"repos/{self.repo}/issues?state=all&per_page=100",
                "--jq",
                ".[] | select(.pull_request | not) | {number, state, state_reason, assignees: [.assignees[].login]} | @json",
            ],
            {},
        )
        found = [json.loads(line) for line in out.splitlines() if line]
        return [{**i, "state": i["state"].upper(), "stateReason": (i["state_reason"] or "").upper()} for i in found]

    def assign(self, number: int, login: str, add: bool) -> None:
        """Add or remove one assignee over REST."""
        self.run(
            ["gh", "api", "-X", "POST" if add else "DELETE", f"repos/{self.repo}/issues/{number}/assignees", "-f", f"assignees[]={login}"],
            {},
        )


def remote_branches(run: Runner) -> list[str]:
    """Return the branch names on origin."""
    out = run(["git", "ls-remote", "--heads", "origin"])
    return [line.split("\t", 1)[1].removeprefix("refs/heads/") for line in out.splitlines() if "\t" in line]


# --- commands -----------------------------------------------------------------------------


def claim(
    board: Board,
    run: Runner,
    number: int,
    *,
    worked_by: str,
    follow_up: bool = False,
    dry_run: bool = False,
    log: Callable[[str], None] = print,
    nonce: Callable[[], str] = lambda: uuid.uuid4().hex,
) -> str | None:
    """Claim one issue and return the branch name. Any failure after the first write is undone."""
    if worked_by not in WORKED_BY:
        raise Refused(f"WORKED_BY must be one of {', '.join(WORKED_BY)}")
    run(["git", "fetch", "--quiet", "origin", "dev"])
    login = run(["gh", "api", "user", "-q", ".login"]).strip()
    issue = board.issue(number)
    items = board.detailed_items(board.issues())
    item = items.get(number)
    conflicts = claim_conflicts(
        issue, item["status"] if item else None, board.prs("open", ps.OPEN_PR_LIMIT), remote_branches(run), login, follow_up
    )
    if conflicts:
        raise Refused("\n".join(f"  - {c}" for c in conflicts))
    labels = {label["name"] for label in issue.get("labels", [])}
    branch = branch_name(number, issue["title"], labels)
    title = pr_title(number, issue["title"], labels)
    for hint in priority_hints(number, items):
        log(f"hint: {hint}")
    if dry_run:
        log(
            f"Dry run, nothing was written. Would push {branch}, assign {login}, set {ps.IN_PROGRESS} / {worked_by}, open draft PR: {title}"
        )
        return branch

    meta = board.fields()
    for name, value in ((ps.STATUS_FIELD, ps.IN_PROGRESS), (WORKED_BY_FIELD, worked_by)):
        if value not in meta[1].get(name, ("", {}))[1]:
            raise Refused(f'board field "{name}" has no option "{value}"')

    # An empty commit on origin/dev, made without touching the checkout. The nonce gives two
    # concurrent claims different commits, so the second push is rejected: the branch is the lock.
    message = f"chore: claim issue {number}\n\nRefs #{number}\nClaim-Id: {nonce()}"
    sha = run(["git", "commit-tree", "origin/dev^{tree}", "-p", "origin/dev", "-m", message]).strip()
    undo: list[tuple[str, Callable[[], None]]] = []

    def delete_branch() -> None:
        found = run(["git", "ls-remote", "origin", f"refs/heads/{branch}"]).split()
        if found and found[0] == sha:
            run(["git", "push", "origin", "--delete", branch])

    try:
        log(f"pushing origin/{branch} (the pre-push hook runs, this takes a while)")
        # Registered before the push (an interrupt may arrive after the server took it); it only deletes our own commit.
        undo.append((f"delete branch origin/{branch}", delete_branch))
        run(["git", "push", "origin", f"{sha}:refs/heads/{branch}"])

        if login not in {a["login"] for a in issue.get("assignees", [])}:
            undo.append((f"remove assignee {login} from #{number}", lambda: board.assign(number, login, False)))
            board.assign(number, login, True)

        item_id = item["id"] if item else board.add_item(issue["url"])
        for name, value, old in (
            (ps.STATUS_FIELD, ps.IN_PROGRESS, item["status"] if item else ps.TODO),
            (WORKED_BY_FIELD, worked_by, item["worked_by"] if item else None),
        ):
            undo.append((f'set {name} of #{number} back to "{old or "-"}"', lambda n=name, o=old: board.set_field(item_id, n, o, meta)))
            board.set_field(item_id, name, value, meta)

        url = run(
            [
                "gh",
                "pr",
                "create",
                "--repo",
                board.repo,
                "--draft",
                "--base",
                "dev",
                "--head",
                branch,
                "--title",
                title,
                "--body",
                pr_body(number, branch),
            ]
        ).strip()
    except BaseException:
        for label, step in reversed(undo):
            try:
                step()
                log(f"undone: {label}")
            except Exception as error:  # report and go on: the other steps must still run
                log(f"could not {label}: {error}. Do it by hand.")
        raise
    log(f"claimed #{number}: {url}")
    log(f"next: git fetch origin && git worktree add ../akt-wt-{number} {branch}, then make agent-setup there")
    return branch


def show_board(board: Board, log: Callable[[str], None] = print, now: datetime | None = None, stale_hours: int = STALE_HOURS) -> int:
    """Print the board of this repository."""
    lines = board_lines(
        board.detailed_items(board.issues()), board.prs("open", ps.OPEN_PR_LIMIT), now or datetime.now(timezone.utc), stale_hours
    )
    log("\n".join(lines))
    return 0


def status_check(board: Board, log: Callable[[str], None] = print) -> int:
    """Print drift and hints; return 1 when there is drift."""
    issues = board.issues()
    drift, hints = status_findings(
        board.detailed_items(issues), issues, board.prs("open", ps.OPEN_PR_LIMIT), board.prs("merged", MERGED_PR_LIMIT)
    )
    for hint in hints:
        log(f"hint: {hint}")
    for finding in drift:
        log(f"drift: {finding}")
    log(f"status-check: {len(drift)} drift, {len(hints)} hint(s).")
    return 1 if drift else 0


def ready(
    board: Board,
    run: Runner,
    number: int | None,
    *,
    log: Callable[[str], None] = print,
) -> int:
    """Mark the pull request of the current branch into dev ready, then push the branch."""
    try:
        branch = run(["git", "symbolic-ref", "--short", "-q", "HEAD"]).strip()
    except subprocess.CalledProcessError:
        branch = ""
    if branch in ("", "main", "dev"):
        raise Refused(f"{branch or 'a detached HEAD'} has no pull request to mark ready")
    if run(["git", "status", "--porcelain"]).strip():
        raise Refused("uncommitted changes: commit them first, what is pushed must be what you checked")
    fields = "number,title,body,headRefName,baseRefName,isDraft,state,isCrossRepository"
    if number is None:
        found = board._json(["pr", "list", "--repo", board.repo, "--state", "open", "--head", branch, "--json", fields], {})
        found = [p for p in found if not p.get("isCrossRepository")]
        if len(found) != 1:
            raise Refused(f"branch {branch} has {len(found)} open pull requests, expected one (make claim, or PR=<n>)")
        pr = found[0]
    else:
        pr = board._json(["pr", "view", str(number), "--repo", board.repo, "--json", fields], {})
    if pr["state"] != "OPEN" or pr["baseRefName"] != "dev":
        raise Refused(f"PR #{pr['number']} is not an open pull request into dev")
    if pr["headRefName"] != branch or pr.get("isCrossRepository"):
        raise Refused(f"PR #{pr['number']} does not belong to the current branch {branch}")
    if not ps.referenced_issues(pr["body"]):
        raise Refused(f"PR #{pr['number']} names no issue: add `Refs #<n>` to its body")
    if CLAIM_PLACEHOLDER in (pr["body"] or ""):
        raise Refused(f"PR #{pr['number']} still has the claim text under Handoff: describe the change first")
    run(["git", "fetch", "--quiet", "origin", "dev"])
    if not run(["git", "diff", "--name-only", "origin/dev...HEAD"]).strip():
        raise Refused("the branch changes no file compared with origin/dev")
    with tempfile.TemporaryDirectory() as folder:
        message = Path(folder) / "title"
        message.write_text(pr["title"] + "\n", encoding="utf-8")
        try:
            run(["npx", "--no", "--", "commitlint", "--edit", str(message)])
        except subprocess.CalledProcessError as error:
            raise Refused(f"the PR title fails commitlint: {pr['title']}\n{error.stdout or ''}") from error

    # Ready first: a push to a draft starts a run that fails on purpose ("draft, not checked"), and
    # it can end up newer than the ready run and keep the pull request blocked (#131).
    was_draft = pr["isDraft"]
    ready_command = ["gh", "pr", "ready", str(pr["number"]), "--repo", board.repo]
    if was_draft:
        run(ready_command)
    try:
        # Explicit refspec: a worktree branch may track origin/dev, a bare `git push` must not decide the target.
        run(["git", "push", "origin", f"HEAD:refs/heads/{branch}"])
    except BaseException:  # the pre-push hook may fail: do not leave unpushed work marked ready
        if was_draft:
            try:
                run([*ready_command, "--undo"])
                log(f"undone: PR #{pr['number']} is a draft again")
            except Exception as error:  # report it, the push error is the one to raise
                log(f"could not turn PR #{pr['number']} back into a draft: {error}. Run: gh pr ready {pr['number']} --undo")
        raise
    log(f"PR #{pr['number']} is ready for review." if was_draft else f"pushed; PR #{pr['number']} is already ready.")
    return 0


def positive(value: str) -> int:
    """argparse type: an issue or pull request number."""
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise argparse.ArgumentTypeError(f"not a number: {value!r}")
    return int(value)


def main(argv: list[str], run: Runner = run_command, env: Mapping[str, str] | None = None) -> int:
    """CLI entry point; see the module docstring."""
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(prog="workflow.py")
    sub = parser.add_subparsers(dest="mode", required=True)
    claim_parser = sub.add_parser("claim")
    claim_parser.add_argument("issue", type=positive)
    claim_parser.add_argument("--dry-run", action="store_true")
    sub.add_parser("board")
    sub.add_parser("status-check")
    pr_parser = sub.add_parser("pr")
    pr_parser.add_argument("number", nargs="?", type=lambda v: positive(v) if v else None)
    args = parser.parse_args(argv)
    owner, number = ps.board_target(env)
    try:
        repo = env.get("GITHUB_REPOSITORY") or run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"]).strip()
        board = Board(run, repo, owner, number)
        if args.mode == "claim":
            worked_by = env.get("WORKED_BY") or "agent"
            claim(board, run, args.issue, worked_by=worked_by, follow_up=env.get("FOLLOW_UP") == "1", dry_run=args.dry_run)
            return 0
        if args.mode == "board":
            hours = env.get("CLAIM_STALE_HOURS", "")
            return show_board(board, stale_hours=int(hours) if hours.isdigit() else STALE_HOURS)
        if args.mode == "status-check":
            return status_check(board)
        return ready(board, run, args.number)
    except Refused as refusal:
        print(f"{args.mode} refused, nothing was written:\n{refusal}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        # stderr was already printed by the runner; the hooks write their findings to stdout.
        print(f"{args.mode} failed: {' '.join(error.cmd[:3])}\n{(error.stdout or '')[-3000:]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
