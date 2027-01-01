"""Tests for check_skills.py (stdlib only)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_skills  # noqa: E402

GOOD = """---
name: good
description: Use when testing the validator.
---

# Good

See `scripts/tool.py` and [the doc](../../../Docs/doc.md#part).

## Check

```bash
make lint
```
"""


class CheckSkillsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("Makefile", ".PHONY: lint\nlint:\n\ttrue\n")
        self.write("scripts/tool.py", "")
        self.write("Docs/doc.md", "")

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def findings(self, text: str, folder: str = ".agents/skills/good") -> set[str]:
        self.write(f"{folder}/SKILL.md", text)
        return check_skills.findings(self.root)

    def codes(self, text: str) -> set[str]:
        return {entry.split(" ", 1)[1] for entry in self.findings(text)}

    def test_good_skill_has_no_findings(self) -> None:
        self.assertEqual(self.findings(GOOD), set())

    def test_missing_frontmatter(self) -> None:
        self.assertIn("frontmatter", self.codes(GOOD.split("---\n", 2)[2]))

    def test_name_must_equal_folder(self) -> None:
        self.assertEqual(self.codes(GOOD.replace("name: good", "name: other")), {"name"})

    def test_description_must_start_with_use_when(self) -> None:
        self.assertEqual(self.codes(GOOD.replace("Use when", "Guides. Use when")), {"description"})

    def test_quoted_and_folded_description(self) -> None:
        for value in ('"Use when quoted."', ">\n  Use when folded\n  over two lines."):
            text = GOOD.replace("Use when testing the validator.", value)
            self.assertEqual(self.findings(text), set(), value)

    def test_missing_paths(self) -> None:
        text = GOOD.replace("scripts/tool.py", "scripts/gone.py:12").replace("doc.md", "gone.md")
        self.assertEqual(self.codes(text), {"path:scripts/gone.py", "path:../../../Docs/gone.md"})

    def test_root_absolute_code_spans_are_checked(self) -> None:
        text = GOOD + "\n`/scripts/gone.py` `/scripts/tool.py` `/api/`\n"
        self.assertEqual(self.codes(text), {"path:scripts/gone.py"})

    def test_placeholders_fences_urls_and_shorthand_are_not_paths(self) -> None:
        extra = (
            "\n`scripts/<name>.py` `scripts/*.py` `scripts/{a,b}.py` `scripts/...` `/api/` `app/x.py`\n"
            "`origin/dev` [web](https://example.org/x) [here](#good) `[x](gone.md)` [root](/Docs/doc.md)\n"
            "```md\n[x](gone.md) `scripts/gone.py`\n```\n"
        )
        self.assertEqual(self.findings(GOOD + extra), set())

    def test_check_section_is_required(self) -> None:
        self.assertEqual(self.codes(GOOD.replace("## Check", "## Checklist")), {"check"})

    def test_check_section_needs_an_existing_make_target(self) -> None:
        self.assertEqual(self.codes(GOOD.replace("make lint", "npm test")), {"check"})
        self.assertEqual(self.codes(GOOD.replace("make lint", "make gone")), {"check"})

    def test_make_call_outside_the_section_does_not_count(self) -> None:
        text = GOOD.replace("make lint", "npm test") + "\n## Other\n\n`make lint`\n"
        self.assertEqual(self.codes(text), {"check"})

    def test_check_heading_inside_a_fence_does_not_count(self) -> None:
        text = GOOD.replace("## Check", "```md\n## Check\n`make lint`\n```")
        self.assertEqual(self.codes(text), {"check"})

    def test_all_skill_locations_are_checked(self) -> None:
        bad = "no frontmatter\n"
        self.write(".agents/skills/empty/notes.md", "")
        self.write(".github/agents/skills/area/deep/SKILL.md", bad)
        self.write(".claude/skills/compliance-review/SKILL.md", bad)
        self.write(".claude/skills/copy/SKILL.md", bad)  # copies are covered by sync_skills.py
        found = check_skills.findings(self.root)
        self.assertIn(".agents/skills/empty skill-file", found)
        self.assertIn(".github/agents/skills/area/deep frontmatter", found)
        self.assertIn(".claude/skills/compliance-review frontmatter", found)
        self.assertFalse([f for f in found if "/copy" in f])

    def test_baseline_covers_known_findings_and_fails_on_new_and_stale(self) -> None:
        self.write(".agents/skills/good/SKILL.md", GOOD.replace("Use when", "Use if"))
        known = ".agents/skills/good description"
        self.assertEqual(check_skills.problems(self.root, {known}), [])
        self.assertIn("new: " + known, check_skills.problems(self.root, set()))
        stale = ".agents/skills/good check"
        self.assertIn("stale: " + stale, check_skills.problems(self.root, {known, stale}))


if __name__ == "__main__":
    unittest.main()
