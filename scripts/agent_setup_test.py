"""Tests for scripts/agent_setup.sh, run against a throwaway repository with a real git worktree.

Run: python3 -m unittest scripts/agent_setup_test.py
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "agent_setup.sh"

# Stands in for node_modules/.bin/husky: writes the hook shims into the current directory.
FAKE_HUSKY = """#!/bin/sh
mkdir -p .husky/_
for f in h pre-push commit-msg; do echo '#!/bin/sh' > .husky/_/$f; chmod +x .husky/_/$f; done
"""


def write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(0o755)


class AgentSetupTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.main = Path(folder.name) / "main"
        self.tree = Path(folder.name) / "tree"
        # No GIT_* variables: inside a hook they would point git at the real repository.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "HUSKY"}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        write(self.main / "App/Backend/app.py", "")
        write(self.main / "package-lock.json", json.dumps({"packages": {"node_modules/a": {"version": "1.0.0"}}}))
        self.git("init", "--quiet", str(self.main), cwd=self.main.parent)
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet", "-m", "init")
        self.git("worktree", "add", "--quiet", "--detach", str(self.tree))
        write(self.main / "node_modules/.bin/husky", FAKE_HUSKY, executable=True)

    def git(self, *args, cwd=None):
        subprocess.run(["git", *args], cwd=cwd or self.main, env=self.env, check=True)

    def venv(self, root: Path) -> None:
        write(root / "App/Backend/venv/bin/ruff", "#!/bin/sh\n", executable=True)

    def setup_tree(self, *args):
        return subprocess.run(["bash", str(SCRIPT), *args], cwd=self.tree, env=self.env, capture_output=True, text=True)

    def hooks_installed(self) -> bool:
        return os.access(self.tree / ".husky/_/pre-push", os.X_OK)

    def test_links_and_installs_the_hooks(self):
        self.venv(self.main)
        result = self.setup_tree()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.tree / "App/Backend/venv").is_symlink())
        self.assertTrue(self.hooks_installed())

    def test_missing_venv_stops_with_a_message_after_the_rest_is_done(self):
        result = self.setup_tree()
        self.assertEqual(result.returncode, 4, result.stderr)
        self.assertIn("make -C App/Backend install-dev", result.stderr)
        self.assertIn("--python 3.13", result.stderr)
        self.assertTrue((self.tree / "node_modules").is_symlink())
        self.assertTrue(self.hooks_installed())

    def test_own_venv_of_the_worktree_is_enough(self):
        self.venv(self.tree)
        result = self.setup_tree()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dangling_venv_link_is_reported(self):
        (self.tree / "App/Backend/venv").symlink_to(self.main / "gone")
        result = self.setup_tree()
        self.assertEqual(result.returncode, 4, result.stderr)

    def test_missing_husky_is_an_error(self):
        self.venv(self.main)
        (self.main / "node_modules/.bin/husky").unlink()
        result = self.setup_tree()
        self.assertEqual(result.returncode, 4)
        self.assertIn("git hooks", result.stderr)

    def test_drift_still_installs_the_hooks_and_reports_the_venv(self):
        write(self.main / "node_modules/.package-lock.json", json.dumps({"packages": {"node_modules/a": {"version": "2.0.0"}}}))
        result = self.setup_tree()
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertFalse((self.tree / "node_modules").exists())
        self.assertTrue(self.hooks_installed())
        self.assertIn("install-dev", result.stderr)

    def test_remove_drops_the_links_and_keeps_the_hooks(self):
        self.venv(self.main)
        self.setup_tree()
        result = self.setup_tree("--remove")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.tree / "node_modules").is_symlink())
        self.assertTrue(self.hooks_installed())


if __name__ == "__main__":
    unittest.main()
