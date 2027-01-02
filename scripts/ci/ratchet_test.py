"""Tests for scripts/ci/ratchet.py (AT-314). Run: python3 -m unittest scripts/ci/ratchet_test.py"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ratchet  # noqa: E402


class RatchetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src.py"
        self.src.write_text("ALLOW: dict[str, str] = {'a': 'x', 'b': 'y'}\nOTHER = {1}\n")
        self.xml = self.tmp / "cov.xml"
        self.baseline = self.tmp / "baseline.json"

    def write_baseline(self, metrics):
        self.baseline.write_text(json.dumps({"metrics": metrics}))

    def cov(self, rate, base=90.0, tol=0.2):
        self.xml.write_text(f'<coverage line-rate="{rate}"></coverage>')
        self.write_baseline({"cov": {"value": base, "direction": "higher", "tolerance": tol,
                                     "source": {"kind": "coverage-xml"}}})

    def lst(self, base):
        self.write_baseline({"allow": {"value": base, "direction": "lower",
                                       "source": {"kind": "ast-len", "file": str(self.src), "name": "ALLOW"}}})

    def check(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ratchet.main(["check", "--baseline", str(self.baseline), *extra])
        return code, out.getvalue() + err.getvalue()

    def stored(self, name):
        return json.loads(self.baseline.read_text())["metrics"][name]["value"]

    def summary(self, pct, base=88.0, metric="lines"):
        file = self.tmp / "coverage-summary.json"
        file.write_text(json.dumps({"total": {"lines": {"pct": pct}}}))
        self.write_baseline({"fe": {"value": base, "direction": "higher", "tolerance": 0.2,
                                    "source": {"kind": "coverage-summary", "metric": metric}}})
        return self.check("--coverage-summary", str(file))

    def test_coverage_summary_within_tolerance_passes(self):
        self.assertEqual(self.summary(87.85)[0], 0)

    def test_coverage_summary_worse_fails(self):
        self.assertEqual(self.summary(87.0)[0], 1)

    def test_coverage_summary_unusable_input_is_an_error(self):
        # istanbul writes "Unknown" for an empty report
        self.assertEqual(self.summary("Unknown")[0], 2)
        self.assertEqual(self.summary(88.0, metric="branches")[0], 2)

    def test_coverage_summary_without_input_is_skipped(self):
        self.summary(1.0)
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertIn("skip", out)

    def dead(self, report, base=1):
        file = self.tmp / "dead.json"
        file.write_text(json.dumps(report))
        self.write_baseline({"dead": {"value": base, "direction": "lower", "source": {"kind": "fallow-json"}}})
        return self.check("--fallow-json", str(file))

    @staticmethod
    def report(*paths):
        empty = {k: [] for k in ratchet.DEAD_CODE_KINDS}
        return {"kind": "dead-code", "entry_points": {"total": 1}, **empty,
                "unused_exports": [{"path": p} for p in paths]}

    def test_dead_code_ignores_barrels_and_test_helpers(self):
        self.assertEqual(self.dead(self.report("src/a.ts", "src/x/index.ts", "src/tests/setup.ts"))[0], 0)

    def test_dead_code_growth_fails(self):
        self.assertEqual(self.dead(self.report("src/a.ts", "src/b.ts"))[0], 1)

    def test_dead_code_unusable_report_is_an_error(self):
        self.assertEqual(self.dead({"error": True})[0], 2)
        self.assertEqual(self.dead({**self.report(), "entry_points": {"total": 0}})[0], 2)

    def test_equal_passes(self):
        self.cov(0.9)
        self.assertEqual(self.check("--coverage-xml", str(self.xml))[0], 0)

    def test_within_tolerance_passes(self):
        self.cov(0.8985)
        self.assertEqual(self.check("--coverage-xml", str(self.xml))[0], 0)

    def test_worse_fails(self):
        self.cov(0.85)
        code, out = self.check("--coverage-xml", str(self.xml))
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_list_growth_fails(self):
        self.lst(1)
        self.assertEqual(self.check()[0], 1)

    def test_better_passes_and_suggests(self):
        self.lst(3)
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertIn("--update", out)
        self.assertEqual(self.stored("allow"), 3)

    def test_update_writes_only_improvement(self):
        self.lst(3)
        self.assertEqual(self.check("--update")[0], 0)
        self.assertEqual(self.stored("allow"), 2)

    def test_update_never_writes_worse(self):
        self.lst(1)
        self.assertEqual(self.check("--update")[0], 1)
        self.assertEqual(self.stored("allow"), 1)

    def test_external_source_skipped_without_input(self):
        self.cov(0.1)
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertIn("skip", out)

    def test_malformed_baseline_fails_clearly(self):
        for content in ["not json", "{}", '{"metrics": {"m": {"value": "x"}}}',
                        '{"metrics": {"m": {"value": 1, "direction": "up", "source": {"kind": "ast-len"}}}}',
                        '{"metrics": {"m": {"value": 1, "direction": "lower"}}}']:
            self.baseline.write_text(content)
            code, out = self.check()
            self.assertEqual(code, 2, content)
            self.assertIn("ERROR", out)

    def test_missing_baseline_and_unknown_source(self):
        self.baseline.unlink(missing_ok=True)
        self.assertEqual(self.check()[0], 2)
        self.write_baseline({"m": {"value": 1, "direction": "lower", "source": {"kind": "magic"}}})
        self.assertEqual(self.check()[0], 2)

    def test_missing_literal_fails_clearly(self):
        self.write_baseline({"m": {"value": 1, "direction": "lower",
                                   "source": {"kind": "ast-len", "file": str(self.src), "name": "NOPE"}}})
        code, out = self.check()
        self.assertEqual(code, 2)
        self.assertIn("NOPE", out)

    def test_regex_count_and_eslint(self):
        yml = self.tmp / "t.yaml"
        yml.write_text("- id: A\n  - id: B\nother: 1\n")
        es = self.tmp / "es.json"
        es.write_text(json.dumps([{"warningCount": 2}, {"warningCount": 1}]))
        self.write_baseline({
            "r": {"value": 2, "direction": "lower", "source": {"kind": "regex-count", "file": str(yml), "pattern": r"^\s*- id:"}},
            "e": {"value": 3, "direction": "lower", "source": {"kind": "eslint-json"}}})
        self.assertEqual(self.check("--eslint-json", str(es))[0], 0)

    def a11y_dir(self, *impacts_per_report):
        d = self.tmp / "a11y"
        d.mkdir()
        for i, impacts in enumerate(impacts_per_report):
            (d / f"s{i}.json").write_text(json.dumps({"violations": [{"id": "r", "impact": x} for x in impacts]}))
        return d

    def test_a11y_counts_only_serious_and_critical(self):
        d = self.a11y_dir(["critical", "minor"], ["serious", "moderate"], [])
        self.write_baseline({"a": {"value": 2, "direction": "lower", "source": {"kind": "a11y-report", "reports": 3}}})
        self.assertEqual(self.check("--a11y-report", str(d))[0], 0)

    def test_a11y_new_violation_fails(self):
        d = self.a11y_dir(["critical", "serious"], ["serious"])
        self.write_baseline({"a": {"value": 2, "direction": "lower", "source": {"kind": "a11y-report"}}})
        self.assertEqual(self.check("--a11y-report", str(d))[0], 1)

    def test_a11y_missing_report_is_an_error_not_an_improvement(self):
        d = self.a11y_dir(["critical"])
        self.write_baseline({"a": {"value": 2, "direction": "lower", "source": {"kind": "a11y-report", "reports": 2}}})
        code, out = self.check("--a11y-report", str(d))
        self.assertEqual(code, 2)
        self.assertIn("expected 2 a11y reports, found 1", out)

    def semgrep(self, check_ids, base, errors=(), scanned=("a.py",)):
        f = self.tmp / "semgrep.json"
        f.write_text(json.dumps({"results": [{"check_id": c} for c in check_ids], "errors": list(errors),
                                 "paths": {"scanned": list(scanned)}}))
        self.write_baseline({"s": {"value": base, "direction": "lower",
                                   "source": {"kind": "semgrep-json", "rule_prefix": "tenant-"}}})
        return self.check("--semgrep-json", str(f))

    def test_semgrep_counts_only_prefixed_rules(self):
        ids = [".semgrep.tenant-route-without-guard", "tenant-year-unscoped-read", "semgrep.other-rule"]
        self.assertEqual(self.semgrep(ids, 2)[0], 0)
        self.assertEqual(self.semgrep(ids, 1)[0], 1)

    def test_semgrep_errors_or_empty_scan_are_errors_not_improvements(self):
        self.assertEqual(self.semgrep([], 1, errors=[{"level": "error"}])[0], 2)
        self.assertEqual(self.semgrep([], 1, scanned=())[0], 2)

    def test_repo_baseline_is_well_formed(self):
        ratchet.load_baseline(ratchet.DEFAULT_BASELINE)


if __name__ == "__main__":
    unittest.main()
