"""Tests of .husky/pre-push (#79): every check that fails must block the push.

Runs the real hook with ``sh -e`` (as husky does) against stub ``npm``, ``make``
and ``python3`` commands; nothing is linted.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / ".husky" / "pre-push"

STUB = """#!/bin/sh
call="$(basename "$0") $*"
echo "ran $call"
case "$call" in *"$FAIL"*) exit 1 ;; esac
"""

CHECKS = (
    "python3 scripts/check_principles.py",
    "python3 scripts/ci/check_make_target_drift.py",
    "python3 scripts/ci/ratchet.py check",
    "python3 scripts/ci/check_suppressions.py",
    "npm run --prefix App/Frontend lint",
    "npm run --prefix App/Frontend type-check",
    "make lint",
)


def run_hook(fail: str) -> subprocess.CompletedProcess:
    """Run the hook with stubs; the call containing ``fail`` exits 1."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        (root / "App/Backend").mkdir(parents=True)
        for name in ("npm", "make", "python3"):
            stub = bin_dir / name
            stub.write_text(STUB)
            stub.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAIL": fail}
        return subprocess.run(
            ["sh", "-e", str(HOOK)], cwd=root, env=env, capture_output=True, text=True, timeout=60
        )


class PrePushTest(unittest.TestCase):
    def test_passes_and_runs_every_check(self):
        result = run_hook("no such call")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for check in CHECKS:
            self.assertIn(f"ran {check}", result.stdout)

    def test_every_failing_check_blocks_the_push(self):
        for check in CHECKS:
            with self.subTest(check=check):
                result = run_hook(check)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"ran {check}", result.stdout)


if __name__ == "__main__":
    unittest.main()
