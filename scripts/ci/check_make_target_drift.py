"""AT-315 guard: workflows, hooks and docs only use make targets that exist.

Stdlib only. Parses every Makefile (root + ``App/Backend``), then fails when

* a ``make`` call in ``.github/workflows/*.yml`` ``run:`` steps, ``.husky/*``,
  a Makefile recipe, or a ``make ...`` code span in the docs names a target
  that does not exist (``make -C dir`` / ``cd dir && make`` / the step's
  ``working-directory`` pick the Makefile; unknown dirs fall back to "any
  Makefile"),
* a Makefile's ``help`` output and its targets disagree (a target is missing
  from ``help``, or ``help`` lists a target that does not exist) - the
  equivalent of the ``##`` description rule, since this repo documents targets
  in ``help``, and the Makefile header ``#   make x`` usage list names ghosts,
* a target is not declared ``.PHONY`` (unless it is a pattern/file rule), or
* a workflow calls a lint/test tool directly (``ruff``, ``mypy``, ...) that
  ``make`` already wraps, unless ``(workflow, tool)`` is in ``DIRECT_ALLOWLIST``.

Allowlist changes are gate-file changes: every entry needs a reason.

Usage: ``python3 scripts/ci/check_make_target_drift.py [repo_root]``
"""

from __future__ import annotations

import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

# Tools wrapped by `make lint` / `make test`; calling them directly bypasses
# the shared local==CI command. (workflow file, tool) -> reason.
DIRECT_TOOLS = {"ruff", "mypy", "bandit", "pydocstyle", "pyright", "pytest", "flake8", "eslint", "tsc"}
DIRECT_ALLOWLIST: dict[tuple[str, str], str] = {
    ("tests.yml", "pytest"): "CI needs xdist (-n auto), coverage/junit flags that `make test` does not expose",
    ("migration-checks.yml", "pytest"): "unit-tests the repo-root check scripts, outside App/Backend; no make target covers them",
    ("tests.yml", "bandit"): "CI emits the JSON report uploaded as an artifact (AT-250); `make lint-bandit` is text-only",
}

# Targets without a `help` line on purpose. target -> reason.
HELP_EXEMPT: dict[tuple[str, str], str] = {}  # (Makefile, target) -> reason

TARGET_RE = re.compile(r"^([^\s#:=$\t][^#:=$]*?)\s*:(?![=:])")
HELP_LINE_RE = re.compile(r"""^\s*@?echo\s+["']\s{2}([A-Za-z0-9_.-]+)\s+-\s""")
USAGE_RE = re.compile(r"^#\s+make\s+([A-Za-z0-9_.-]+)\s+-\s")
MAKE_RE = re.compile(r"(?:^|[\s;&|(`'\"])(?:make|\$\(MAKE\)|\$\{MAKE\})\s+(?P<args>[^;&|`)'\"\n]*)")
CD_RE = re.compile(r"(?:^|[;&|\s])cd\s+(?P<dir>[^\s;&|]+)")
TOOL_RE = re.compile(r"(?:^|[;&|(]\s*|(?<=\bpython -m )|(?<=\bpython3 -m ))(?!python)(?:\$\(\s*)?(?P<tool>[a-z][\w.-]*)(?=\s|$)")
DOC_SPAN_RE = re.compile(r"`(make\s[^`]*)`")
DOC_CODE_RE = re.compile(r"^\s*(?:\$\s+)?(make\s.*)$")


class Makefile:
    """Targets, patterns, phony set and help entries of one Makefile."""

    def __init__(self, text: str, resolve_include=None) -> None:
        self.targets: dict[str, int] = {}
        self.patterns: list[str] = []
        self.phony: set[str] = set()
        self.help: dict[str, int] = {}
        self.usage: dict[str, int] = {}
        self._parse(text, resolve_include)

    def _parse(self, text: str, resolve_include) -> None:
        in_help = False
        for number, line in enumerate(text.splitlines(), start=1):
            usage = USAGE_RE.match(line)
            if usage:
                self.usage[usage.group(1)] = number
            if line.startswith("include ") or line.startswith("-include "):
                included = resolve_include(line.split(None, 1)[1].strip()) if resolve_include else None
                if included is not None:
                    self._parse(included, resolve_include)
                continue
            if line.startswith("\t"):
                help_line = HELP_LINE_RE.match(line)
                if in_help and help_line:
                    self.help[help_line.group(1)] = number
                continue
            match = TARGET_RE.match(line)
            in_help = False
            if not match:
                continue
            names = match.group(1).split()
            if names[0] == ".PHONY":
                self.phony.update(re.split(r"\s+", line.split(":", 1)[1].strip()))
                continue
            for name in names:
                if name.startswith("."):
                    continue
                if "%" in name or "*" in name:
                    self.patterns.append(name)
                else:
                    self.targets.setdefault(name, number)
            in_help = names == ["help"]

    def has(self, target: str) -> bool:
        """True when ``target`` is an explicit target or matches a pattern rule."""
        return target in self.targets or any(fnmatchcase(target, p.replace("%", "*")) for p in self.patterns)


