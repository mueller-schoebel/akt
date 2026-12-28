#!/usr/bin/env python3
"""AT-276: keep the project board status in sync with pull requests and releases.

* ``event``: a pull request into ``dev`` is opened, reopened, edited, marked ready
  or turned into a draft -> referenced Todo issues go to In Progress. Merged (the
  ``closed`` event only; a body edit after the merge moves nothing) -> referenced
  issues go to On dev. Closed without merge -> In Progress goes back to Todo,
  unless another open pull request into dev still names the issue.
* ``release``: a release (a ``v*`` tag on main, created by ``release.yml``) ->
  the issues of the pull requests into dev in that release that are On dev are
  closed (completed, with a "Released in" comment) and set to Done. The release
  pull requests are the first-parent merges on main; the dev pull requests are the
  first-parent merges of dev that each release merge brings in. Commit subjects of
  feature branches never count. A ``Keep-open: #n, #m`` line in the release pull
  request body (base main, head dev) leaves those issues untouched; references in
  that body are not candidates. A dev pull request whose body was edited after its
  merge gives no candidates (warning in the summary). A candidate that is still Todo
  or In Progress, and a release range without release pull requests, are warnings too.

Done is never moved back by a pull request event. Referenced issues are read from
``Refs``, ``Closes``, ``Fixes`` and ``Resolves`` lines (``#n``, lists allowed), never
from fenced code blocks, ``>`` quotes, inline code or HTML comments, nor after a
negation such as "does not fix".

Board: owner and number come from ``BOARD_OWNER`` and ``BOARD_NUMBER`` (repository
variables in the workflow); unset or empty means the old org board ``mueller-schoebel``/``1``.
The owner may be an organisation or a user account (``gh project --owner`` takes both).

Tokens: project fields need ``PROJECT_TOKEN`` (for a user-account board a classic PAT with
the ``repo`` and ``project`` scopes, see issue-tracking.md). Issues and pull requests use ``GITHUB_TOKEN``.
When gh answers ``unknown owner type`` to a project call, the run stops with a hint on the
token (see ``owner_type_hint``). Board items the project token cannot read (no content) are
counted and reported, never guessed.

Usage::

    python3 scripts/ci/project_status.py event <event.json> [--dry-run]
    python3 scripts/ci/project_status.py release [--head-sha SHA] [--tag=vX.Y.Z] [--dry-run]

Stdlib only. GitHub is reached through the ``gh`` CLI, the repository through ``git``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

DEFAULT_OWNER = "mueller-schoebel"  # old org board; BOARD_OWNER overrides
DEFAULT_NUMBER = "1"  # "AdventskalenderTombola Roadmap"; BOARD_NUMBER overrides
OWNER_RE = re.compile(r"[A-Za-z0-9-]+")
BOARD_NUMBER_RE = re.compile(r"[0-9]+")
STATUS_FIELD = "Status"
TODO, IN_PROGRESS, ON_DEV, DONE = "Todo", "In Progress", "On dev", "Done"
# gh's answer when the token cannot resolve the board owner (issue #958); matched case-insensitively.
OWNER_TYPE_ERROR = "unknown owner type"

# Lists longer than these limits are cut off silently by gh, so reaching one aborts the run.
ITEM_LIMIT = 1000
OPEN_PR_LIMIT = 300
# Waits in seconds before asking for an issue state again after a rate limit answer.
RATE_LIMIT_DELAYS = (10, 30, 60)
MAIN_REF = "refs/heads/main"  # the release job checks out main

TAG_RE = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.]+)?")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
QUOTE_RE = re.compile(r"^\s*>")
CODE_SPAN_RE = re.compile(r"`[^`\n]*`")
# One \s* per position: two adjacent ones backtrack quadratically on long blank runs.
REF_RE = re.compile(
    r"\b(?:refs?|closes?|closed|fix(?:es|ed)?|resolves?|resolved)\b:?\s*"
    r"(#[0-9]+(?:\s*(?:(?:,|and|und|&)\s*)?#[0-9]+)*)",
    re.IGNORECASE,
)
# Directly before a keyword, on the same line (markdown emphasis allowed in between).
NEGATION_RE = re.compile(r"(?:\bnot|n't|n\u2019t|\bnever|\bcannot)[*_]*[ \t]+[*_]*$", re.IGNORECASE)
NUMBER_RE = re.compile(r"#([0-9]+)")
KEEP_OPEN_RE = re.compile(r"^[ \t]*keep-open[ \t]*:[ \t]*(.+)$", re.IGNORECASE | re.MULTILINE)
MERGE_SUBJECT_RE = re.compile(r"^Merge pull request #(\d+) from ")
PR_QUERY = (
    "query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){"
    "pullRequest(number:$number){number body baseRefName headRefName mergedAt lastEditedAt state}}}"
)

Runner = Callable[[list[str], Mapping[str, str]], str]


class Row(NamedTuple):
    """One planned decision for an issue. ``new`` None means no status change."""

    issue: int
    old: str | None
    new: str | None
    close: bool
    reason: str


def strip_comments(line: str) -> tuple[str, int | None]:
    """Return the line without its closed HTML comments and the position of an unclosed ``<!--``.

    Plain ``find`` calls: a regex backtracks quadratically on a long run of unclosed markers.
    """
    kept: list[str] = []
    pos = 0
    while True:
        start = line.find("<!--", pos)
        end = line.find("-->", start + 4) if start >= 0 else -1
        if end < 0:
            break
        kept.append(line[pos:start])
        pos = end + 3
    opens = sum(map(len, kept)) + start - pos if start >= 0 else None
    return "".join(kept) + line[pos:], opens


def plain_text(body: str | None) -> str:
    """Return the body without fenced code blocks, ``>`` quotes, inline code and HTML comments.

    A ``<!--`` opens a comment over several lines only when a later line closes it;
    otherwise it is text, so a stray marker cannot hide a ``Keep-open`` line.
    """
    source = (body or "").splitlines()
    last_end = max((n for n, line in enumerate(source) if "-->" in line), default=-1)
    lines: list[str] = []
    fence: str | None = None
    comment = False
    for index, line in enumerate(source):
        if comment:
            _, end, line = line.partition("-->")
            if not end:
                continue
            comment = False
        match = FENCE_RE.match(line)
        if fence is None and match:
            fence = match.group(1)
            continue
        if fence is not None:
            if match and match.group(1) == fence:
                fence = None
            continue
        if QUOTE_RE.match(line):
            continue
        line, opens = strip_comments(CODE_SPAN_RE.sub("", line))
        if opens is not None and index < last_end:
            line, comment = line[:opens], True
        lines.append(line)
    return "\n".join(lines)


def referenced_issues(body: str | None) -> list[int]:
    """Return the issue numbers a pull request body references, in order, without duplicates."""
    found: list[int] = []
    text = plain_text(body)
    for match in REF_RE.finditer(text):
        if NEGATION_RE.search(text, max(0, match.start() - 20), match.start()):
            continue
        for number in NUMBER_RE.findall(match.group(1)):
            if int(number) not in found:
                found.append(int(number))
    return found


def keep_open(body: str | None) -> set[int]:
    """Return the issue numbers named in ``Keep-open:`` lines of a release pull request body."""
    numbers: set[int] = set()
    for line in KEEP_OPEN_RE.findall(plain_text(body)):
        numbers.update(int(n) for n in NUMBER_RE.findall(line))
    return numbers


def version_tag(value: str) -> str:
    """argparse type: a ``v*`` release tag such as ``v3.9.0`` or ``v3.9.0-rc.1``."""
    if not TAG_RE.fullmatch(value):
        raise argparse.ArgumentTypeError(f"not a release tag: {value!r}")
    return value


def pr_numbers(subjects: list[str]) -> list[int]:
    """Return the pull request numbers of GitHub merge commit subjects, in order."""
    numbers: list[int] = []
    for subject in subjects:
        match = MERGE_SUBJECT_RE.match(subject)
        if match and int(match.group(1)) not in numbers:
            numbers.append(int(match.group(1)))
    return numbers


def event_rows(
    action: str,
    pr: dict[str, Any],
    items: dict[int, dict[str, Any]],
    other_open_refs: set[int],
) -> list[Row]:
    """Return the status decisions for one pull request event. Pure: no gh or git calls.

    ``pr`` has ``number``, ``body``, ``base``, ``state`` ("open" or "closed") and
    ``merged``. ``items`` maps issue number to ``{"status": ...}`` for the board.
    ``other_open_refs`` are issues named by other open pull requests into dev.
    """
    if pr["base"] != "dev":
        return []
    rows: list[Row] = []
    for issue in referenced_issues(pr["body"]):
        item = items.get(issue)
        if item is None:
            continue
        status = item.get("status")
        target = None
        # Decided from the pull request state, not the action: when the runs of one PR are
        # coalesced, the last run still ends in the status its final state implies.
        if pr["merged"]:
            # Only the merge itself counts. An edit after the merge could add a reference
            # that was never part of the merged change (and would then be closed on release).
            if action == "closed" and status not in (ON_DEV, DONE):
                target = ON_DEV
        elif pr["state"] == "closed":
            if status == IN_PROGRESS and issue not in other_open_refs:
                target = TODO
        elif status == TODO:
            target = IN_PROGRESS
        if target is not None:
            rows.append(Row(issue, status, target, False, f"PR #{pr['number']} {action}"))
    return rows


def release_rows(
    candidates: list[int],
    keep: set[int],
    items: dict[int, dict[str, Any]],
    open_issues: set[int],
    label: str,
) -> list[Row]:
    """Return one row per candidate issue of a release. Pure: no gh or git calls.

    Only issues that are On dev and not kept open change: they are closed (when still
    open) and set to Done. Every other candidate gets a row with ``new`` None.
    """
    rows: list[Row] = []
    for issue in candidates:
        item = items.get(issue)
        status = item.get("status") if item else None
        if issue in keep:
            rows.append(Row(issue, status, None, False, "Keep-open"))
        elif item is None:
            rows.append(Row(issue, None, None, False, "not on the board"))
        elif status != ON_DEV:
            rows.append(Row(issue, status, None, False, f"status is {status}, not On dev"))
        else:
            rows.append(Row(issue, status, DONE, issue in open_issues, f"released in {label}"))
    return rows


def release_candidates(
    dev_prs: list[dict[str, Any]], release_prs: list[dict[str, Any]]
) -> tuple[list[int], set[int], list[str]]:
    """Return (candidate issues in PR order, Keep-open issues, warnings) for a release.

    Candidates only come from merged pull requests into dev whose body was not edited
    after the merge. Keep-open lines are only read from release pull requests (base
    main, head dev); their references are never candidates.
    """
    issues: list[int] = []
    keep: set[int] = set()
    warnings: list[str] = []
    for pr in dev_prs:
        if pr.get("state") != "MERGED" or pr.get("baseRefName") != "dev":
            warnings.append(f"PR #{pr['number']} is not a merged PR into dev, ignored")
            continue
        edited, merged_at = pr.get("lastEditedAt"), pr.get("mergedAt")
        if not merged_at:
            warnings.append(f"PR #{pr['number']}: no merge time, its references are ignored")
            continue
        if edited and edited > merged_at:
            warnings.append(f"PR #{pr['number']}: body edited after the merge ({edited}), its references are ignored")
            continue
        for issue in referenced_issues(pr.get("body")):
            if issue not in issues:
                issues.append(issue)
    for pr in release_prs:
        if pr.get("baseRefName") == "main" and pr.get("headRefName") == "dev":
            keep |= keep_open(pr.get("body"))
    return issues, keep, warnings


def items_by_issue(raw_items: list[dict[str, Any]], repo: str) -> tuple[dict[int, dict[str, Any]], int]:
    """Return (issue -> {"id", "status"}, count of items without readable content).

    Draft items and items of other repositories are ignored, not counted.
    """
    result: dict[int, dict[str, Any]] = {}
    unreadable = 0
    for raw in raw_items:
        content = raw.get("content") or {}
        if not content or (content.get("type") == "Issue" and "number" not in content):
            unreadable += 1
            continue
        if content.get("type") != "Issue" or str(content.get("repository", "")).casefold() != repo.casefold():
            continue
        result[content["number"]] = {"id": raw["id"], "status": raw.get("status")}
    return result, unreadable


def board_target(env: Mapping[str, str]) -> tuple[str, str]:
    """Return (owner, number) of the board from ``BOARD_OWNER``/``BOARD_NUMBER``, else the defaults.

    An empty value counts as unset. Anything else must be a plain login or a plain number,
    because both end up as ``gh`` arguments; otherwise the run stops before any call.
    """
    owner = env.get("BOARD_OWNER") or DEFAULT_OWNER
    number = env.get("BOARD_NUMBER") or DEFAULT_NUMBER
    if not OWNER_RE.fullmatch(owner):
        raise SystemExit("::error::BOARD_OWNER must match [A-Za-z0-9-]+")
    if not BOARD_NUMBER_RE.fullmatch(number):
        raise SystemExit("::error::BOARD_NUMBER must be digits only")
    return owner, number


def owner_type_hint(argv: list[str]) -> str:
    """Return the error text for ``unknown owner type`` from the failing ``gh project`` command ``argv``.

    The first line is the GitHub Actions annotation and carries the gist alone: which token is most
    likely wrong. ``argv`` holds no token (the token travels in GH_TOKEN), so none can appear here.
    """
    return "\n".join(
        [
            f"::error::{' '.join(argv)} failed with \"{OWNER_TYPE_ERROR}\": PROJECT_TOKEN (environment project-status) "
            "most likely cannot read the board. Check that token, not the script.",
            "Likely causes:",
            '  1. PROJECT_TOKEN is a classic PAT without both scopes "repo" and "project". A user-account board '
            "may also need read:org or read:user.",
            "  2. An older token with the same name still exists and is the one stored. Revoke the old token "
            "and store the new one.",
            "  3. The token has expired or was revoked.",
            "How to check (replace <token> with the PROJECT_TOKEN value, never paste it into a log):",
            "  GH_TOKEN=<token> gh auth status   # lists the scopes of the token",
            "  GH_TOKEN=<token> gh api user      # fails with 401 if the token is invalid or expired",
            "Your local `gh auth status` shows your own login, not the token that CI uses.",
        ]
    )


class Board:
    """Every GitHub call the script makes. Project calls use PROJECT_TOKEN, repo calls GITHUB_TOKEN."""

    def __init__(
        self,
        run: Runner,
        repo: str,
        project_token: str,
        repo_token: str,
        *,
        owner: str = DEFAULT_OWNER,
        number: str = DEFAULT_NUMBER,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.run = run
        self.sleep = sleep
        self.repo = repo
        self.owner = owner
        self.number = number
        self.project_env = {"GH_TOKEN": project_token}
        self.repo_env = {"GH_TOKEN": repo_token}

    def _json(self, args: list[str], env: Mapping[str, str]) -> Any:
        return json.loads(self.run(["gh", *args], env) or "null")

    def _project(self, args: list[str]) -> str:
        """Run one ``gh project`` call with PROJECT_TOKEN and return its stdout.

        ``unknown owner type`` means the token cannot resolve the board owner: a token problem,
        so the run stops with ``owner_type_hint`` instead of a traceback. Other failures propagate.
        """
        argv = ["gh", *args]
        try:
            return self.run(argv, self.project_env)
        except subprocess.CalledProcessError as error:
            if OWNER_TYPE_ERROR not in (error.stderr or "").casefold():
                raise
            raise SystemExit(owner_type_hint(argv)) from error

    def _project_json(self, args: list[str]) -> Any:
        return json.loads(self._project(args) or "null")

    def items(self) -> tuple[dict[int, dict[str, Any]], int]:
        """Return the board's issue items and the count of items without readable content."""
        data = self._project_json(
            ["project", "item-list", self.number, "--owner", self.owner, "--limit", str(ITEM_LIMIT), "--format", "json"],
        )
        raw_items = data.get("items", [])
        if len(raw_items) >= ITEM_LIMIT:
            raise SystemExit(f"::error::the board has {ITEM_LIMIT} or more items (item-list limit reached); raise ITEM_LIMIT")
        return items_by_issue(raw_items, self.repo)

    def status_ids(self) -> tuple[str, str, dict[str, str]]:
        """Return (project id, Status field id, option id by option name)."""
        project = self._project_json(["project", "view", self.number, "--owner", self.owner, "--format", "json"])
        fields = self._project_json(["project", "field-list", self.number, "--owner", self.owner, "--format", "json"])
        field = next(f for f in fields["fields"] if f["name"] == STATUS_FIELD)
        options = {o["name"]: o["id"] for o in field["options"]}
        return project["id"], field["id"], options

    def set_status(self, item_id: str, status: str, ids: tuple[str, str, dict[str, str]]) -> None:
        """Write one Status value to a board item."""
        project_id, field_id, options = ids
        if status not in options:
            raise SystemExit(f'project field "{STATUS_FIELD}" has no option "{status}"')
        self._project(
            [
                "project", "item-edit", "--id", item_id, "--project-id", project_id,
                "--field-id", field_id, "--single-select-option-id", options[status],
            ],
        )

    def open_pr_refs(self, exclude: int) -> set[int]:
        """Return issues named by open pull requests into dev, except pull request ``exclude``."""
        prs = self._json(
            ["pr", "list", "--repo", self.repo, "--state", "open", "--base", "dev", "--limit", str(OPEN_PR_LIMIT), "--json", "number,body"],
            self.repo_env,
        )
        if len(prs) >= OPEN_PR_LIMIT:
            raise SystemExit(f"::error::{OPEN_PR_LIMIT} or more open PRs into dev (pr list limit reached); raise OPEN_PR_LIMIT")
        named: set[int] = set()
        for pr in prs:
            if pr["number"] != exclude:
                named.update(referenced_issues(pr.get("body")))
        return named

    def pull_request(self, number: int) -> dict[str, Any] | None:
        """Return one pull request (body, refs, state, mergedAt, lastEditedAt), None if it does not exist."""
        owner, name = self.repo.split("/", 1)
        try:
            data = self._json(
                ["api", "graphql", "-f", f"query={PR_QUERY}", "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={number}"],
                self.repo_env,
            )
        except subprocess.CalledProcessError as error:
            if "Could not resolve to a PullRequest" in (error.stderr or ""):
                return None
            raise
        return data["data"]["repository"]["pullRequest"]

    def issue_open(self, issue: int) -> bool:
        """Return whether one issue is open, asked for that issue alone.

        A release asks once per candidate, so a rate limit answer is retried after a wait.
        Only this read is retried: a repeated close could post its comment twice.
        """
        args = ["issue", "view", str(issue), "--repo", self.repo, "--json", "state"]
        for delay in RATE_LIMIT_DELAYS:
            try:
                return self._json(args, self.repo_env)["state"] == "OPEN"
            except subprocess.CalledProcessError as error:
                if "rate limit" not in (error.stderr or "").casefold():
                    raise
                self.sleep(delay)
        return self._json(args, self.repo_env)["state"] == "OPEN"

    def close_issue(self, issue: int, comment: str) -> None:
        """Close an issue as completed with a comment."""
        self.run(
            ["gh", "issue", "close", str(issue), "--repo", self.repo, "--reason", "completed", "--comment", comment],
            self.repo_env,
        )


