"""Suppression gate (#26): every lint/type suppression in the code is listed and counted.

Stdlib only. ``.ratchets/suppressions-baseline.json`` holds, per file, how often each
``<directive>:<rule>`` occurs (``*`` = no rule named, so everything is suppressed)::

    {"files": {"App/x.py": {"noqa:TRY003": 2}}}

The gate fails (exit 1) when a file has more of a key than the baseline (a new
suppression) and when it has fewer (lock it in, otherwise the free slot can be
refilled unseen). ``--update`` only ever lowers counts. A new suppression needs a
manual edit of the baseline with the reason in the PR, so it shows up in review.
A malformed baseline, an unreadable source or an empty scan exit with 2.

Python files are read with ``tokenize`` (comments only); TypeScript/JavaScript
files are searched for directives behind a comment opener.

Usage: ``python3 scripts/ci/check_suppressions.py [--update] [--root DIR] [--baseline F]``
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import tokenize
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE_NAME = ".ratchets/suppressions-baseline.json"
PY_SUFFIXES = (".py", ".pyi")
JS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")

_LIST = r"[\w-]+(?:\s*,\s*[\w-]+)*"
_CODES = r"[A-Z]+\d+(?:[\s,]+[A-Z]+\d+)*"
# (prefix, pattern); group 1, if present, holds the rules.
PY_DIRECTIVES = (
    ("file-noqa", re.compile(rf"#\s*(?i:ruff|flake8)\s*:\s*(?i:noqa)\b(?:\s*:\s*({_CODES}))?")),
    ("noqa", re.compile(rf"#\s*(?i:noqa)\b(?:\s*:\s*({_CODES}))?")),
    *(
        (f"ruff-{kind}", re.compile(rf"#\s*ruff\s*:\s*{kind}\s*\[([^\]]*)\]"))
        for kind in ("disable", "ignore", "file-ignore")
    ),
    ("type-ignore", re.compile(r"#\s*type\s*:\s*ignore\b(?:\s*\[([^\]]*)\])?")),
    ("pyright-ignore", re.compile(r"#\s*pyright\s*:\s*ignore\b(?:\s*\[([^\]]*)\])?")),
    ("pyright", re.compile(r"#\s*pyright\s*:(?!\s*ignore\b)\s*([^#]+)")),
    ("mypy", re.compile(r"#\s*mypy\s*:\s*([^#]+)")),
    ("pylint", re.compile(rf"#\s*pylint\s*:\s*disable(?:-next)?\s*=\s*({_LIST})")),
    ("nosec", re.compile(r"#\s*(?i:nosec)\b(?:[\s:]*(B\d+(?:[\s,]+B\d+)*))?")),
    ("nosemgrep", re.compile(r"#\s*nosem(?:grep)?\b(?:\s*:\s*([\w.-]+(?:\s*,\s*[\w.-]+)*))?")),
)

_OPEN = r"(?://|/\*+)\s*"
ESLINT_DISABLE = re.compile(
    r"(?:/\*\s*(eslint-disable(?:-next-line|-line)?)(?![\w-])(.*?)\*/"
    r"|//[ \t]*(eslint-disable(?:-next-line|-line)?)(?![\w-])([^\n]*))",
    re.DOTALL,
)
ESLINT_CONFIG = re.compile(r"/\*\s*eslint\s(.*?)\*/", re.DOTALL)
ESLINT_OFF = re.compile(r"""["']?([@\w/-]+)["']?\s*:\s*\[?\s*["']?(?:off|warn|0|1)\b""")
TS_DIRECTIVE = re.compile(rf"{_OPEN}@(ts-(?:ignore|expect-error|nocheck))\b")
JS_OTHER = (
    ("fallow-ignore-next-line", re.compile(rf"{_OPEN}fallow-ignore-next-line\b[ \t]*([\w-]+(?:[ \t]*,[ \t]*[\w-]+)*)?")),
    ("fallow-ignore-file", re.compile(rf"{_OPEN}fallow-ignore-file\b[ \t]*([\w-]+(?:[ \t]*,[ \t]*[\w-]+)*)?")),
    ("nosemgrep", re.compile(rf"{_OPEN}nosem(?:grep)?\b(?:[ \t]*:[ \t]*([\w.-]+(?:[ \t]*,[ \t]*[\w.-]+)*))?")),
)


class GateError(Exception):
    """Malformed baseline or unreadable input."""


def _keys(prefix: str, rules: str | None, separator: str = r"[\s,]+") -> list[str]:
    names = [n for n in re.split(separator, (rules or "").strip()) if n]
    return [f"{prefix}:{n}" for n in names or ["*"]]


def _find_python(text: str) -> Iterator[tuple[int, str]]:
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type != tokenize.COMMENT:
            continue
        for prefix, pattern in PY_DIRECTIVES:
            for match in pattern.finditer(token.string):
                rules = match.group(1)
                if prefix in ("pyright", "mypy"):
                    keys = [f"{prefix}:{''.join(rules.split())}"]
                else:
                    keys = _keys(prefix, rules)
                yield from ((token.start[0], key) for key in keys)


def _find_script(text: str) -> Iterator[tuple[int, str]]:
    def line(match: re.Match) -> int:
        return text.count("\n", 0, match.start()) + 1

    for match in ESLINT_DISABLE.finditer(text):
        name = match.group(1) or match.group(3)
        body = match.group(2) if match.group(1) else match.group(4)
        rules = re.split(r"\s--(?:\s|$)|\*/", body)[0]
        yield from ((line(match), key) for key in _keys(name, rules, r"\s*,\s*"))
    for match in ESLINT_CONFIG.finditer(text):
        for rule in ESLINT_OFF.findall(match.group(1).split(" -- ")[0]):
            yield line(match), f"eslint-config:{rule}"
    for match in TS_DIRECTIVE.finditer(text):
        yield line(match), f"{match.group(1)}:*"
    for prefix, pattern in JS_OTHER:
        for match in pattern.finditer(text):
            yield from ((line(match), key) for key in _keys(prefix, match.group(1)))


def find(name: str, text: str) -> list[tuple[int, str]]:
    """Return ``(line, key)`` for every suppression in one source file."""
    try:
        return list(_find_python(text) if name.endswith(PY_SUFFIXES) else _find_script(text))
    except (tokenize.TokenError, SyntaxError) as exc:
        raise GateError(f"{name}: cannot tokenize: {exc}") from exc


def source_files(root: Path) -> list[str]:
    """Tracked and new (not ignored) files of the repository."""
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return sorted(set(filter(None, out.split("\0"))))


def scan(root: Path, files: list[str]) -> dict[str, list[tuple[int, str]]]:
    found, scanned = {}, 0
    for name in files:
        path = root / name
        if not name.endswith(PY_SUFFIXES + JS_SUFFIXES) or not path.is_file():
            continue
        try:
            hits = find(name, path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError) as exc:
            raise GateError(f"{name}: cannot read: {exc}") from exc
        scanned += 1
        if hits:
            found[name] = hits
    if not scanned:
        raise GateError(f"{root}: no source files scanned")
    return found


def load_baseline(path: Path) -> dict[str, dict[str, int]]:
    try:
        files = json.loads(path.read_text(encoding="utf-8"))["files"]
        valid = all(type(n) is int and n > 0 for entry in files.values() for n in entry.values())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise GateError(f"cannot read baseline {path}: {exc!r}") from exc
    if not valid:
        raise GateError(f"{path}: every count must be a positive integer")
    return files


def write_baseline(path: Path, files: dict[str, dict[str, int]]) -> None:
    path.write_text(json.dumps({"files": files}, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run(root: Path, path: Path, files: list[str], update: bool) -> int:
    baseline = load_baseline(path)
    found = scan(root, files)
    counts = {name: Counter(key for _, key in hits) for name, hits in found.items()}
    added, removed = [], []
    for name in sorted({*baseline, *counts}):
        old, new = Counter(baseline.get(name, {})), counts.get(name, Counter())
        for key in sorted({*old, *new}):
            line = f"{name}: {key} (baseline {old[key]}, found {new[key]}"
            if new[key] > old[key]:
                lines = ", ".join(str(n) for n, k in found[name] if k == key)
                added.append(f"{line}, lines {lines})")
            elif new[key] < old[key]:
                removed.append(f"{line})")
    if added:
        print("FAIL: new suppressions. Fix the finding instead. If it really is needed, raise the count in")
        print(f"      {BASELINE_NAME} by hand and state the reason in the PR for the reviewer:")
        print("\n".join(f"  {entry}" for entry in added))
        return 1
    if removed and update:
        shrunk = {name: dict(Counter(entry) & counts.get(name, Counter())) for name, entry in baseline.items()}
        write_baseline(path, {name: entry for name, entry in shrunk.items() if entry})
        print(f"updated {path.name}: removed {len(removed)} stale entries")
        return 0
    if removed:
        print("FAIL: fewer suppressions than the baseline. Lock it in:")
        print("      python3 scripts/ci/check_suppressions.py --update")
        print("\n".join(f"  {entry}" for entry in removed))
        return 1
    print(f"ok     {sum(sum(c.values()) for c in counts.values())} suppressions, all in the baseline")
    return 0


def main(argv: list[str] | None = None, files: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="lower counts only")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--baseline")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if files is None:
            files = source_files(root)
        return run(root, Path(args.baseline or root / BASELINE_NAME), files, args.update)
    except (GateError, subprocess.CalledProcessError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
