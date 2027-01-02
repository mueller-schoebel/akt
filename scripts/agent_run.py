#!/usr/bin/env python3
"""Thin, token-saving wrapper around EXISTING make/npm gate commands (AT-320).

Usage:
    python3 scripts/agent_run.py <target> [--tail N] [--head N] [--timeout SEC]
    python3 scripts/agent_run.py --list
    python3 scripts/agent_run.py custom [options] -- <command> [args...]
    make agent-run TARGET=lint [ARGS="--tail 60"]

It runs the same commands as the normal gates (no own gate logic), streams
nothing, writes the full output to `.agent-logs/<timestamp>-<target>.log`
(git-ignored) and prints one line per step. On failure it prints only the
failing step's cleaned head/tail plus the log path and stops. The exit code of
the failing step is passed through (124 on timeout).
"""
from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOG_DIR = REPO_ROOT / ".agent-logs"
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
TIMEOUT_EXIT = 124

Step = tuple[str, list[str]]


def _main_checkout() -> Path | None:
    """Return the main checkout (first entry of `git worktree list`), or None."""
    try:
        out = subprocess.run(  # noqa: S603, S607 - fixed argv, no shell
            ["git", "worktree", "list", "--porcelain"], cwd=REPO_ROOT,
            capture_output=True, text=True, check=True, timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    first = out.split("\n", 1)[0]
    return Path(first.removeprefix("worktree ").strip()) if first.startswith("worktree ") else None


def toolchain_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """Environment with the repo's Node major (.nvmrc) and the backend venv first on PATH.

    Agents must not prefix commands with `PATH=...` (that defeats the permission
    allow rules and triggers prompts), so the wrapper does it once, here. The
    venv of this checkout is used if present, otherwise the one of the main checkout.
    """
    env = dict(os.environ if base is None else base)
    prefix: list[str] = []
    nvmrc = REPO_ROOT / ".nvmrc"
    if nvmrc.is_file():
        major = nvmrc.read_text(encoding="utf-8").strip().lstrip("v").split(".")[0]
        versions = sorted(
            Path(env.get("NVM_DIR", str(Path.home() / ".nvm"))).glob(f"versions/node/v{major}.*"),
            key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)],
        )
        if versions:
            prefix.append(str(versions[-1] / "bin"))
    for root in (REPO_ROOT, _main_checkout()):
        venv_bin = root / "App" / "Backend" / "venv" / "bin" if root else None
        if venv_bin and venv_bin.is_dir():
            prefix.append(str(venv_bin))
            break
    if prefix:
        env["PATH"] = os.pathsep.join([*prefix, env.get("PATH", "")])
    return env

_STEPS: dict[str, Step] = {
    "lint": ("lint", ["make", "lint"]),
    "lint-backend": ("lint-backend", ["make", "-C", "App/Backend", "lint"]),
    "lint-frontend": ("lint-frontend", ["npm", "run", "lint", "--prefix", "App/Frontend"]),
    "type-check": ("type-check", ["npm", "run", "type-check", "--prefix", "App/Frontend"]),
    "docs": ("docs", ["npm", "run", "lint:docs", "--prefix", "App/Frontend"]),
    "principles": ("principles", [sys.executable, "scripts/check_principles.py"]),
    "test-backend": ("test-backend", ["npm", "run", "test:backend"]),
    "test-frontend": ("test-frontend", ["npm", "run", "test:run", "--prefix", "App/Frontend"]),
    "test": ("test", ["make", "test"]),
}
# Composite targets mirror .husky/pre-push (same commands; the hook runs these in parallel).
TARGETS: dict[str, list[Step]] = {name: [step] for name, step in _STEPS.items()}
TARGETS["pre-push"] = [
    _STEPS[k] for k in ("lint-frontend", "type-check", "principles", "lint-backend")
]