def apply_rows(board: Board, rows: list[Row], items: dict[int, dict[str, Any]], comment: str) -> None:
    """Write the planned rows. Closes come before the status write, so a rerun still closes."""
    ids = board.status_ids() if any(row.new for row in rows) else None
    for row in rows:
        if row.close:
            board.close_issue(row.issue, comment)
        if row.new and ids is not None:
            board.set_status(items[row.issue]["id"], row.new, ids)


def print_table(rows: list[Row], unreadable: int, warnings: list[str] | None = None) -> list[str]:
    """Return the markdown table of rows plus notes about unreadable board items and warnings."""
    lines = ["| Issue | Status | New status | Close | Reason |", "|---|---|---|---|---|"]
    for row in rows:
        lines.append(f"| #{row.issue} | {row.old or '-'} | {row.new or 'unchanged'} | {'yes' if row.close else '-'} | {row.reason} |")
    if unreadable:
        lines.append("")
        lines.append(f"{unreadable} board item(s) without readable content were skipped (token cannot read their issue).")
    for warning in warnings or []:
        print(f"::warning::{warning}")
        lines.append("")
        lines.append(f"Warning: {warning}")
    return lines


def board_warnings(items: dict[int, dict[str, Any]], repo: str) -> list[str]:
    """Return a warning when the board holds no readable issue of this repository."""
    return [] if items else [f"no board items of {repo} found (check the project and GITHUB_REPOSITORY)"]


