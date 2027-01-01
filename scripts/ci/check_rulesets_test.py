"""Tests for check_rulesets.py (AT-241)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import check_rulesets as cr  # noqa: E402

REPO_RULESETS = Path(__file__).resolve().parents[2] / ".github" / "rulesets"

RULESET = {
    "name": "protect-dev",
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/heads/dev"], "exclude": []}},
    "bypass_actors": [],
    "rules": [
        {"type": "deletion"},
        {
            "type": "required_status_checks",
            "parameters": {
                "required_status_checks": [{"context": "B"}, {"context": "A"}]
            },
        },
    ],
}


class CheckRulesetsTest(unittest.TestCase):
    """Validate and diff behaviour."""

    def _setup(self, ruleset: object, workflow: str) -> tuple[Path, Path]:
        tmp = Path(tempfile.mkdtemp())
        (tmp / "rs").mkdir()
        (tmp / "wf").mkdir()
        (tmp / "rs" / "dev.json").write_text(
            json.dumps(ruleset) if not isinstance(ruleset, str) else ruleset
        )
        (tmp / "wf" / "ci.yml").write_text(workflow)
        return tmp / "rs", tmp / "wf"

    def test_valid(self) -> None:
        rs, wf = self._setup(RULESET, "jobs:\n  a:\n    name: A\n  b:\n    name: 'B'\n")
        self.assertEqual(cr.validate(rs, wf), [])

    def test_missing_job_name(self) -> None:
        rs, wf = self._setup(RULESET, "jobs:\n  a:\n    name: A\n")
        self.assertIn("'B'", cr.validate(rs, wf)[0])

    def test_invalid_json_and_missing_fields(self) -> None:
        rs, wf = self._setup("{nope", "")
        self.assertIn("invalid JSON", cr.validate(rs, wf)[0])
        rs, wf = self._setup({"name": "x"}, "")
        self.assertIn("missing fields", cr.validate(rs, wf)[0])

    def test_compare_ignores_order_and_extra_live_fields(self) -> None:
        live = json.loads(json.dumps(RULESET))
        live["id"] = 1
        live["rules"].reverse()
        live["rules"][0]["parameters"]["required_status_checks"].reverse()
        self.assertEqual(
            cr.compare({"protect-dev": RULESET}, {"protect-dev": live}), []
        )

    def test_compare_reports_drift(self) -> None:
        live = json.loads(json.dumps(RULESET))
        live["bypass_actors"] = [
            {"actor_id": 5, "actor_type": "Integration", "bypass_mode": "always"}
        ]
        diffs = cr.compare(
            {"protect-dev": RULESET, "other": RULESET},
            {"protect-dev": live, "x": RULESET},
        )
        self.assertEqual(len(diffs), 3)
        self.assertTrue(any("bypass_actors" in d for d in diffs))

    def test_repo_rulesets_protect_dev_and_main(self) -> None:
        """#109: applying a versioned file must not weaken the live branch protection."""
        rulesets, problems = cr.load_rulesets(REPO_RULESETS)
        self.assertEqual(problems, [])
        expected_checks = {
            "protect-dev": {
                "CI Status Check",
                "PR Fast Check",
                "Secret Scan (gitleaks)",
            },
            "protect-main": {"CI Status Check", "Secret Scan (gitleaks)"},
        }
        self.assertEqual(rulesets.keys(), expected_checks.keys())
        for name, checks in expected_checks.items():
            with self.subTest(ruleset=name):
                ruleset = rulesets[name]
                self.assertEqual(ruleset["enforcement"], "active")
                self.assertEqual(ruleset["bypass_actors"], [])
                self.assertLessEqual(
                    {"deletion", "non_fast_forward", "pull_request"},
                    {rule["type"] for rule in ruleset["rules"]},
                )
                self.assertLessEqual(checks, set(cr.required_contexts(ruleset)))


if __name__ == "__main__":
    unittest.main()
