"""Tests for scripts/ci/trend_report.py (AT-304). Run: python3 -m unittest scripts/ci/trend_report_test.py"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trend_report  # noqa: E402


class TrendReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        src = self.tmp / "src.py"
        src.write_text("ALLOW = {'a': 1, 'b': 2}\n")
        self.baseline = self.tmp / "baseline.json"
        self.baseline.write_text(json.dumps({"metrics": {
            "allow": {"value": 3, "direction": "lower", "source": {"kind": "ast-len", "file": str(src), "name": "ALLOW"}},
            "cov": {"value": 90, "direction": "higher", "source": {"kind": "coverage-xml"}}}}))
        self.out_json, self.out_md = self.tmp / "t.json", self.tmp / "t.md"

    def run_report(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = trend_report.main(["report", "--baseline", str(self.baseline), "--out-json", str(self.out_json),
                                      "--out-md", str(self.out_md), *extra])
        return code, out.getvalue()

    def write(self, name, data):
        path = self.tmp / name
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        return str(path)

    def test_static_metrics_only_marks_rest_missing(self):
        code, _ = self.run_report()
        self.assertEqual(code, 0)
        report = json.loads(self.out_json.read_text())
        self.assertEqual(report["metrics"]["allow"]["value"], 2)
        self.assertEqual(report["metrics"]["allow"]["baseline"], 3)
        self.assertNotIn("cov", report["metrics"])
        self.assertIn("backend coverage", report["missing"])
        self.assertIn("Not available this week", self.out_md.read_text())

    def test_all_inputs_and_deltas(self):
        a11y = self.tmp / "a11y"
        a11y.mkdir()
        (a11y / "x.json").write_text(json.dumps({"screen": "x", "theme": "dark", "violations": [
            {"id": "label", "impact": "critical", "nodes": 2}, {"id": "region", "impact": "moderate", "nodes": 1}]}))
        previous = self.write("prev.json", {"metrics": {"allow": {"value": 3}, "backend_coverage": {"value": 91.0},
                                                        "a11y_violations": {"value": 1}}})
        code, out = self.run_report(
            "--eslint-json", self.write("es.json", [{"warningCount": 4}]),
            "--coverage-xml", self.write("c.xml", '<coverage line-rate="0.9"/>'),
            "--frontend-coverage", self.write("fc.json", {"total": {"lines": {"pct": 70.126}}}),
            "--a11y-report", str(a11y),
            "--npm-audit", self.write("npm.json", {"metadata": {"vulnerabilities": {"info": 0, "high": 2, "critical": 1}}}),
            "--pip-audit", self.write("pip.json", {"dependencies": [{"vulns": [{}, {}]}, {"vulns": []}]}),
            "--previous", previous, "--source", "a11y=run 1")
        self.assertEqual(code, 0, out)
        m = json.loads(self.out_json.read_text())["metrics"]
        self.assertEqual(m["frontend_eslint_warnings"]["value"], 4)
        self.assertEqual(m["frontend_coverage"]["value"], 70.13)
        self.assertEqual((m["a11y_violations"]["value"], m["a11y_minor_moderate"]["value"]), (1, 1))
        self.assertEqual((m["npm_audit_dev_high"]["value"], m["npm_audit_dev_critical"]["value"]), (2, 1))
        self.assertNotIn("npm_audit_dev_info", m)
        self.assertEqual(m["pip_audit_vulnerabilities"]["value"], 2)
        self.assertEqual((m["allow"]["delta"], m["allow"]["trend"]), (-1, "better"))
        self.assertEqual((m["backend_coverage"]["delta"], m["backend_coverage"]["trend"]), (-1.0, "worse"))
        self.assertEqual(m["a11y_violations"]["trend"], "same")
        self.assertIn("a11y: run 1", self.out_md.read_text())

    def test_bandit_and_trivy_counts(self):
        bandit = self.write("bandit.json", {"results": [{"issue_severity": "HIGH"}, {"issue_severity": "LOW"}],
                                            "errors": []})
        trivy_backend = self.write("trivy-backend.json", {"Results": [
            {"Target": "os", "Vulnerabilities": [{"VulnerabilityID": "CVE-1"}, {"VulnerabilityID": "CVE-2"}]},
            {"Target": "python-pkg", "Vulnerabilities": None}]})
        trivy_frontend = self.write("trivy-frontend.json", {"Results": [{"Target": "os"}]})
        previous = self.write("prev.json", {"metrics": {"trivy_vulnerabilities": {"value": 3}}})
        code, out = self.run_report("--bandit-json", bandit, "--trivy-json", trivy_backend,
                                    "--trivy-json", trivy_frontend, "--previous", previous)
        self.assertEqual(code, 0, out)
        report = json.loads(self.out_json.read_text())
        m = report["metrics"]
        self.assertEqual((m["bandit_findings"]["value"], m["bandit_high"]["value"]), (2, 1))
        self.assertEqual(m["trivy_vulnerabilities"]["value"], 2)
        self.assertIn("2 images", m["trivy_vulnerabilities"]["source"])
        self.assertEqual(m["trivy_vulnerabilities"]["trend"], "better")
        self.assertNotIn("bandit", report["missing"])
        self.assertNotIn("trivy", report["missing"])

    def test_missing_bandit_and_trivy_are_na_not_zero(self):
        self.assertEqual(self.run_report()[0], 0)
        report = json.loads(self.out_json.read_text())
        self.assertNotIn("bandit_findings", report["metrics"])
        self.assertNotIn("trivy_vulnerabilities", report["metrics"])
        self.assertIn("bandit", report["missing"])
        self.assertIn("trivy", report["missing"])

    def test_job_times_are_the_median_per_job_over_successful_runs(self):
        def job(name, seconds, conclusion="success"):
            return json.dumps({"name": name, "conclusion": conclusion, "started_at": "2026-01-01T00:00:00Z",
                               "completed_at": f"2026-01-01T00:{seconds // 60:02d}:{seconds % 60:02d}Z"})

        jobs = self.write("jobs.jsonl", "\n".join([
            job("Integration Tests", 200), job("Integration Tests", 100), job("Integration Tests", 400),
            job("Integration Tests", 1, "skipped"), job("Integration Tests", 1, "cancelled"),
            job("Frontend Tests (shard 1/3)", 60)]))
        previous = self.write("prev.json", {"metrics": {"ci_seconds: Integration Tests": {"value": 250}}})
        code, out = self.run_report("--job-times", jobs, "--previous", previous)
        self.assertEqual(code, 0, out)
        report = json.loads(self.out_json.read_text())
        entry = report["metrics"]["ci_seconds: Integration Tests"]
        self.assertEqual((entry["value"], entry["trend"]), (200, "better"))
        self.assertIn("median of 3", entry["source"])
        self.assertEqual(report["metrics"]["ci_seconds: Frontend Tests (shard 1/3)"]["value"], 60)
        self.assertNotIn("CI job times", report["missing"])

    def test_missing_job_times_are_na(self):
        self.assertEqual(self.run_report()[0], 0)
        self.assertIn("CI job times", json.loads(self.out_json.read_text())["missing"])

    def test_bad_input_exits_2(self):
        code, out = self.run_report("--eslint-json", self.write("bad.json", "{nope"))
        self.assertEqual(code, 2)
        self.assertIn("ERROR", out)

    def test_without_scanners_leaves_scanner_counts_out_of_every_output(self):
        a11y = self.tmp / "a11y"
        a11y.mkdir()
        (a11y / "x.json").write_text(json.dumps({"screen": "x", "theme": "dark", "violations": []}))
        previous = self.write("prev.json", {"metrics": {"bandit_findings": {"value": 1}, "allow": {"value": 3}}})
        code, out = self.run_report(
            "--without-scanners",
            "--npm-audit", self.write("npm.json", {"metadata": {"vulnerabilities": {"high": 2}}}),
            "--pip-audit", self.write("pip.json", {"dependencies": [{"vulns": [{}]}]}),
            "--bandit-json", self.write("bandit.json", {"results": [{"issue_severity": "HIGH"}]}),
            "--trivy-json", self.write("trivy.json", {"Results": []}),
            "--coverage-xml", self.write("c.xml", '<coverage line-rate="0.9"/>'),
            "--eslint-json", self.write("es.json", [{"warningCount": 4}]),
            "--a11y-report", str(a11y), "--previous", previous)
        self.assertEqual(code, 0, out)
        report = json.loads(self.out_json.read_text())
        self.assertLessEqual({"allow", "backend_coverage", "frontend_eslint_warnings", "a11y_violations"},
                             set(report["metrics"]))
        for text in (out, self.out_md.read_text(), self.out_json.read_text()):
            for scanner in ("npm", "pip_audit", "pip-audit", "bandit", "trivy_vulnerabilities"):
                self.assertNotIn(scanner, text)
        self.assertEqual(report["missing"], ["frontend coverage", "CI job times"])

    def test_public_workflow_publishes_no_scanner_counts(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/trend-report.yml").read_text(encoding="utf-8")
        self.assertIn("--without-scanners", workflow)
        for scanner in ("npm-audit", "pip-audit", "bandit", "trivy"):
            self.assertNotIn(scanner, workflow)
        installs = [line for line in workflow.splitlines() if "npm ci" in line]
        self.assertTrue(installs)
        for line in installs:  # npm ci prints an audit summary into the log by default
            self.assertIn("--no-audit", line)

    def test_a11y_markdown(self):
        a11y = self.tmp / "a11y"
        a11y.mkdir()
        (a11y / "login-light.json").write_text(json.dumps({"screen": "login", "theme": "light", "violations": [
            {"id": "label", "impact": "serious", "nodes": 3, "helpUrl": "https://example.invalid"}]}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(trend_report.main(["a11y", str(a11y)]), 0)
        self.assertIn("1 scans, 1 serious/critical", out.getvalue())
        self.assertIn("| login | light | serious | [label](https://example.invalid) | 3 |", out.getvalue())


if __name__ == "__main__":
    unittest.main()
