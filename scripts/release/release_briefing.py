#!/usr/bin/env python3
"""Review briefing for a release (origin/dev -> origin/main) as Markdown (issue #879).

Lists the PRs merged into dev since main, groups them by risk and adds a checklist
row per PR. Stdlib only: ``git`` and ``gh`` run as subprocesses, the logic lives in
pure functions that ``release_briefing_test.py`` checks without network access.

Usage:
    python3 scripts/release/release_briefing.py                  # Markdown on stdout
    python3 scripts/release/release_briefing.py --output .local/release-briefing.md
    python3 scripts/release/release_briefing.py --no-fetch       # skip `git fetch origin main dev`

Files written inside the repository must go below ``.local/`` (git-ignored).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REPO = "MaxNize/AdventskalenderTombola"
DEFAULT_BASE = "origin/main"
DEFAULT_HEAD = "origin/dev"
REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_DIR = REPO_ROOT / ".local"

MERGE_SUBJECT_RE = re.compile(r"^Merge pull request #(\d+)\b")
REFERENCE_RE = re.compile(
    r"\b(closes|close|fixes|fix|resolves|resolve|refs|ref)\s+#(\d+)\b", re.IGNORECASE
)
CLOSING_KEYWORDS = frozenset({"closes", "close", "fixes", "fix", "resolves", "resolve"})

MIGRATION_MARKER = "migrations/versions"
AUTH_TERMS = (
    "auth",
    "security",
    "token",
    "jwt",
    "permission",
    "cookie",
    "privacy",
    "datenschutz",
)
CORE_AUTH_PATH = "core/auth"
CI_TERMS = (".github/workflows", "docker", "caddy", "deploy")
APP_PATH_PREFIXES = ("App/Frontend/src", "App/Backend/app")


@dataclass(frozen=True)
class Group:
    """One risk group of the briefing, in classification order."""

    key: str
    title: str
    check: str


GROUPS = (
    Group(
        "A",
        "Migrationen",
        "Migration lesen, Downgrade prüfen, Sperrzeit auf Test abschätzen.",
    ),
    Group(
        "B",
        "Security / Auth",
        "Im Browser testen: Login, Rechte, Sitzung (Proben: Playbook, Abschnitt f).",
    ),
    Group(
        "C",
        "CI / Deploy / Infrastruktur",
        "Workflow- und Compose-Diffs selbst ansehen (Rechte, Secrets, Ports).",
    ),
    Group(
        "D",
        "App-Funktionen",
        "Stichproben auf dem Test-Deploy; grüne Tests sind die Basis.",
    ),
    Group("E", "Doku / Tooling", "Überfliegen."),
)


@dataclass(frozen=True)
class PullRequest:
    """The fields of one merged PR that the briefing needs."""

    number: int
    title: str
    additions: int
    deletions: int
    changed_files: int
    body: str
    paths: tuple[str, ...]

    @property
    def lines(self) -> int:
        return self.additions + self.deletions


@dataclass(frozen=True)
class BriefingHead:
    """Header facts about the release range."""

    base: str
    head: str
    head_sha: str
    commit_count: int
    pr_count: int
    unlabeled_merge_count: int
    file_count: int
    new_migrations: tuple[str, ...]
    test_deployment: str


def parse_pr_numbers(subjects: Iterable[str]) -> list[int]:
    """Return the sorted, unique PR numbers from merge commit subjects."""
    numbers = {int(m.group(1)) for s in subjects if (m := MERGE_SUBJECT_RE.match(s))}
    return sorted(numbers)


def count_unlabeled_merges(subjects: Iterable[str]) -> int:
    """Count merge commits whose subject names no PR (e.g. sync merges of main into dev)."""
    return sum(1 for s in subjects if not MERGE_SUBJECT_RE.match(s))


def extract_references(body: str) -> list[str]:
    """Return ``Closes #n`` / ``Refs #n`` labels in order of appearance, without duplicates."""
    found: list[str] = []
    for keyword, number in REFERENCE_RE.findall(body or ""):
        label = "Closes" if keyword.lower() in CLOSING_KEYWORDS else "Refs"
        ref = f"{label} #{number}"
        if ref not in found:
            found.append(ref)
    return found