def report(lines: list[str], dry_run: bool) -> None:
    """Print the lines and append them to the job summary when GitHub provides one."""
    title = "Dry run: nothing was changed." if dry_run else "Project status updated."
    text = "\n".join([title, "", *lines]) + "\n"
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text)


def run_subprocess(argv: list[str], env: Mapping[str, str]) -> str:
    """Run a command and return stdout. ``env`` is merged over the current environment.

    On failure the command's stderr is printed (argv never holds a token) and the error re-raised.
    """
    try:
        return subprocess.run(argv, check=True, capture_output=True, text=True, env={**os.environ, **env}).stdout
    except subprocess.CalledProcessError as error:
        print(f"{argv[0]} {argv[1] if len(argv) > 1 else ''} failed ({error.returncode}): {(error.stderr or '').strip()}", file=sys.stderr)
        raise


def run_event(board: Board, event_path: str, dry_run: bool) -> int:
    """Handle one pull request event. Returns the exit code."""
    with open(event_path, encoding="utf-8") as handle:
        event = json.load(handle)
    p = event["pull_request"]
    pr = {
        "number": p["number"],
        "body": p.get("body") or "",
        "base": p["base"]["ref"],
        "state": p["state"],
        "merged": bool(p.get("merged")),
    }
    if pr["base"] != "dev" or not referenced_issues(pr["body"]):
        print(f"PR #{pr['number']}: no referenced issues into dev, nothing to do.")
        return 0
    if not board.project_env["GH_TOKEN"]:
        raise SystemExit("::error::PROJECT_TOKEN is not available to this run")
    items, unreadable = board.items()
    other = board.open_pr_refs(pr["number"]) if pr["state"] == "closed" and not pr["merged"] else set()
    rows = event_rows(event["action"], pr, items, other)
    if not dry_run:
        apply_rows(board, rows, items, "")
    report(print_table(rows, unreadable, board_warnings(items, board.repo)), dry_run)
    return 0


