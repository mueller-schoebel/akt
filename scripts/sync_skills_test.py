"""Tests for scripts/sync_skills.py (#58), including a check of this repository."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync_skills  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class SyncSkillsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / ".agents" / "skills"
        self.copy = self.root / ".claude" / "skills"
        self.write(self.source / "alpha" / "SKILL.md", "alpha")
        self.write(self.source / "alpha" / "refs" / "extra.md", "extra")
        sync_skills.sync(self.root)

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def assert_problem(self, fragment: str) -> None:
        found = sync_skills.problems(self.root)
        self.assertTrue(any(fragment in p for p in found), f"{fragment!r} not in {found}")

    def test_synced_tree_has_no_problems(self) -> None:
        self.assertEqual(sync_skills.problems(self.root), [])
        self.assertEqual(sync_skills.main(["--check"], self.root), 0)

    def test_changed_content_fails(self) -> None:
        self.write(self.copy / "alpha" / "SKILL.md", "edited in the copy")
        self.assert_problem("alpha/SKILL.md differs")
        self.assertEqual(sync_skills.main(["--check"], self.root), 1)

    def test_missing_skill_fails(self) -> None:
        self.write(self.source / "beta" / "SKILL.md", "beta")
        self.assert_problem("beta is missing")

    def test_missing_and_extra_files_fail(self) -> None:
        (self.copy / "alpha" / "refs" / "extra.md").unlink()
        self.write(self.copy / "alpha" / "own.md", "only here")
        self.assert_problem("alpha/refs/extra.md is missing")
        self.assert_problem("alpha/own.md has no source")

    def test_path_text_file_fails_and_is_replaced(self) -> None:
        # What a symlink becomes on Windows with core.symlinks=false.
        shutil.rmtree(self.copy / "alpha")
        self.write(self.copy / "alpha", "../../.agents/skills/alpha")
        self.assert_problem("alpha is not a real directory")
        sync_skills.sync(self.root)
        self.assertEqual(sync_skills.problems(self.root), [])

    def test_symlink_fails_and_is_replaced_without_touching_the_source(self) -> None:
        shutil.rmtree(self.copy / "alpha")
        try:
            (self.copy / "alpha").symlink_to(self.source / "alpha", target_is_directory=True)
        except OSError:
            self.skipTest("symlinks not available")
        self.assert_problem("alpha is not a real directory")
        sync_skills.sync(self.root)
        self.assertEqual(sync_skills.problems(self.root), [])
        self.assertTrue((self.source / "alpha" / "SKILL.md").is_file())

    def test_sync_removes_files_dropped_from_the_source(self) -> None:
        (self.source / "alpha" / "refs" / "extra.md").unlink()
        sync_skills.sync(self.root)
        self.assertFalse((self.copy / "alpha" / "refs" / "extra.md").exists())

    def test_stale_directory_fails_and_sync_keeps_it(self) -> None:
        self.write(self.copy / "removed" / "SKILL.md", "old")
        self.assert_problem("removed has no source")
        self.assertEqual(sync_skills.main([], self.root), 1)
        self.assertTrue((self.copy / "removed" / "SKILL.md").is_file())

    def test_claude_only_skills_are_allowed(self) -> None:
        for name in sync_skills.CLAUDE_ONLY:
            self.write(self.copy / name / "SKILL.md", name)
        self.assertEqual(sync_skills.main([], self.root), 0)


class RepositoryTest(unittest.TestCase):
    def test_claude_skills_match_the_source(self) -> None:
        self.assertEqual(sync_skills.problems(REPO), [], "run: python3 scripts/sync_skills.py")


if __name__ == "__main__":
    unittest.main()
