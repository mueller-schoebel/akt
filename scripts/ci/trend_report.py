"""AT-304 weekly trend report: collect already-produced quality metrics.

Stdlib only, no network. Reads whatever inputs it is given (all optional), adds
the self-measuring ratchet metrics from ``.ratchets/baseline.json`` and writes
a small JSON + Markdown summary. With ``--previous`` (last week's JSON) every
metric gets a delta. A missing input is reported as ``n/a``, never as zero.

Commands:

* ``report [--eslint-json F] [--coverage-xml F] [--frontend-coverage F]
  [--a11y-report DIR] [--npm-audit F] [--pip-audit F] [--bandit-json F]
  [--trivy-json F ...] [--job-times F] [--previous F] [--without-scanners]
  [--source NAME=TEXT ...] --out-json F --out-md F``
* ``a11y DIR``: Markdown table of an axe report directory (job summary of the
  E2E job).

``--without-scanners`` leaves all scanner results out of the report.

This script never fails on a bad value; gating stays with ``ratchet.py``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ratchet  # noqa: E402

LOWER, HIGHER = "lower", "higher"


def npm_audit_counts(file: Path) -> dict[str, int]:
    """Vulnerability counts per severity from ``npm audit --json``."""
    vulns = json.loads(file.read_text(encoding="utf-8")).get("metadata", {}).get("vulnerabilities", {})
    return {k: int(v) for k, v in vulns.items() if k != "info"}


def pip_audit_count(file: Path) -> int:
    """Number of known vulnerabilities in a ``pip-audit -f json`` report."""
    data = json.loads(file.read_text(encoding="utf-8"))
    deps = data.get("dependencies", []) if isinstance(data, dict) else data
    return sum(len(d.get("vulns", [])) for d in deps)


def bandit_counts(file: Path) -> dict[str, int]:
    """Bandit findings (``bandit -f json``): total plus HIGH-severity count."""
    results = json.loads(file.read_text(encoding="utf-8")).get("results", [])
    return {"total": len(results), "high": sum(1 for r in results if r.get("issue_severity") == "HIGH")}


def trivy_count(file: Path) -> int:
    """Vulnerabilities in a ``trivy --format json`` image report (after its own filters/ignores)."""
    results = json.loads(file.read_text(encoding="utf-8")).get("Results") or []
    return sum(len(r.get("Vulnerabilities") or []) for r in results)


def frontend_coverage(file: Path) -> float:
    """Line coverage percent from a vitest/istanbul ``coverage-summary.json``."""
    return round(float(json.loads(file.read_text(encoding="utf-8"))["total"]["lines"]["pct"]), 2)


def job_times(file: Path) -> dict[str, tuple[int, int]]:
    """(median seconds, number of runs) per job name, from JSON lines of jobs-API job objects.

    Only successful jobs count: a skipped or cancelled one would look like a speed-up.
    """
    durations: dict[str, list[float]] = {}
    for line in file.read_text(encoding="utf-8").splitlines():
        job = json.loads(line)
        if job["conclusion"] != "success":
            continue
        started, completed = (dt.datetime.fromisoformat(job[k]) for k in ("started_at", "completed_at"))
        durations.setdefault(job["name"], []).append((completed - started).total_seconds())
    return {name: (round(statistics.median(values)), len(values)) for name, values in durations.items()}


def collect(args: argparse.Namespace) -> dict[str, dict]:
    """Measure every metric whose input is available."""
    metrics: dict[str, dict] = {}

    def add(name, value, direction, source):
        metrics[name] = {"value": value, "direction": direction, "source": source}

    baseline = ratchet.load_baseline(Path(args.baseline))["metrics"]
    for name, entry in baseline.items():
        kind = entry["source"]["kind"]
        if kind in ratchet.EXTERNAL:
            continue
        add(name, ratchet.measure(entry["source"], args), entry["direction"], f"repo ({kind})")
    if args.eslint_json:
        add("frontend_eslint_warnings", ratchet.eslint_json(Path(args.eslint_json)), LOWER, "eslint")
    if args.coverage_xml:
        add("backend_coverage", ratchet.coverage_xml(Path(args.coverage_xml)), HIGHER, "coverage.xml")
    if args.frontend_coverage:
        add("frontend_coverage", frontend_coverage(Path(args.frontend_coverage)), HIGHER, "coverage-summary.json")
    if args.a11y_report:
        reports = ratchet.load_a11y_reports(Path(args.a11y_report))
        add("a11y_violations", ratchet.a11y_count(reports), LOWER, f"axe, {len(reports)} scans")
        add("a11y_minor_moderate", ratchet.a11y_count(reports, ("minor", "moderate")), LOWER, "axe (info only)")
    if args.npm_audit:
        for severity, count in npm_audit_counts(Path(args.npm_audit)).items():
            add(f"npm_audit_dev_{severity}", count, LOWER, "npm audit incl. dev")
    if args.pip_audit:
        add("pip_audit_vulnerabilities", pip_audit_count(Path(args.pip_audit)), LOWER, "pip-audit")
    if args.bandit_json:
        counts = bandit_counts(Path(args.bandit_json))
        add("bandit_findings", counts["total"], LOWER, "bandit (all severities)")
        add("bandit_high", counts["high"], LOWER, "bandit (HIGH)")
    if args.trivy_json:
        total = sum(trivy_count(Path(f)) for f in args.trivy_json)
        add("trivy_vulnerabilities", total, LOWER, f"trivy HIGH/CRITICAL fixable, {len(args.trivy_json)} images")
    if args.job_times:
        for job, (seconds, runs) in job_times(Path(args.job_times)).items():
            add(f"ci_seconds: {job}", seconds, LOWER, f"tests.yml on dev, median of {runs}")
    for name, entry in metrics.items():
        if name in baseline:
            entry["baseline"] = baseline[name]["value"]
    return metrics


def add_deltas(metrics: dict[str, dict], previous: dict | None) -> None:
    """Attach ``previous`` and ``delta`` (and a better/worse trend) per metric."""
    prev_metrics = (previous or {}).get("metrics", {})
    for name, entry in metrics.items():
        prev = prev_metrics.get(name, {}).get("value")
        if not isinstance(prev, (int, float)):
            continue
        delta = round(entry["value"] - prev, 2)
        entry["previous"], entry["delta"] = prev, delta
        better = delta < 0 if entry["direction"] == LOWER else delta > 0
        entry["trend"] = "same" if delta == 0 else "better" if better else "worse"


def fmt(value) -> str:
    return "n/a" if value is None else str(value)


def render_markdown(report: dict) -> str:
    """Markdown summary of a report dict."""
    lines = [f"## Weekly trend report ({report['generated_at']})", "",
             f"Commit `{report['commit']}`.", "",
             "| Metric | Value | Previous | Delta | Trend | Baseline | Source |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, e in sorted(report["metrics"].items()):
        lines.append(f"| `{name}` ({e['direction']} is better) | {e['value']} | {fmt(e.get('previous'))} | "
                     f"{fmt(e.get('delta'))} | {e.get('trend', 'n/a')} | {fmt(e.get('baseline'))} | {e['source']} |")
    if report["missing"]:
        lines += ["", "Not available this week: " + ", ".join(f"`{m}`" for m in report["missing"]) + "."]
    if report["sources"]:
        lines += ["", "Inputs:", *[f"- {k}: {v}" for k, v in sorted(report["sources"].items())]]
    return "\n".join(lines) + "\n"


def render_a11y(directory: Path) -> str:
    """Markdown table of every violation in an axe report directory."""
    reports = ratchet.load_a11y_reports(directory)
    blocking = ratchet.a11y_count(reports)
    lines = [f"### a11y smoke: {len(reports)} scans, {blocking} serious/critical rule violations", "",
             "| Screen | Theme | Impact | Rule | Nodes |", "| --- | --- | --- | --- | --- |"]
    for r in reports:
        for v in r.get("violations", []):
            lines.append(f"| {r.get('screen')} | {r.get('theme')} | {v.get('impact')} | "
                         f"[{v.get('id')}]({v.get('helpUrl')}) | {v.get('nodes')} |")
    return "\n".join(lines) + "\n"


EXPECTED = {"eslint_json": "frontend eslint warnings", "coverage_xml": "backend coverage",
            "frontend_coverage": "frontend coverage", "a11y_report": "a11y", "npm_audit": "npm audit",
            "pip_audit": "pip-audit", "bandit_json": "bandit", "trivy_json": "trivy",
            "job_times": "CI job times"}


SCANNER_INPUTS = ("npm_audit", "pip_audit", "bandit_json", "trivy_json")


def build_report(args: argparse.Namespace) -> dict:
    skipped = SCANNER_INPUTS if args.without_scanners else ()
    for attr in skipped:
        setattr(args, attr, None)
    metrics = collect(args)
    previous = None
    if args.previous and Path(args.previous).is_file():
        previous = json.loads(Path(args.previous).read_text(encoding="utf-8"))
    add_deltas(metrics, previous)
    return {
        "generated_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "commit": os.environ.get("GITHUB_SHA", "local"),
        "metrics": metrics,
        "missing": [label for attr, label in EXPECTED.items() if attr not in skipped and not getattr(args, attr)],
        "sources": dict(s.split("=", 1) for s in args.source or [] if "=" in s),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--baseline", default=str(ratchet.DEFAULT_BASELINE))
    for flag in ("--eslint-json", "--coverage-xml", "--frontend-coverage", "--a11y-report",
                 "--npm-audit", "--pip-audit", "--bandit-json", "--job-times", "--previous"):
        rep.add_argument(flag)
    rep.add_argument("--trivy-json", action="append", help="trivy JSON image report (repeat per image)")
    rep.add_argument("--without-scanners", action="store_true", help="leave scanner results out of the report")
    rep.add_argument("--source", action="append", help="NAME=TEXT provenance line for the summary")
    rep.add_argument("--out-json", required=True)
    rep.add_argument("--out-md", required=True)
    a11y = sub.add_parser("a11y")
    a11y.add_argument("directory")
    args = parser.parse_args(argv)
    try:
        if args.command == "a11y":
            print(render_a11y(Path(args.directory)), end="")
            return 0
        report = build_report(args)
    except (ratchet.RatchetError, OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    Path(args.out_json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    Path(args.out_md).write_text(render_markdown(report), encoding="utf-8")
    print(render_markdown(report), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