def new_migration_files(added_paths: Iterable[str]) -> tuple[str, ...]:
    """Filter the added files down to Alembic revision files."""
    return tuple(p for p in added_paths if MIGRATION_MARKER in p and p.endswith(".py"))


def classify(pr: PullRequest) -> str:
    """Return the group key of a PR; the first matching group wins (A, B, C, D, E)."""
    title = pr.title.lower()
    lowered_paths = [p.lower() for p in pr.paths]
    if any(MIGRATION_MARKER in p for p in pr.paths):
        return "A"
    if any(term in title for term in AUTH_TERMS) or any(
        CORE_AUTH_PATH in p for p in lowered_paths
    ):
        return "B"
    if any(term in text for term in CI_TERMS for text in (title, *lowered_paths)):
        return "C"
    if any(p.startswith(APP_PATH_PREFIXES) for p in pr.paths):
        return "D"
    return "E"


def group_prs(prs: Iterable[PullRequest]) -> dict[str, list[PullRequest]]:
    """Sort PRs into the risk groups, keeping their input order inside each group."""
    grouped: dict[str, list[PullRequest]] = {group.key: [] for group in GROUPS}
    for pr in prs:
        grouped[classify(pr)].append(pr)
    return grouped


def deployment_verdict(deployments: Sequence[tuple[int, str]]) -> str:
    """Summarise the test deployments of one SHA the way the Dev Deploy Gate decides.

    Each entry is ``(deployment_id, latest_state)``; one ``success`` is enough.
    """
    if not deployments:
        return "nein (kein Deployment auf test für diesen SHA)"
    for dep_id, state in deployments:
        if state == "success":
            return f"ja (Deployment {dep_id})"
    states = ", ".join(f"{dep_id}: {state}" for dep_id, state in deployments)
    return f"nein (Deployments ohne Erfolg: {states})"


def closing_issues(prs: Iterable[PullRequest]) -> list[int]:
    """Issue numbers that the PRs declare as closed (they close only on the release into main)."""
    numbers = {
        int(ref.rsplit("#", 1)[1])
        for pr in prs
        for ref in extract_references(pr.body)
        if ref.startswith("Closes")
    }
    return sorted(numbers)


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_briefing(head: BriefingHead, prs: Sequence[PullRequest], repo: str) -> str:
    """Build the Markdown review document from already-collected data (no I/O)."""
    closing = ", ".join(f"#{n}" for n in closing_issues(prs)) or "keine"
    migrations = ", ".join(f"`{m}`" for m in head.new_migrations) or "keine"
    lines = [
        f"# Release-Briefing {head.head} gegen {head.base}",
        "",
        f"- Commits: {head.commit_count} · PRs: {head.pr_count} · geänderte Dateien: {head.file_count}",
        f"- Merges ohne PR-Nummer (z. B. Sync-Merges): {head.unlabeled_merge_count}",
        f"- Head-SHA `{head.head}`: `{head.head_sha}`",
        f"- Erfolgreiches Test-Deployment für diesen SHA: {head.test_deployment}",
        f"- Neue Migrationen: {migrations}",
        f"- Issues, die mit dem Release schließen (Closes): {closing}",
        "",
    ]
    grouped = group_prs(prs)
    for group in GROUPS:
        items = grouped[group.key]
        added = sum(pr.additions for pr in items)
        deleted = sum(pr.deletions for pr in items)
        lines += [
            f"## {group.key} · {group.title} ({len(items)} PRs, {added + deleted} Zeilen: +{added} / -{deleted})",
            "",
            f"**Was prüfen:** {group.check}",
            "",
        ]
        if not items:
            lines += ["_Keine PRs in dieser Gruppe._", ""]
            continue
        lines += [
            "| Erledigt | PR | Titel | Zeilen | Issues |",
            "|---|---|---|---|---|",
        ]
        for pr in items:
            refs = ", ".join(extract_references(pr.body)) or "–"
            link = f"[#{pr.number}](https://github.com/{repo}/pull/{pr.number})"
            lines.append(
                f"| [ ] | {link} | {_escape_cell(pr.title)} | "
                f"+{pr.additions} / -{pr.deletions} ({pr.changed_files} Dateien) | {refs} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def deployment_status_from_api(
    repo: str, sha: str, api: Callable[[list[str]], str]
) -> str:
    """Ask the GitHub API for the test deployments of ``sha``.

    ``api`` runs ``gh api`` with the given arguments and returns its stdout. Any
    failure is reported as "unbekannt" instead of aborting the briefing.
    """
    try:
        ids = api(
            [
                f"repos/{repo}/deployments?environment=test&sha={sha}&per_page=100",
                "--paginate",
                "--jq",
                ".[].id",
            ]
        ).split()
        deployments = []
        for dep_id in ids:
            state = api(
                [
                    f"repos/{repo}/deployments/{dep_id}/statuses?per_page=1",
                    "--jq",
                    '.[0].state // "none"',
                ]
            ).strip()
            deployments.append((int(dep_id), state))
    except (subprocess.CalledProcessError, OSError, ValueError):
        return "unbekannt (gh-Abfrage fehlgeschlagen)"
    return deployment_verdict(deployments)


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def _gh(args: list[str]) -> str:
    return _run(["gh", "api", *args])