def release_tag(run: Runner, head_sha: str | None, tag: str | None) -> str | None:
    """Return the release tag to process: the lowest ``v*`` tag containing ``head_sha``, else the newest tag.

    ``versionsort.suffix=-`` sorts ``v1.1.0-rc.1`` before ``v1.1.0``.
    """
    if tag:
        return tag
    if head_sha:
        out = run(["git", "-c", "versionsort.suffix=-", "tag", "--contains", head_sha, "--list", "v*", "--sort=v:refname"], {}).split()
        return out[0] if out else None
    out = run(["git", "describe", "--tags", "--match", "v*", "--abbrev=0", "HEAD"], {}).strip()
    return out or None


def commit_of_tag(run: Runner, tag: str) -> str:
    """Return the commit of a tag; ``refs/tags/`` keeps a branch of the same name out."""
    return run(["git", "rev-list", "-n1", f"refs/tags/{tag}"], {}).strip()


def require_on_main(run: Runner, tag: str, sha: str) -> None:
    """Stop the run when the tagged commit is not part of main."""
    try:
        run(["git", "merge-base", "--is-ancestor", sha, MAIN_REF], {})
    except subprocess.CalledProcessError as error:
        if error.returncode != 1:
            raise
        raise SystemExit(f"::error::tag {tag} is not on main ({MAIN_REF})") from error


