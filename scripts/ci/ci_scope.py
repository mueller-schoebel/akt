"""CI scope decision for the ``gate`` job of tests.yml (issue #946).

Stdlib only. Decides whether a tests.yml run gets the full suite, nothing, or a scoped suite:

* ``push`` (to main)                           -> ``skip`` (the release PR already ran the full suite)
* pull request into ``dev`` not by Dependabot  -> ``skip`` (pr-dev-checks.yml covers it)
* pull request into ``dev`` by Dependabot      -> scoped by the changed files (below)
* anything else (PR into main, workflow_dispatch incl. nightly-full) -> ``full``

Scoped by changed files (``git diff --name-only --no-renames -z`` of the PR merge commit against
its base parent, read NUL-separated from stdin):

* only npm manifests / the root lockfile          -> ``npm``
* only ``App/Backend/requirements*.txt``          -> ``pip``
* only ``.github/workflows/*``                    -> ``github-actions``
* any other file, more than one ecosystem, or an empty diff -> ``full``

Prints ``run=``, ``scope=`` and ``scoped=`` lines for ``$GITHUB_OUTPUT`` on stdout. File names
only ever go to stderr, JSON-escaped behind a prefix, so a crafted name cannot inject a workflow
command. ``release_gate.py ci-status`` checks the result against ``SCOPED_JOBS``.

Usage: ``git diff ... -z | python3 scripts/ci/ci_scope.py --event E --base-ref B --author A``
"""

from __future__ import annotations

import argparse
import json
import re
import sys

DEPENDABOT = "dependabot[bot]"
FULL, SKIP = "full", "skip"
# Job ids of tests.yml per scoped suite. release_gate.py requires the gate's scoped-jobs output
# to match this list exactly for the reported scope.
SCOPED_JOBS: dict[str, tuple[str, ...]] = {
    "npm": ("quick-checks", "docs-validation", "frontend-shards", "frontend-tests", "customer-pwa-tests", "security-checks"),
    "pip": ("quick-checks", "docs-validation", "backend-tests", "security-checks", "migration-checks"),
    "github-actions": ("workflow-checks",),
}
SCOPES = frozenset({FULL, SKIP, *SCOPED_JOBS})

NPM_FILES = frozenset({"package.json", "package-lock.json", "App/Frontend/package.json", "App/CustomerPWA/package.json"})
PIP_RE = re.compile(r"App/Backend/requirements[A-Za-z0-9_.-]*\.txt")
ACTIONS_RE = re.compile(r"\.github/workflows/[^/]+\.ya?ml")


def ecosystem(path: str) -> str | None:
    """The dependency ecosystem a changed path belongs to, or None for any other file."""
    if path in NPM_FILES:
        return "npm"
    if PIP_RE.fullmatch(path):
        return "pip"
    if ACTIONS_RE.fullmatch(path):
        return "github-actions"
    return None


def scope_for_files(files: list[str]) -> str:
    """Scope of a Dependabot PR from its changed files (full when in doubt)."""
    if not files:
        return FULL
    found = {ecosystem(f) for f in files}
    if None in found or len(found) != 1:
        return FULL
    return found.pop()  # type: ignore[return-value]


def decide(event: str, base_ref: str, author: str, files: list[str] | None) -> str:
    """Scope of one tests.yml run."""
    if event == "push":
        return SKIP
    if event != "pull_request" or base_ref != "dev":
        return FULL
    if author != DEPENDABOT:
        return SKIP
    return scope_for_files(files or [])


def outputs(scope: str) -> dict[str, str]:
    """The gate outputs for a scope."""
    return {
        "run": "true" if scope == FULL else "false",
        "scope": scope,
        "scoped": json.dumps(list(SCOPED_JOBS.get(scope, ())), separators=(",", ":")),
    }


def parse_nul(data: bytes) -> list[str]:
    return [p for p in data.decode("utf-8", errors="replace").split("\0") if p]


def main(argv: list[str] | None = None, stdin: bytes | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--event", required=True)
    parser.add_argument("--base-ref", default="")
    parser.add_argument("--author", default="")
    parser.add_argument("--files-from-stdin", action="store_true", help="read the NUL-separated diff")
    args = parser.parse_args(argv)
    files = None
    if args.files_from_stdin:
        files = parse_nul(stdin if stdin is not None else sys.stdin.buffer.read())
        for f in files:
            print(f"changed file: {json.dumps(f)} -> {ecosystem(f) or 'other'}", file=sys.stderr)
    scope = decide(args.event, args.base_ref, args.author, files)
    out = outputs(scope)
    for key in ("run", "scope", "scoped"):
        print(f"{key}={out[key]}")
    print(f"CI scope: {scope} (run-full-suite={out['run']}, scoped-jobs={out['scoped']})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
