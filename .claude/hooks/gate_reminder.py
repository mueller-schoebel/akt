#!/usr/bin/env python3
"""Stop hook: non-blocking reminder when code changed since the last successful gate run.

Design: Docs/documentation/strategy/process/ai-optimization/claude-gate-reminder.md (AT-313).

Two modes (Claude Code hook commands):
    gate_reminder.py record   PostToolUse(Bash): remember a green gate run (fingerprint per area)
    gate_reminder.py stop     Stop: show a systemMessage if an area is stale

Manual helper (e.g. when a gate was piped through `tail`):
    gate_reminder.py mark [backend|frontend|tooling|docs ...]

The fingerprint is a SHA-256 over the content of all files changed against the merge-base with
origin/dev (committed, staged, unstaged and untracked), split per area. State lives in the
git-dir of the current worktree (`<git-dir>/claude-gate-state.json`), so it is git-ignored and
worktree-aware. The hook only shows a message to the human, never blocks, never loops and
never breaks the session: any internal error ends in exit 0 plus a stderr note.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

STATE_NAME = "claude-gate-state.json"
BASE_REFS = ("origin/dev", "origin/main", "dev", "main")
CODE_AREAS = ("backend", "frontend", "tooling")
AREAS = (*CODE_AREAS, "docs")
# Commands (run from the repo root) that make an area green again, shown in the reminder.
COMMANDS = {
    "backend": "make lint && cd App/Backend && make test",
    "frontend": "cd App/Frontend && npm run lint && npm run type-check && npm run test:run",
    "tooling": 'python3 -m unittest discover -s .claude/hooks -p "*_test.py"',
    "docs": "cd App/Frontend && npm run lint:docs",
}


def area_of(path: str) -> str | None:
    """Classify a repo-relative path; None means it is not tracked by this hook."""
    if path.startswith("App/Backend/"):
        return None if path.endswith(".md") else "backend"
    if path.startswith(("App/Frontend/", "App/CustomerPWA/")):
        return None if path.endswith(".md") else "frontend"
    if path.startswith((".claude/hooks/", "scripts/")) and path.endswith(".py"):
        return "tooling"
    if path.startswith("Docs/") or path.endswith(".md"):
        return "docs"
    return None


# ---------------------------------------------------------------- fingerprint
def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def repo_root(cwd: Path) -> Path | None:
    out = _git(cwd, "rev-parse", "--show-toplevel")
    return Path(out.strip()) if out and out.strip() else None


def state_path(root: Path) -> Path | None:
    out = _git(root, "rev-parse", "--absolute-git-dir")  # per worktree
    return Path(out.strip()) / STATE_NAME if out and out.strip() else None


def merge_base(root: Path) -> str:
    for ref in BASE_REFS:
        out = _git(root, "merge-base", "HEAD", ref)
        if out and out.strip():
            return out.strip()
    return "HEAD"


def fingerprints(root: Path) -> dict[str, str] | None:
    """Return {area: sha256} for areas with changes; None when git is unusable."""
    changed = _git(root, "diff", "--name-only", "--no-renames", merge_base(root))
    untracked = _git(root, "ls-files", "--others", "--exclude-standard")
    if changed is None or untracked is None:
        return None
    paths = sorted(set(changed.split("\n") + untracked.split("\n")) - {""})
    hashes: dict[str, hashlib._Hash] = {}
    for path in paths:
        area = area_of(path)
        if area is None:
            continue
        digest = hashes.setdefault(area, hashlib.sha256())
        try:
            content = (root / path).read_bytes()
        except OSError:
            content = b"<deleted>"
        digest.update(path.encode() + b"\0" + hashlib.sha256(content).digest())
    return {area: digest.hexdigest() for area, digest in hashes.items()}


# ---------------------------------------------------------------- state
def load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- gate recognition
_ENV_RE = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)+")
_PARTIAL_RE = re.compile(r"(::|\s-k\s|\s-t\s|\s--testNamePattern|\s--grep)")


def _segment_areas(segment: str, hint: str | None) -> set[str]:
    cmd = _ENV_RE.sub("", segment.strip())
    if re.match(r"^make\s+(lint|test|ci)\b", cmd):
        scope = {"backend", "frontend"}
        if re.search(r"make\s+(lint|test)\b", cmd) and hint in scope:
            return {hint}
        return scope
    if re.match(r"^npm\s+run\s+lint:docs\b", cmd) or cmd.startswith("markdownlint"):
        return {"docs"}
    if re.match(r"^npm\s+run\s+(lint|type-check)\b", cmd):
        return {"frontend"}
    if re.match(r"^npm\s+run\s+test:all\b", cmd):
        return {"backend", "frontend"}
    if re.match(r"^(npm\s+run\s+test(:run)?\b|npx\s+vitest\b|vitest\b)", cmd):
        return set() if _PARTIAL_RE.search(" " + cmd) else {"frontend"}
    if re.match(r"^(python3?\s+-m\s+pytest\b|pytest\b|\S*/pytest\b)", cmd):
        return set() if _PARTIAL_RE.search(" " + cmd) else {"backend"}
    if re.match(r"^(ruff\s+check\b|python3?\s+-m\s+ruff\b)", cmd):
        return {"backend"}
    if re.match(r"^python3?\s+-m\s+unittest\s+discover\b", cmd) and ".claude/hooks" in cmd:
        return {"tooling"}
    return set()


def gate_areas(command: str) -> set[str]:
    """Areas a successfully finished Bash command validates ("" if it is no gate run).

    Commands whose exit status is masked (`||`, pipes) are ignored, so a failing gate piped
    through `tail` is never recorded as green. Use the `mark` helper for those.
    """
    if "||" in command or re.search(r"(?<!\|)\|(?!\|)", command):
        return set()
    areas: set[str] = set()
    hint: str | None = None
    for segment in re.split(r"&&|;|\n", command):
        cd = re.match(r"^\s*cd\s+(\S+)", segment)
        if cd:
            target = cd.group(1)
            hint = "backend" if "Backend" in target else "frontend" if "Frontend" in target else None
            continue
        areas |= _segment_areas(segment, hint)
    return areas


# ---------------------------------------------------------------- hook modes
def record(payload: dict, areas: set[str] | None = None) -> None:
    """Remember the current fingerprints as green for the areas the finished command covers."""
    if areas is None:
        if payload.get("tool_name") != "Bash":
            return
        if (payload.get("tool_response") or {}).get("interrupted"):
            return
        areas = gate_areas((payload.get("tool_input") or {}).get("command", ""))
    if not areas:
        return
    root = repo_root(Path(payload.get("cwd") or "."))
    sp = state_path(root) if root else None
    prints = fingerprints(root) if root else None
    if not (root and sp and prints is not None):
        return
    state = load_state(sp)
    green = state.get("green") if isinstance(state.get("green"), dict) else {}
    for area in areas:
        green[area] = prints.get(area, "")
    state["green"] = green
    save_state(sp, state)


def stale_areas(prints: dict[str, str], green: dict) -> list[str]:
    stale = [a for a in AREAS if a in prints and green.get(a) != prints[a]]
    # Docs-only changes stay quiet; docs are listed only next to stale code.
    return stale if any(a in CODE_AREAS for a in stale) else []


def message(areas: list[str]) -> str:
    lines = ["Code changed since the last green gate run (" + ", ".join(areas) + "). Before calling it done, run:"]
    lines += [f"  {a}: {COMMANDS[a]}" for a in areas]
    return "\n".join(lines)


def stop(payload: dict) -> dict | None:
    """Return a non-blocking systemMessage once per distinct stale state."""
    if payload.get("stop_hook_active"):
        return None
    root = repo_root(Path(payload.get("cwd") or "."))
    sp = state_path(root) if root else None
    prints = fingerprints(root) if root else None
    if not (root and sp and prints is not None):
        return None
    state = load_state(sp)
    green = state.get("green") if isinstance(state.get("green"), dict) else {}
    stale = stale_areas(prints, green)
    if not stale:
        return None
    signature = hashlib.sha256("|".join(f"{a}:{prints[a]}" for a in stale).encode()).hexdigest()
    if state.get("reminded") == signature:
        return None
    state["reminded"] = signature
    try:
        save_state(sp, state)
    except OSError:
        pass
    return {"systemMessage": message(stale)}


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else ""
    try:
        if mode == "mark":
            wanted = {a for a in argv[2:] if a in AREAS} or set(AREAS)
            record({"cwd": "."}, wanted)
            return 0
        try:
            payload = json.load(sys.stdin)
        except ValueError:
            return 0
        if not isinstance(payload, dict):
            return 0
        if mode == "record":
            record(payload)
        elif mode == "stop":
            result = stop(payload)
            if result:
                print(json.dumps(result))
    except Exception as exc:  # noqa: BLE001 - a hook must never break the session
        print(f"gate_reminder: ignored internal error: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