def parse_make_args(args: str) -> tuple[str | None, list[str]]:
    """Return (``-C`` dir, targets) of one ``make`` argument string."""
    tokens = args.split()
    directory: str | None = None
    targets: list[str] = []
    skip = False
    for index, token in enumerate(tokens):
        if skip:
            skip = False
        elif token in ("-C", "--directory") and index + 1 < len(tokens):
            directory, skip = tokens[index + 1], True
        elif token.startswith("--directory="):
            directory = token.split("=", 1)[1]
        elif token in ("-f", "--file", "-j", "-I", "-o", "-W") and index + 1 < len(tokens):
            skip = True
        elif token.startswith("-") or "=" in token or token.startswith("$"):
            continue  # flags, VAR=value, $(VAR) - dynamic, never guessed
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", token):
            targets.append(token)
        else:
            break  # prose / unparsable remainder
    return directory, targets


def _join(base: str, rel: str) -> str:
    return str(PurePosixPath(base) / rel) if not rel.startswith("/") else rel


def _norm(path: str) -> str:
    parts: list[str] = []
    for part in PurePosixPath(path).parts:
        if part == "..":
            if parts:
                parts.pop()
        elif part != ".":
            parts.append(part)
    return "/".join(parts) or "."


def check_calls(origin: str, lines: list[tuple[int, str, str]], makefiles: dict[str, Makefile]) -> list[str]:
    """Check ``make`` calls. ``lines`` = (line number, text, working dir)."""
    problems = []
    for number, text, workdir in lines:
        cwd = workdir
        for segment in re.split(r"&&|;|\|\|", text):
            cd = CD_RE.search(segment)
            if cd and "$" not in cd.group("dir"):
                cwd = _norm(_join(cwd, cd.group("dir")))
            for call in MAKE_RE.finditer(segment):
                directory, targets = parse_make_args(call.group("args"))
                if directory and "$" not in directory:
                    target_dir = _norm(directory if cwd == "?" else _join(cwd, directory))
                else:
                    target_dir = cwd
                scope = makefiles.get(target_dir)
                for target in targets:
                    if scope is not None and scope.has(target):
                        continue
                    if scope is None and any(m.has(target) for m in makefiles.values()):
                        continue
                    where = f"in {target_dir}/Makefile" if scope is not None else "in any Makefile"
                    problems.append(f"{origin}:{number}: 'make {target}' - no such target {where}")
    return problems


def run_lines(text: str) -> list[tuple[int, str, str]]:
    """Extract (line, command, working-directory) from a workflow's ``run:`` steps."""
    lines = text.splitlines()
    out: list[tuple[int, str, str]] = []
    default_dir = "."
    index = 0
    while index < len(lines):
        match = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        workdir = _step_workdir(lines, index, indent, default_dir)
        body = match.group(2).split(" #")[0].strip()
        if body and body[0] not in "|>":
            out.append((index + 1, body.strip("'\""), workdir))
            index += 1
            continue
        index += 1
        while index < len(lines) and (not lines[index].strip() or len(lines[index]) - len(lines[index].lstrip()) > indent):
            stripped = lines[index].strip()
            if stripped and not stripped.startswith("#"):
                out.append((index + 1, stripped, workdir))
            index += 1
    return out


def _step_workdir(lines: list[str], run_index: int, run_indent: int, default: str) -> str:
    """Find ``working-directory:`` among the sibling keys of a ``run:`` key."""
    step_start = run_index
    while step_start > 0 and not re.match(r"^\s*-\s", lines[step_start]):
        step_start -= 1
        if lines[step_start].strip() and len(lines[step_start]) - len(lines[step_start].lstrip()) < run_indent - 2:
            break
    for probe in range(step_start, min(len(lines), run_index + 60)):
        if probe > run_index and re.match(r"^\s*-\s", lines[probe]):
            break
        found = re.match(r"^\s*(?:-\s+)?working-directory:\s*['\"]?([^\s'\"]+)", lines[probe])
        if found and "$" not in found.group(1):
            return _norm(found.group(1))
    return default