def previous_tag_sha(run: Runner, tag_sha: str) -> str | None:
    """Return the commit of the newest ``v*`` tag before ``tag_sha``, None for the first release."""
    try:
        prev_tag = run(["git", "describe", "--tags", "--match", "v*", "--abbrev=0", f"{tag_sha}^"], {}).strip()
    except subprocess.CalledProcessError:
        return None
    return commit_of_tag(run, prev_tag) or None


def release_pr_numbers(run: Runner, prev_sha: str | None, tag_sha: str) -> tuple[list[int], list[int]]:
    """Return (release PRs, dev PRs), each ascending, of a release range from GitHub merge commits only.

    Release PRs are the first-parent merges on main in ``prev_sha..tag_sha``; for each
    of them, the dev PRs are the first-parent merges of its second parent that main did
    not have yet. Commits on feature branches are never read, so their subjects cannot
    name a pull request.
    """
    range_spec = f"{prev_sha}..{tag_sha}" if prev_sha else tag_sha
    release: list[int] = []
    dev: list[int] = []
    for line in run(["git", "log", "--first-parent", "--merges", "--format=%P%x09%s", range_spec], {}).splitlines():
        parents, _, subject = line.partition("\t")
        number = pr_numbers([subject])
        if not number or len(parents.split()) < 2:
            continue
        release.extend(n for n in number if n not in release)
        first, second = parents.split()[:2]
        subjects = run(["git", "log", "--first-parent", "--merges", "--format=%s", f"{first}..{second}"], {}).splitlines()
        dev.extend(n for n in pr_numbers(subjects) if n not in dev)
    return sorted(release), sorted(dev)