def _git_lines(*args: str) -> list[str]:
    return [line for line in _run(["git", *args]).splitlines() if line]


def fetch_pull_request(repo: str, number: int) -> PullRequest:
    """Load one PR via ``gh pr view`` (the fields the briefing uses)."""
    data = json.loads(
        _run(
            [
                "gh",
                "pr",
                "view",
                str(number),
                "--repo",
                repo,
                "--json",
                "number,title,additions,deletions,changedFiles,body,files",
            ]
        )
    )
    return PullRequest(
        number=data["number"],
        title=data["title"],
        additions=data["additions"],
        deletions=data["deletions"],
        changed_files=data["changedFiles"],
        body=data.get("body") or "",
        paths=tuple(f["path"] for f in data.get("files", [])),
    )


def _output_path(value: str) -> Path:
    path = Path(value).resolve()
    if path.is_relative_to(REPO_ROOT) and not path.is_relative_to(LOCAL_DIR):
        raise argparse.ArgumentTypeError(
            f"im Repo nur unter .local/ schreiben (got {value})"
        )
    return path


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Release-Review-Briefing (dev gegen main) als Markdown."
    )
    parser.add_argument(
        "--base", default=DEFAULT_BASE, help="Release-Ziel (default: origin/main)"
    )
    parser.add_argument(
        "--head", default=DEFAULT_HEAD, help="Release-Quelle (default: origin/dev)"
    )
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub-Repo owner/name")
    parser.add_argument(
        "--output",
        type=_output_path,
        help="Datei schreiben (im Repo nur unter .local/)",
    )
    parser.add_argument(
        "--no-fetch", action="store_true", help="kein 'git fetch origin main dev' vorab"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        if not args.no_fetch:
            _run(["git", "fetch", "--quiet", "origin", "main", "dev"])
        subjects = _git_lines(
            "log",
            "--merges",
            "--first-parent",
            "--format=%s",
            f"{args.base}..{args.head}",
        )
        numbers = parse_pr_numbers(subjects)
        prs = [fetch_pull_request(args.repo, number) for number in numbers]
        head_sha = _run(["git", "rev-parse", args.head]).strip()
        added = _git_lines(
            "diff", "--name-only", "--diff-filter=A", args.base, args.head
        )
        changed = _git_lines("diff", "--name-only", args.base, args.head)
        head = BriefingHead(
            base=args.base,
            head=args.head,
            head_sha=head_sha,
            commit_count=int(
                _run(
                    ["git", "rev-list", "--count", f"{args.base}..{args.head}"]
                ).strip()
            ),
            pr_count=len(numbers),
            unlabeled_merge_count=count_unlabeled_merges(subjects),
            file_count=len(changed),
            new_migrations=new_migration_files(added),
            test_deployment=deployment_status_from_api(args.repo, head_sha, _gh),
        )
    except subprocess.CalledProcessError as err:
        print(
            f"release_briefing: Befehl fehlgeschlagen: {' '.join(err.cmd)}\n{err.stderr}",
            file=sys.stderr,
        )
        return 1
    text = render_briefing(head, prs, args.repo)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"Briefing geschrieben: {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
