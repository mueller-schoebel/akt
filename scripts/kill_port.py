#!/usr/bin/env python3
"""Cross-platform port-killer for `make clean-ports` (AT-184).

The root Makefile's clean-ports target used to shell out directly to
fuser/lsof, which don't exist on Windows (Git Bash included — they're
Linux-specific utilities, not part of MSYS's POSIX layer). This wraps the
platform-appropriate lookup/kill so the Makefile target itself stays a
single, portable `python3 scripts/kill_port.py <port> [<port> ...]` call.
"""

import subprocess
import sys


def _run(command: list[str]) -> subprocess.CompletedProcess | None:
    """Run a command, tolerating a missing executable (returns None if not found)."""
    try:
        return subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        print(f"'{command[0]}' is not installed — skipping.", file=sys.stderr)
        return None


def _kill_port_unix(port: int) -> None:
    result = _run(["lsof", "-t", f"-i:{port}"])
    if result is None:
        return
    pids = [pid for pid in result.stdout.split() if pid]
    for pid in pids:
        _run(["kill", "-9", pid])
    if pids:
        print(f"Released port {port} (killed PID(s): {', '.join(pids)})")
    else:
        print(f"Port {port} was already free.")


def _kill_port_windows(port: int) -> None:
    result = _run(["netstat", "-ano"])
    if result is None:
        return
    pids = set()
    for line in result.stdout.splitlines():
        if f":{port} " in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        _run(["taskkill", "/F", "/PID", pid])
    if pids:
        print(f"Released port {port} (killed PID(s): {', '.join(pids)})")
    else:
        print(f"Port {port} was already free.")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: kill_port.py <port> [<port> ...]", file=sys.stderr)
        sys.exit(1)

    kill_port = _kill_port_windows if sys.platform == "win32" else _kill_port_unix
    for arg in sys.argv[1:]:
        kill_port(int(arg))


if __name__ == "__main__":
    main()