def run_release(board: Board, run: Runner, head_sha: str | None, tag: str | None, dry_run: bool) -> int:
    """Handle one release. Returns the exit code."""
    resolved = release_tag(run, head_sha, tag)
    if resolved is None:
        report([f"No v* tag contains {head_sha}: the release is not published yet, nothing to do."], dry_run)
        return 0
    tag_sha = commit_of_tag(run, resolved)
    require_on_main(run, resolved, tag_sha)
    prev_sha = previous_tag_sha(run, tag_sha)
    notes = [] if prev_sha else [f"{resolved} has no previous v* tag: the range is the full history up to it."]
    release_numbers, dev_numbers = release_pr_numbers(run, prev_sha, tag_sha)
    warnings: list[str] = []
    if not release_numbers:
        warnings.append(
            f"no release pull request merge commit in the range of {resolved} (squash or rebase merge?): "
            "set the status of its issues by hand"
        )
    fetched: dict[int, dict[str, Any]] = {}
    for number in [*release_numbers, *dev_numbers]:
        pr = board.pull_request(number)
        if pr is None:
            warnings.append(f"PR #{number} not found, its issues are skipped")
        else:
            fetched[number] = pr
    candidates, keep, candidate_warnings = release_candidates(
        [fetched[n] for n in dev_numbers if n in fetched], [fetched[n] for n in release_numbers if n in fetched]
    )
    warnings += candidate_warnings
    items, unreadable = board.items()
    warnings += board_warnings(items, board.repo)
    # Merged work that never reached On dev (a failed or skipped pr-status run) is not closed here.
    for issue in candidates:
        status = items.get(issue, {}).get("status")
        if issue not in keep and status in (TODO, IN_PROGRESS):
            warnings.append(f"#{issue} is still {status} although a merged PR of this release names it: check it by hand")
    open_issues = {i for i in candidates if i not in keep and items.get(i, {}).get("status") == ON_DEV and board.issue_open(i)}
    rows = release_rows(candidates, keep, items, open_issues, f"{resolved[1:]} (main {tag_sha[:8]})")
    version = resolved.removeprefix("v")
    if not dry_run:
        apply_rows(board, [r for r in rows if r.new], items, f"Released in {version} (main {tag_sha[:8]}).")
    summary = f"Release {resolved}: release PR(s) {release_numbers}, {len(dev_numbers)} PR(s) into dev, {len(candidates)} referenced issue(s)."
    report([*notes, summary, "", *print_table(rows, unreadable, warnings)], dry_run)
    return 0


def main(argv: list[str], run: Runner = run_subprocess, env: Mapping[str, str] | None = None) -> int:
    """CLI entry point; see the module docstring."""
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(prog="project_status.py")
    sub = parser.add_subparsers(dest="mode", required=True)
    ev = sub.add_parser("event")
    ev.add_argument("event_path")
    ev.add_argument("--dry-run", action="store_true")
    rel = sub.add_parser("release")
    rel.add_argument("--head-sha")
    rel.add_argument("--tag", type=version_tag)
    rel.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    owner, number = board_target(env)
    repo = env.get("GITHUB_REPOSITORY", "")
    board = Board(run, repo, env.get("PROJECT_TOKEN", ""), env.get("GITHUB_TOKEN", ""), owner=owner, number=number)
    if args.mode == "event":
        return run_event(board, args.event_path, args.dry_run)
    if not board.project_env["GH_TOKEN"]:
        print("::error::PROJECT_TOKEN is not available to this run", file=sys.stderr)
        return 1
    return run_release(board, run, args.head_sha, args.tag, args.dry_run)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
