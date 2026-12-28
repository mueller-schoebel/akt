#!/usr/bin/env python3
"""PreToolUse guard: protects gate files and blocks dangerous commands.

A comfort guard against honest mistakes, not a security barrier. The real barrier is
branch protection (AT-241). It is distinct from AT-198 (CI/pre-push gates).
Docs: Docs/documentation/strategy/process/ai-optimization/claude-pretooluse-guard.md

The rules are pure functions returning a ``Decision`` (or ``None`` to allow):
    check_edit(path, is_applied, branch_of, log)   Edit / Write / MultiEdit
    check_bash(command, branch)    Bash

The hook never breaks a session: on any internal error it prints a message to stderr
and exits 0 (= allow).

Usage (as a Claude Code hook command):
    pretooluse_guard.py          # reads the hook JSON from stdin
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from typing import NamedTuple

PROTECTED_BRANCHES = ("dev", "main")
SAFE_RM_DIRS = ("node_modules", "dist", "coverage", ".cache")
MIGRATION_RE = re.compile(r"(^|/)App/Backend/migrations/versions/[^/]+\.py$")
RELEASE_TAG_RE = re.compile(r"^v?\d+(\.\d+)+")
PACKAGE_MANAGERS_ADD = {"npm": {"install", "i", "add"}, "yarn": {"add"}, "pnpm": {"add", "install", "i"}}

# Gate files: changing them changes what the CI / local gates enforce.
GATE_FILE_RES = tuple(
    re.compile(p)
    for p in (
        r"(^|/)\.github/workflows/",
        r"(^|/)Makefile$",
        r"(^|/)\.husky/",
        r"(^|/)\.claude/hooks/",
        r"(^|/)\.claude/settings[^/]*$",
        r"(^|/)eslint\.config\.[cm]?[jt]s$",
        r"(^|/)tsconfig[^/]*\.json$",
        r"(^|/)vitest\.config\.[cm]?[jt]s$",
        r"(^|/)\.fallowrc[^/]*$",
        r"(^|/)pyproject\.toml$",
        r"(^|/)pyrightconfig\.json$",
        r"(^|/)ruff\.toml$",
        r"(^|/)mypy\.ini$",
        r"(^|/)pytest\.ini$",
        r"(^|/)\.coveragerc$",
        r"(^|/)\.markdownlint[^/]*$",
        r"(^|/)\.prettier(rc|ignore)[^/]*$",
        r"(^|/)\.commitlintrc[^/]*$",
        r"(^|/)scripts/check_[^/]+\.py$",
    )
)

# The guard's own configuration: always ``ask``, even on a feature branch. If an agent could
# edit these silently it could remove every remaining deny rule. Case-insensitive so that
# case-insensitive file systems cannot be used to dodge the rule.
GUARD_CONFIG_RES = tuple(
    re.compile(p, re.IGNORECASE) for p in (r"(^|/)\.claude/hooks/", r"(^|/)\.claude/settings[^/]*$")
)
# Branches on which the orchestrator may approve gate-file edits (and only in a linked worktree).
ORCHESTRATOR_BRANCH_RE = re.compile(r"^(feat|fix|chore|docs|ci|refactor|test|perf|build)/.")
GATE_EDIT_LOG_NAME = "PO_GATE_EDIT_LOG.md"


class Decision(NamedTuple):
    action: str  # "deny" | "ask"
    reason: str


def _deny(reason: str) -> Decision:
    return Decision("deny", reason)


def _ask(reason: str) -> Decision:
    return Decision("ask", reason)


# --------------------------------------------------------------------------- Edit / Write


def gate_edit_log_path() -> str:
    """``~/PO_GATE_EDIT_LOG.md`` (resolved from ``HOME`` at call time)."""
    return os.path.join(os.path.expanduser("~"), GATE_EDIT_LOG_NAME)


def _log_str(value: str) -> str:
    """JSON-encode (escapes newlines/control chars) and escape backticks (Markdown)."""
    return json.dumps(value).replace("`", "\\u0060")


def log_gate_edit(path: str, branch: str, log_path: str | None = None) -> bool:
    """Append one line (ISO timestamp, path, branch) to the gate-edit log.

    Path and branch are written JSON-encoded (backticks escaped too), so control
    characters (newlines) cannot forge extra entries. Never raises; returns ``False`` if the line could not be written.
    """
    try:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        line = f"- {stamp} path={_log_str(path)} branch={_log_str(branch)}\n"
        with open(log_path or gate_edit_log_path(), "a", encoding="utf-8") as fh:
            fh.write(line)
        return True
    except Exception as exc:  # noqa: BLE001 - logging must never break the session
        try:
            print(f"pretooluse_guard: could not write gate-edit log: {exc!r}", file=sys.stderr)
        except Exception:  # noqa: BLE001, S110
            pass
        return False


def _norm(path: str) -> str:
    return os.path.normpath(path.replace("\\", "/")).replace("\\", "/")


def check_edit(
    path: str,
    is_applied: Callable[[str], bool] = lambda _p: False,
    branch_of: Callable[[str], str | None] = lambda _p: None,
    log: Callable[[str, str], bool] = log_gate_edit,
) -> Decision | None:
    """Rule for Edit/Write/MultiEdit on ``path``.

    Rules are matched against both the normalised path and its realpath (symlinks
    resolved); the stricter outcome wins.

    ``is_applied(path)`` tells whether an Alembic migration is already tracked in git.
    ``branch_of(realpath)`` returns the branch of the *linked worktree* containing the
    file (``None`` for the main checkout, other repos, detached HEAD or unknown).
    Ordinary gate files on an orchestrator branch (``ORCHESTRATOR_BRANCH_RE``) are
    approved by the orchestrator: allowed, and recorded via ``log(realpath, branch)``;
    if logging fails the rule asks (fail closed). The guard's own config
    (``.claude/hooks/``, ``.claude/settings*``) always asks.
    """
    norm = _norm(path)
    try:
        real = _norm(os.path.realpath(path))
    except (OSError, ValueError):
        real = norm
    candidates = (norm, real)
    if any(r.search(c) for c in candidates for r in GUARD_CONFIG_RES):
        return _ask(f"{path} is the guard's own configuration (hooks / settings). Please confirm this change.")
    for c in candidates:
        if MIGRATION_RE.search(c) and is_applied(c):
            return _deny(
                "Already-applied Alembic migration (tracked on origin/dev or HEAD) must not be changed. "
                "Create a new migration instead."
            )
    if not any("/node_modules/" not in c and any(r.search(c) for r in GATE_FILE_RES) for c in candidates):
        return None
    try:
        branch = branch_of(real)
    except Exception:  # noqa: BLE001 - unknown branch means ask
        branch = None
    if branch and branch not in PROTECTED_BRANCHES and ORCHESTRATOR_BRANCH_RE.match(branch):
        if log(real, branch):
            return None
        return _ask(f"{path} is a gate file and the gate-edit log could not be written. Please confirm this change.")
    return _ask(
        f"{path} is a gate file (CI / lint / git hooks) and is not in a linked worktree on a "
        f"feat/fix/chore/docs/ci/refactor/test/perf/build branch (branch: {branch or 'unknown'}). "
        "Please confirm this change."
    )


def _existing_dir(path: str) -> str:
    base = os.path.dirname(os.path.abspath(path))
    while base and not os.path.isdir(base):
        parent = os.path.dirname(base)
        if parent == base:
            break
        base = parent
    return base


def git_branch_of(path: str) -> str | None:
    """Branch of the linked worktree containing ``path``.

    ``None`` for the main checkout (``--git-dir`` equals ``--git-common-dir``), paths
    outside any repo, detached HEAD, or any git error.
    """
    cwd = _existing_dir(path) or None
    try:
        res = subprocess.run(
            ["git", "-C", cwd or ".", "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    dirs = res.stdout.split("\n")
    if res.returncode != 0 or len(dirs) < 2 or not dirs[0] or not dirs[1]:
        return None
    if os.path.realpath(dirs[0]) == os.path.realpath(dirs[1]):
        return None
    return current_branch(cwd)


def git_is_applied(path: str, cwd: str | None = None) -> bool:
    """True if ``path`` is tracked on origin/dev or HEAD of the repo containing it."""
    base = os.path.dirname(os.path.abspath(path))
    while base and not os.path.isdir(base):
        base = os.path.dirname(base)
    top = subprocess.run(
        ["git", "-C", base or cwd or ".", "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, timeout=10, check=False,
    ).stdout.strip()
    if not top:
        return False
    rel = os.path.relpath(os.path.abspath(path), os.path.realpath(top))
    for ref in ("origin/dev", "HEAD"):
        res = subprocess.run(
            ["git", "-C", top, "cat-file", "-e", f"{ref}:{rel}"],
            capture_output=True, timeout=10, check=False,
        )
        if res.returncode == 0:
            return True
    return False


# --------------------------------------------------------------------------- Bash

_HEREDOC_RE = re.compile(r"<<(?!<)(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")
_QUOTED_RE = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.DOTALL)
_SEPARATOR_RE = re.compile(r"&&|\|\||[;|&\n()`]")


def strip_heredocs(command: str) -> str:
    """Remove heredoc bodies (and their terminators); keep the command lines."""
    out: list[str] = []
    pending: list[tuple[str, bool]] = []
    for line in command.split("\n"):
        if pending:
            delim, dash = pending[0]
            if (line.strip("\t") if dash else line).rstrip() == delim:
                pending.pop(0)
            continue
        out.append(line)
        pending = [(m.group(3), m.group(1) == "-") for m in _HEREDOC_RE.finditer(line)]
    return "\n".join(out)


def strip_quoted(command: str) -> str:
    """Drop the contents of quoted strings that contain whitespace (messages, bodies).

    Single-word quoted values are kept (unquoted) so ``git push origin "dev"`` is still seen.
    """

    def repl(m: re.Match[str]) -> str:
        inner = m.group(0)[1:-1]
        return "QSTR" if re.search(r"\s", inner) or "$(" in inner or "`" in inner else inner

    return _QUOTED_RE.sub(repl, command)


def split_segments(command: str) -> list[list[str]]:
    """Token lists of every simple command, with heredocs and quoted text removed."""
    cleaned = strip_quoted(strip_heredocs(command))
    return [seg.split() for seg in _SEPARATOR_RE.split(cleaned) if seg.strip()]


_WRAPPERS = {"sudo", "env", "command", "time", "nohup", "exec", "builtin"}


def _command_tokens(tokens: list[str]) -> tuple[list[str], list[str]]:
    """Return (env assignments, command tokens) with wrappers removed."""
    env: list[str] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            env.append(t)
        elif t in _WRAPPERS or (t.startswith("-") and i > 0 and tokens[i - 1] in _WRAPPERS):
            pass
        else:
            break
        i += 1
    return env, tokens[i:]


_GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


def _git_parts(tokens: list[str]) -> tuple[str, list[str]]:
    """Return (subcommand, args after the subcommand) for tokens starting with ``git``."""
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):
        i += 2 if tokens[i] in _GIT_GLOBAL_WITH_VALUE else 1
    if i >= len(tokens):
        return "", []
    return tokens[i], tokens[i + 1:]


def _git_c_dir(tokens: list[str]) -> str | None:
    """Directory given with the global ``git -C <dir>`` option (last one wins), else ``None``."""
    found: str | None = None
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "-C" and i + 1 < len(tokens):
            found = tokens[i + 1]
        i += 2 if tokens[i] in _GIT_GLOBAL_WITH_VALUE else 1
    return found


def _short_flags(args: list[str], value_flags: str = "mFCcS") -> set[str]:
    """Letters of short-option clusters (``-am`` -> a, m). Stops a cluster at a value-taking flag."""
    letters: set[str] = set()
    for a in args:
        if re.fullmatch(r"-[A-Za-z]+", a):
            for ch in a[1:]:
                letters.add(ch)
                if ch in value_flags:
                    break
    return letters


def _push_positionals(args: list[str]) -> list[str]:
    out: list[str] = []
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in ("-o", "--push-option", "--repo", "--receive-pack", "--exec"):
            skip = True
        elif not a.startswith("-"):
            out.append(a)
    return out


def _refspec_dst(spec: str) -> str:
    dst = spec.lstrip("+").split(":")[-1]
    return dst.removeprefix("refs/heads/")


def _check_git(tokens: list[str], whole: str, branch: str | None) -> Decision | None:
    sub, args = _git_parts(tokens)
    flags = _short_flags(args)

    if "--no-verify" in tokens:
        return _deny("`--no-verify` skips the git hooks (lint/type/principle gates). Fix the failure instead.")
    if "core.hookspath" in whole.lower() and not (
        {"--get", "--get-all", "--list", "-l", "--show-origin"} & set(tokens)
    ):
        return _deny("Changing `core.hooksPath` would disable the repository's git hooks.")
    if sub == "commit" and "n" in flags:
        return _deny("`git commit -n` is `--no-verify`; it skips the git hooks. Fix the failure instead.")

    if sub == "push":
        has_lease = any(a.startswith("--force-with-lease") for a in args)
        positionals = _push_positionals(args)
        refspecs = positionals[1:]
        forced = "--force" in args or "f" in flags or any(p.startswith("+") for p in refspecs)
        if forced and not has_lease:
            return _deny("Force-push is only allowed as `--force-with-lease`.")
        dsts = [branch if _refspec_dst(p) == "HEAD" else _refspec_dst(p) for p in refspecs]
        if any(d in PROTECTED_BRANCHES for d in dsts):
            return _deny("Pushing to `dev`/`main` directly is not allowed. Push a feature branch and open a PR.")
        if not refspecs and branch in PROTECTED_BRANCHES:
            return _deny(f"Current branch is `{branch}`: pushing it directly is not allowed. Use a feature branch.")
        if "--tags" in args or any(RELEASE_TAG_RE.match(p.removeprefix("refs/tags/")) for p in refspecs):
            return _ask("Pushing release tags: please confirm.")
        return None

    if sub == "reset" and "--hard" in args:
        return _ask("`git reset --hard` discards uncommitted work. Please confirm.")
    if sub == "clean" and ("--force" in args or "f" in flags):
        return _ask("`git clean -f` deletes untracked files irreversibly. Please confirm.")
    if sub == "tag":
        names = [a for a in args if not a.startswith("-")]
        deleting_or_listing = bool({"-d", "--delete", "-l", "--list"} & set(args))
        if any(RELEASE_TAG_RE.match(n) for n in names) and not deleting_or_listing:
            return _ask("Creating a release tag: please confirm.")
    return None


def _check_rm(args: list[str]) -> Decision | None:
    flags = _short_flags(args)
    recursive = "r" in flags or "R" in flags or "--recursive" in args
    force = "f" in flags or "--force" in args
    if not (recursive and force):
        return None
    targets = [a for a in args if not a.startswith("-")]
    safe = bool(targets) and all(
        ".." not in t.split("/") and any(part in SAFE_RM_DIRS for part in t.split("/")) for t in targets
    )
    if safe:
        return None
    return _ask("`rm -rf` outside node_modules/dist/coverage/.cache. Please confirm.")


def _check_new_dependency(cmd: str, args: list[str]) -> Decision | None:
    why = "Adding a new dependency requires justification (why, alternatives, license). Please confirm."
    positional = [a for a in args[1:] if not a.startswith("-")]
    if cmd in PACKAGE_MANAGERS_ADD and args and args[0] in PACKAGE_MANAGERS_ADD[cmd]:
        # bare `npm install` / `npm ci` restores the lockfile; only named packages are new.
        # `--prefix <dir>` value is not a package.
        if "--prefix" in args:
            i = args.index("--prefix")
            positional = [a for a in args[1:i] + args[i + 2:] if not a.startswith("-")]
        if positional:
            return _ask(why)
    if cmd in ("pip", "pip3") and args[:1] == ["install"]:
        return _ask(why) if _pip_has_package(args[1:]) else None
    if cmd.startswith("python") and args[:3] == ["-m", "pip", "install"]:
        return _ask(why) if _pip_has_package(args[3:]) else None
    if cmd == "poetry" and args[:1] == ["add"]:
        return _ask(why)
    if cmd == "uv" and (args[:1] == ["add"] or (args[:2] == ["pip", "install"] and _pip_has_package(args[2:]))):
        return _ask(why)
    return None


def _pip_has_package(args: list[str]) -> bool:
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in ("-r", "--requirement", "-e", "--editable", "-c", "--constraint", "-i", "--index-url"):
            skip = True  # file / path / url, not a new named package
        elif not a.startswith("-"):
            return True
    return False


def check_bash(command: str, branch: str | None = None) -> Decision | None:
    """Rule for Bash. ``branch`` is the current git branch (used for bare ``git push``).

    Heredoc bodies and quoted strings are stripped before matching, so commit messages
    and PR bodies never trigger a rule. The strictest decision (deny over ask) wins.
    """
    decisions: list[Decision] = []
    for tokens in split_segments(command):
        env, cmd_tokens = _command_tokens(tokens)
        if any(e.upper() == "HUSKY=0" for e in env):
            decisions.append(_deny("`HUSKY=0` disables the git hooks. Fix the failure instead."))
        if not cmd_tokens:
            continue
        cmd = os.path.basename(cmd_tokens[0])
        args = cmd_tokens[1:]
        found: Decision | None = None
        if cmd == "git":
            # A bare `git -C <worktree> push` pushes the branch of <worktree>, not the one of
            # the session's cwd (e.g. the main checkout on `dev`).
            c_dir = _git_c_dir(cmd_tokens)
            effective = current_branch(c_dir) if c_dir and _git_parts(cmd_tokens)[0] == "push" else branch
            found = _check_git(cmd_tokens, " ".join(cmd_tokens), effective)
        elif cmd == "rm":
            found = _check_rm(args)
        else:
            found = _check_new_dependency(cmd, args)
        if found:
            decisions.append(found)
    for d in decisions:
        if d.action == "deny":
            return d
    return decisions[0] if decisions else None


# --------------------------------------------------------------------------- hook entry


def current_branch(cwd: str | None) -> str | None:
    try:
        res = subprocess.run(
            ["git", "-C", cwd or ".", "branch", "--show-current"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.strip() or None


def evaluate(payload: dict) -> Decision | None:
    """Dispatch a PreToolUse payload to the matching rule."""
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    cwd = payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR")
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if not path:
            return None
        if not os.path.isabs(path):
            path = os.path.join(cwd or os.getcwd(), path)
        return check_edit(path, git_is_applied, git_branch_of)
    if tool == "Bash":
        command = tool_input.get("command") or ""
        # Resolve the branch lazily: only bare `git push` needs it.
        branch = current_branch(cwd) if re.search(r"\bgit\b.*\bpush\b", command) else None
        return check_bash(command, branch)
    return None


def main() -> int:
    try:
        decision = evaluate(json.load(sys.stdin))
        if decision:
            json.dump(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": decision.action,
                        "permissionDecisionReason": decision.reason,
                    }
                },
                sys.stdout,
            )
    except Exception as exc:  # noqa: BLE001 - the guard must never break the session
        print(f"pretooluse_guard: internal error, allowing: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
