"""The backend hash locks stay in a shape that Dependabot can regenerate (issue #69).

Dependabot's ``uv`` updater rebuilds the ``uv pip compile`` call from the text of each lock:
``--universal`` and ``--python-version`` are only passed on when the header names them. The
``pip`` updater runs pip-compile instead, which resolves for one platform and drops the
markers, so ``pip install --require-hashes`` fails.

Run with ``python3 -m unittest scripts/ci/dependency_lock_test.py``.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND = REPO_ROOT / "App" / "Backend"
LOCKS = ("requirements.txt", "requirements-dev.txt", "requirements-semgrep.txt")
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==([^\s;\\]+)", re.MULTILINE)


def pins(filename: str) -> dict[str, str]:
    """Return ``{normalised name: version}`` of every ``==`` pin in a requirements file."""
    text = (BACKEND / filename).read_text(encoding="utf-8")
    return {re.sub(r"[-_.]+", "-", name).lower(): version for name, version in PIN.findall(text)}


def header(filename: str) -> str:
    """Return the leading comment block of a lock."""
    lines = (BACKEND / filename).read_text(encoding="utf-8").splitlines()
    end = next(i for i, line in enumerate(lines) if not line.startswith("#"))
    return "\n".join(lines[:end])


class DependencyLockTest(unittest.TestCase):
    def test_dependabot_updates_the_backend_with_uv(self):
        config = (REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        entries = re.split(r"^\s*- package-ecosystem:", config, flags=re.MULTILINE)[1:]
        ecosystems = {
            entry.split()[0].strip("'\"")
            for entry in entries
            if re.search(r"^\s*directory:\s*['\"]?/App/Backend['\"]?\s*$", entry, re.MULTILINE)
        }
        self.assertIn("uv", ecosystems)
        self.assertNotIn("pip", ecosystems)

    def test_lock_headers_carry_the_options_dependabot_reads(self):
        for lock in LOCKS:
            with self.subTest(lock=lock):
                for option in ("--universal", "--python-version 3.13", "--generate-hashes"):
                    self.assertIn(option, header(lock))

    def test_dev_lock_constraint_is_part_of_the_input_file(self):
        # A `-c` given only on the command line is lost when Dependabot recompiles.
        source = (BACKEND / "requirements-dev.in").read_text(encoding="utf-8")
        self.assertRegex(source, re.compile(r"^-c requirements\.txt$", re.MULTILINE))

    def test_dev_lock_has_the_runtime_versions(self):
        dev = pins("requirements-dev.txt")
        different = {n: (v, dev.get(n)) for n, v in pins("requirements.txt").items() if dev.get(n) != v}
        self.assertEqual({}, different)

    def test_locks_contain_the_direct_pins(self):
        for lock in LOCKS:
            with self.subTest(lock=lock):
                locked = pins(lock)
                direct = pins(lock.removesuffix(".txt") + ".in")
                self.assertEqual({}, {n: v for n, v in direct.items() if locked.get(n) != v})


if __name__ == "__main__":
    unittest.main()