def check_help(origin: str, make: Makefile) -> list[str]:
    """Help output, usage header and .PHONY must agree with the targets."""
    problems = []
    for target, number in make.targets.items():
        if target != "help" and target not in make.help and (origin, target) not in HELP_EXEMPT:
            problems.append(f"{origin}:{number}: target '{target}' is not listed in the `help` output")
        if target not in make.phony:
            problems.append(f"{origin}:{number}: target '{target}' is not declared in .PHONY")
    for kind, entries in (("help output", make.help), ("usage header", make.usage)):
        for target, number in entries.items():
            if not make.has(target):
                problems.append(f"{origin}:{number}: {kind} lists '{target}' but the Makefile has no such target")
    for target in sorted(make.phony - set(make.targets)):
        problems.append(f"{origin}: .PHONY names '{target}' but no such target exists")
    return problems


def check_direct_tools(name: str, text: str) -> list[str]:
    """Flag direct lint/test tool calls in a workflow that `make` already wraps."""
    problems = []
    for number, command, _ in run_lines(text):
        if command.startswith(("echo", "printf")):
            continue
        for match in TOOL_RE.finditer(command):
            tool = match.group("tool")
            if tool in DIRECT_TOOLS and (name, tool) not in DIRECT_ALLOWLIST:
                problems.append(f"{name}:{number}: direct '{tool}' call - use a make target or allowlist ({name!r}, {tool!r}) with a reason")
    return problems


def doc_lines(text: str) -> list[tuple[int, str, str]]:
    """``make ...`` inline code spans and fenced-code lines of a Markdown file."""
    out, fenced = [], False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            code = DOC_CODE_RE.match(line)
            if code:
                out.append((number, code.group(1), "?"))
        else:
            out.extend((number, span.group(1), "?") for span in DOC_SPAN_RE.finditer(line))
    return out


def load_makefiles(root: Path) -> dict[str, Makefile]:
    """All Makefiles keyed by their directory relative to ``root``."""
    result = {}
    for path in sorted(root.rglob("Makefile")):
        rel = path.relative_to(root)
        # Local agent/worktree checkouts carry their own (possibly older) Makefiles;
        # they are not part of this tree and must not fail its drift check.
        if any(part in {"node_modules", "venv", ".git", ".claude", ".worktrees"} for part in rel.parts):
            continue
        directory = _norm(str(rel.parent.as_posix()))
        result[directory] = Makefile(
            path.read_text(encoding="utf-8"),
            lambda inc, base=path.parent: (base / inc).read_text(encoding="utf-8") if (base / inc).is_file() else None,
        )
    return result


def check_repo(root: Path) -> list[str]:
    """Run every check against the repository at ``root``."""
    makefiles = load_makefiles(root)
    if not makefiles:
        return [f"{root}: no Makefile found"]
    problems: list[str] = []
    for directory, make in makefiles.items():
        origin = "Makefile" if directory == "." else f"{directory}/Makefile"
        problems += check_help(origin, make)
        recipes = [(n, l.strip(), directory) for n, l in enumerate((root / origin).read_text().splitlines(), 1) if l.startswith("\t")]
        problems += check_calls(origin, recipes, makefiles)
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        problems += check_calls(f".github/workflows/{path.name}", run_lines(text), makefiles)
        problems += check_direct_tools(path.name, text)
    for path in sorted((root / ".husky").glob("*")):
        if path.is_file():
            hook = [(n, l.strip(), ".") for n, l in enumerate(path.read_text().splitlines(), 1)]
            problems += check_calls(f".husky/{path.name}", hook, makefiles)
    docs = [*(root / "Docs").rglob("*.md"), *root.glob("*.md"), *(root / ".agents").rglob("*.md")]
    for path in sorted(docs):
        problems += check_calls(str(path.relative_to(root)), doc_lines(path.read_text(encoding="utf-8")), makefiles)
    return problems


def main(argv: list[str]) -> int:
    """CLI entry point; exit code 1 when any problem is found."""
    problems = check_repo(Path(argv[1]) if len(argv) > 1 else Path("."))
    for problem in problems:
        print(f"::error::{problem}")
    if problems:
        return 1
    print("make targets used by workflows, hooks and docs exist and are documented.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
