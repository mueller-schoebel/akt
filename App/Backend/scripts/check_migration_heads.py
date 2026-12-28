#!/usr/bin/env python3
"""Fail if any Alembic branch has more than one head (AT-251).

The migrations directory holds two labelled branches (``default`` and
``org``, see ``migrations/env.py`` and ``multi-org-db-model.md``), so a
plain ``flask db heads`` legitimately lists two heads. What must never
happen is two heads *within* one branch: that makes ``flask db upgrade
default@head`` / ``org@head`` ambiguous and the deploy pipeline fails on
the first production upgrade. Needs no database; it only reads the revision
files.

Usage:
    python3 scripts/check_migration_heads.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.util import CommandError

BACKEND_DIR = Path(__file__).resolve().parent.parent
BRANCHES = ("default", "org")


def find_problems(
    migrations_dir: Path, branches: tuple[str, ...] = BRANCHES
) -> list[str]:
    """Return human-readable problems with the revision graph in ``migrations_dir``.

    Args:
        migrations_dir: Directory containing ``versions/`` (and ``env.py``).
        branches: Branch labels that must each have exactly one head.

    Returns:
        One message per problem; empty if the graph is healthy.
    """
    config = Config()
    config.set_main_option("script_location", str(migrations_dir))
    script = ScriptDirectory.from_config(config)

    problems: list[str] = []
    labelled: set[str] = set()
    for branch in branches:
        try:
            heads = sorted(
                rev.revision for rev in script.get_revisions(f"{branch}@heads")
            )
        except CommandError as exc:
            problems.append(f"branch '{branch}': cannot resolve heads ({exc})")
            continue
        labelled.update(heads)
        if len(heads) != 1:
            problems.append(
                f"branch '{branch}' has {len(heads)} heads (expected 1): {', '.join(heads) or '-'}"
                " - run `flask db merge` to join them"
            )

    unlabelled = sorted(set(script.get_heads()) - labelled)
    if unlabelled:
        problems.append(
            f"head(s) not on any of the branches {', '.join(branches)}: {', '.join(unlabelled)}"
        )
    return problems


def main() -> int:
    """Run the check against this repository's migrations; return the exit code."""
    problems = find_problems(BACKEND_DIR / "migrations")
    for problem in problems:
        print(f"ERROR: {problem}")
    if problems:
        return 1
    print("OK: exactly one Alembic head per branch (" + ", ".join(BRANCHES) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