def clean_lines(text: str, max_width: int = 200) -> list[str]:
    """Strip ANSI/CR noise, truncate long lines, collapse consecutive duplicates."""
    out: list[str] = []
    for raw in ANSI_RE.sub("", text).replace("\r\n", "\n").split("\n"):
        line = raw.split("\r")[-1].rstrip()
        if not line.strip():
            continue
        if len(line) > max_width:
            line = line[: max_width - 3] + "..."
        if out and out[-1].split("  (x")[0] == line:
            count = int(out[-1].rsplit("(x", 1)[1][:-1]) + 1 if "  (x" in out[-1] else 2
            out[-1] = f"{line}  (x{count})"
        else:
            out.append(line)
    return out


def excerpt(text: str, head: int = 15, tail: int = 25) -> str:
    """Cleaned head + tail of `text` with an omission marker in between."""
    lines = clean_lines(text)
    if len(lines) <= head + tail:
        return "\n".join(lines)
    omitted = len(lines) - head - tail
    return "\n".join([*lines[:head], f"... [{omitted} lines omitted] ...", *lines[-tail:]])


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        proc.kill()


def run_step(cmd: list[str], log, timeout: float | None) -> tuple[int, float, str]:
    """Run one command, appending its output to `log`. Returns (code, secs, output)."""
    log.write(f"$ {' '.join(cmd)}\n")
    log.flush()
    start_pos = log.tell()
    start = time.monotonic()
    try:
        proc = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
            cmd, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, start_new_session=True, env=toolchain_env(),
        )
    except FileNotFoundError as exc:
        log.write(f"{exc}\n")
        log.flush()
        return 127, time.monotonic() - start, str(exc)
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        proc.wait()
        log.write(f"\n[agent_run] timeout after {timeout}s\n")
        code = TIMEOUT_EXIT
    log.flush()
    secs = time.monotonic() - start
    with open(log.name, encoding="utf-8", errors="replace") as reader:
        reader.seek(start_pos)
        return code, secs, reader.read()


def run_target(name: str, steps: list[Step], *, head: int = 15, tail: int = 25,
               timeout: float | None = None, log_dir: Path | None = None, out=None) -> int:
    """Run `steps` in order, stop at first failure; returns the exit code."""
    out = out or sys.stdout
    log_dir = Path(log_dir or os.environ.get("AGENT_LOG_DIR") or DEFAULT_LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{datetime.now():%Y%m%d-%H%M%S}-{name}.log"
    total = 0.0
    with open(log_path, "w+", encoding="utf-8") as log:
        for label, cmd in steps:
            code, secs, output = run_step(cmd, log, timeout)
            total += secs
            if code == 0:
                print(f"ok   {label} ({secs:.1f}s)", file=out)
                continue
            reason = "timeout" if code == TIMEOUT_EXIT else f"exit {code}"
            print(f"FAIL {label} ({reason}, {secs:.1f}s)", file=out)
            print(excerpt(output, head, tail), file=out)
            print(f"log: {log_path}", file=out)
            return code
    print(f"PASS {name} ({len(steps)} step(s), {total:.1f}s) log: {log_path}", file=out)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    custom: list[str] = []
    if "--" in argv:
        split = argv.index("--")
        argv, custom = argv[:split], argv[split + 1:]
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("target", nargs="?", help="one of: " + ", ".join([*TARGETS, "custom"]))
    parser.add_argument("--list", action="store_true", help="list targets and their commands")
    parser.add_argument("--head", type=int, default=15, help="failure output: first N lines")
    parser.add_argument("--tail", type=int, default=25, help="failure output: last N lines")
    parser.add_argument("--timeout", type=float, default=None, help="per-step timeout in seconds")
    args = parser.parse_args(argv)
    if args.list or not args.target:
        for name, steps in TARGETS.items():
            print(f"{name}: " + " ; ".join(" ".join(c) for _, c in steps))
        return 0 if args.list else 2
    if args.target == "custom":
        if not custom:
            parser.error("custom needs a command after --")
        steps = [("custom", custom)]
    elif args.target in TARGETS:
        steps = TARGETS[args.target]
    else:
        parser.error(f"unknown target '{args.target}' (see --list)")
    return run_target(args.target, steps, head=args.head, tail=args.tail, timeout=args.timeout)


if __name__ == "__main__":
    sys.exit(main())
