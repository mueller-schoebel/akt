"""AT-314 ratchets: measured values may only get better, never worse.

Stdlib only. ``.ratchets/baseline.json`` commits one entry per metric::

    {"metrics": {"<name>": {"value": 97.1, "direction": "higher|lower",
                            "tolerance": 0.2, "source": {"kind": "...", ...}}}}

``check`` measures every metric and fails (exit 1) when it is WORSE than the
baseline (``higher``: below value - tolerance; ``lower``: above value). A BETTER
value passes and prints the ``--update`` suggestion. ``--update`` only ever
writes improvements; worsening needs a reviewed manual edit of the baseline
file (with the reason in the PR). A malformed baseline fails with exit 2.

Source kinds: ``ast-len`` (``file``, ``name``: entries of a module-level
literal), ``regex-count`` (``file``, ``pattern``: matching lines),
``coverage-xml`` (needs ``--coverage-xml FILE``), ``eslint-json`` (needs
``--eslint-json FILE``), ``a11y-report`` (needs ``--a11y-report DIR``: the
AT-304 axe reports, counts serious/critical rule violations per screen/theme;
optional ``reports`` = expected report file count, so a skipped screen cannot
look like an improvement), ``semgrep-json`` (needs ``--semgrep-json FILE``: the
AT-351 ``semgrep --json`` output; counts results whose rule id starts with the
optional ``rule_prefix``; scan errors or zero scanned files are an error, not an
improvement), ``coverage-summary`` (``metric``: one of ``lines``, ``statements``,
``functions``, ``branches``; needs ``--coverage-summary FILE``, the frontend
``coverage-summary.json``), ``fallow-json`` (needs ``--fallow-json FILE``:
``fallow dead-code`` report; barrels and test helpers do not count). The last
six are skipped unless their flag is given.

Usage: ``python3 scripts/ci/ratchet.py check [--baseline F] [--only N ...]
[--update] [--coverage-xml F] [--eslint-json F] [--a11y-report DIR] [--semgrep-json F]
[--coverage-summary F] [--fallow-json F]``
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASELINE = ROOT / ".ratchets" / "baseline.json"
EXTERNAL = {"coverage-xml": "coverage_xml", "eslint-json": "eslint_json", "a11y-report": "a11y_report",
            "semgrep-json": "semgrep_json",
            "coverage-summary": "coverage_summary",
            "fallow-json": "fallow_json"}
A11Y_BLOCKING = ("serious", "critical")
DEAD_CODE_KINDS = ("unused_files", "unused_exports", "unused_types", "unused_enum_members", "unused_class_members")


class RatchetError(Exception):
    """Malformed baseline, source or measurement input."""


def load_baseline(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RatchetError(f"cannot read baseline {path}: {exc}") from exc
    metrics = data.get("metrics") if isinstance(data, dict) else None
    if not isinstance(metrics, dict) or not metrics:
        raise RatchetError(f"{path}: needs a non-empty top-level 'metrics' object")
    for name, entry in metrics.items():
        if not isinstance(entry, dict):
            raise RatchetError(f"{path}: metric '{name}' must be an object")
        value, tol = entry.get("value"), entry.get("tolerance", 0)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RatchetError(f"{path}: metric '{name}' needs a numeric 'value'")
        if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:
            raise RatchetError(f"{path}: metric '{name}' has an invalid 'tolerance'")
        if entry.get("direction") not in ("higher", "lower"):
            raise RatchetError(f"{path}: metric '{name}' direction must be 'higher' or 'lower'")
        if not isinstance(entry.get("source"), dict) or "kind" not in entry["source"]:
            raise RatchetError(f"{path}: metric '{name}' needs a 'source' with a 'kind'")
    return data


def ast_len(file: Path, name: str) -> int:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and t.id == name for t in targets) and node.value is not None:
            return len(ast.literal_eval(node.value))
    raise RatchetError(f"{file}: no module-level literal named {name}")


def coverage_xml(file: Path) -> float:
    rate = ET.parse(file).getroot().get("line-rate")
    if rate is None:
        raise RatchetError(f"{file}: no line-rate attribute on the root element")
    return round(float(rate) * 100, 2)


def coverage_summary(file: Path, src: dict) -> float:
    """Total percent of ``metric`` in a vitest/istanbul ``coverage-summary.json``."""
    pct = json.loads(file.read_text(encoding="utf-8"))["total"][src["metric"]]["pct"]
    if isinstance(pct, bool) or not isinstance(pct, (int, float)):
        raise RatchetError(f"{file}: total.{src['metric']}.pct is not a number: {pct!r}")
    return round(float(pct), 2)


def eslint_json(file: Path) -> int:
    return sum(int(r.get("warningCount", 0)) for r in json.loads(file.read_text(encoding="utf-8")))


def load_a11y_reports(directory: Path) -> list[dict]:
    """Load every ``*.json`` axe report (one per screen/theme) in ``directory``."""
    if not directory.is_dir():
        raise RatchetError(f"{directory}: a11y report directory not found")
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(directory.glob("*.json"))]


def a11y_count(reports: list[dict], impacts=A11Y_BLOCKING) -> int:
    """Number of rule violations with one of ``impacts``, summed over all reports."""
    return sum(1 for r in reports for v in r.get("violations", []) if v.get("impact") in impacts)


def a11y_report(directory: Path, src: dict) -> int:
    reports = load_a11y_reports(directory)
    expected = src.get("reports")
    if expected is not None and len(reports) != expected:
        raise RatchetError(f"{directory}: expected {expected} a11y reports, found {len(reports)} "
                           "(a screen was not scanned, or the baseline 'reports' needs a reviewed edit)")
    return a11y_count(reports)


def semgrep_json(file: Path, src: dict) -> int:
    data = json.loads(file.read_text(encoding="utf-8"))
    if data.get("errors") or not data.get("paths", {}).get("scanned"):
        raise RatchetError(f"{file}: semgrep reported errors or scanned no files: {data.get('errors')}")
    prefix = src.get("rule_prefix", "")
    return sum(1 for r in data.get("results", []) if r["check_id"].rsplit(".", 1)[-1].startswith(prefix))


def dead_code(file: Path) -> int:
    """Unused files, exports, types and members in ``fallow dead-code --format json``.

    Barrels (``index.ts``, AGENTS.md section 6) and test helpers (``src/tests/``) do not count.
    """
    data = json.loads(file.read_text(encoding="utf-8"))
    if data.get("kind") != "dead-code" or not data.get("entry_points", {}).get("total"):
        raise RatchetError(f"{file}: not a fallow dead-code report with entry points")
    return sum(
        1
        for kind in DEAD_CODE_KINDS
        for item in data[kind]
        if Path(item["path"]).name not in ("index.ts", "index.tsx") and not item["path"].startswith("src/tests/")
    )


def measure(src: dict, args: argparse.Namespace):
    """Return the measured value, or None when an external input was not given."""
    kind = src["kind"]
    try:
        if kind in EXTERNAL:
            path = getattr(args, EXTERNAL[kind])
            if path is None:
                return None
            if kind == "a11y-report":
                return a11y_report(Path(path), src)
            if kind == "coverage-summary":
                return coverage_summary(Path(path), src)
            if kind == "fallow-json":
                return dead_code(Path(path))
            if kind == "semgrep-json":
                return semgrep_json(Path(path), src)
            return {"coverage-xml": coverage_xml, "eslint-json": eslint_json}[kind](Path(path))
        if kind == "ast-len":
            return ast_len(ROOT / src["file"], src["name"])
        if kind == "regex-count":
            pattern = re.compile(src["pattern"])
            lines = (ROOT / src["file"]).read_text(encoding="utf-8").splitlines()
            return sum(1 for line in lines if pattern.search(line))
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, ET.ParseError, re.error) as exc:
        raise RatchetError(f"cannot measure source {src}: {exc!r}") from exc
    raise RatchetError(f"unknown source kind '{kind}'")


def classify(entry: dict, value: float) -> str:
    base, tol = entry["value"], entry.get("tolerance", 0)
    if entry["direction"] == "higher":
        return "worse" if value < base - tol else "better" if value > base + tol else "equal"
    return "worse" if value > base + tol else "better" if value < base - tol else "equal"


def run(args: argparse.Namespace) -> int:
    path = Path(args.baseline)
    data = load_baseline(path)
    names = args.only or list(data["metrics"])
    unknown = [n for n in names if n not in data["metrics"]]
    if unknown:
        raise RatchetError(f"unknown metric(s) {unknown}; known: {sorted(data['metrics'])}")
    failed = improved = False
    for name in names:
        entry = data["metrics"][name]
        value = measure(entry["source"], args)
        if value is None:
            print(f"skip   {name}: no input given for source '{entry['source']['kind']}'")
            continue
        state = classify(entry, value)
        line = f"{name}: measured {value}, baseline {entry['value']} ({entry['direction']} is better)"
        if state == "worse":
            failed = True
            print(f"FAIL   {line}\n       Got worse. Fix the regression; do not lower the baseline "
                  f"unless a reviewer agrees (explicit edit of {path.name} + reason in the PR).")
        elif state == "better":
            improved = True
            if args.update:
                entry["value"] = value
                print(f"update {line} -> {value}")
            else:
                print(f"better {line}\n       Lock it in: python3 scripts/ci/ratchet.py check --update ...")
        else:
            print(f"ok     {line}")
    if args.update and improved and not failed:
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["check"])
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--update", action="store_true", help="write improvements only")
    parser.add_argument("--coverage-xml")
    parser.add_argument("--eslint-json")
    parser.add_argument("--a11y-report", help="directory with the AT-304 axe JSON reports")
    parser.add_argument("--semgrep-json", help="AT-351 semgrep --json output")
    parser.add_argument("--coverage-summary", help="frontend coverage-summary.json")
    parser.add_argument("--fallow-json", help="frontend `fallow dead-code --format json` output")
    try:
        return run(parser.parse_args(argv))
    except RatchetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
