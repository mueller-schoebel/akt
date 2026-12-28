"""Mirror .agents/skills (source) into .claude/skills as real files (#58).

Claude Code reads .claude/skills. Git symlinks there turn into one-line text files on native
Windows with core.symlinks=false, and the skills silently disappear, so they are copies.

Usage (stdlib only, also on Windows):
    python3 scripts/sync_skills.py           update the copies
    python3 scripts/sync_skills.py --check   exit 1 if they differ (CI)
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

# Skills that exist only in .claude/skills.
CLAUDE_ONLY = frozenset({"compliance-review", "review-failure-analysis"})


def _files(directory: Path) -> dict[str, bytes]:
    """Return the content of every file below ``directory`` by relative path."""
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def _skills(root: Path) -> tuple[Path, Path, set[str]]:
    """Return the source directory, the copy directory and the source skill names."""
    source = root / ".agents" / "skills"
    return source, root / ".claude" / "skills", {p.name for p in source.iterdir() if p.is_dir()}


def problems(root: Path) -> list[str]:
    """Return every difference between the source skills and their copies."""
    source, copy, names = _skills(root)
    found: list[str] = []
    for name in sorted(names):
        target = copy / name
        if not target.exists() and not target.is_symlink():
            found.append(f"{name} is missing in .claude/skills")
        elif target.is_symlink() or not target.is_dir():
            found.append(f"{name} is not a real directory in .claude/skills")
        else:
            want, have = _files(source / name), _files(target)
            found += [f"{name}/{f} is missing in .claude/skills" for f in sorted(want.keys() - have.keys())]
            found += [f"{name}/{f} has no source in .agents/skills" for f in sorted(have.keys() - want.keys())]
            found += [f"{name}/{f} differs" for f in sorted(want.keys() & have.keys()) if want[f] != have[f]]
    for extra in sorted({p.name for p in copy.iterdir()} - names - CLAUDE_ONLY):
        found.append(f"{extra} has no source in .agents/skills (move it there, or delete it if it was removed)")
    return found


def sync(root: Path) -> None:
    """Rewrite the copy of every source skill. Directories without a source are left alone."""
    source, copy, names = _skills(root)
    copy.mkdir(parents=True, exist_ok=True)
    for name in sorted(names):
        target = copy / name
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        shutil.copytree(source / name, target, ignore=shutil.ignore_patterns("__pycache__"))


def main(argv: list[str], root: Path = Path(__file__).resolve().parents[1]) -> int:
    """Run the sync or the check and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only report differences")
    if not parser.parse_args(argv).check:
        sync(root)
    found = problems(root)
    for problem in found:
        print(problem, file=sys.stderr)
    if found:
        print("Edit skills in .agents/skills, then run: python3 scripts/sync_skills.py", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
