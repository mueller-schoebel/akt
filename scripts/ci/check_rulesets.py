"""AT-241 guard: branch rulesets are versioned in ``.github/rulesets/*.json``.

Stdlib only. Two modes:

* ``validate`` (offline): every ruleset file parses, has the required fields,
  and every required status check context exists as a job ``name:`` in
  ``.github/workflows/*.yml`` (renaming a job must not silently break a
  ruleset).
* ``diff`` (online, read-only): fetches the live rulesets via ``gh api`` and
  compares the normalized rules, conditions and bypass actors with the files.
  Exit 1 on drift. Never writes anything.

Usage: ``python3 scripts/ci/check_rulesets.py {validate|diff} [ruleset_dir]``
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "name",
    "target",
    "enforcement",
    "conditions",
    "rules",
    "bypass_actors",
)
JOB_NAME_RE = re.compile(r"^\s+name:\s*(?P<name>.+?)\s*$")


def load_rulesets(ruleset_dir: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Return ``{ruleset name: data}`` and the parse problems."""
    rulesets: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    files = sorted(ruleset_dir.glob("*.json"))
    if not files:
        problems.append(f"{ruleset_dir}: no ruleset files found")
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: invalid JSON ({exc})")
            continue
        if not isinstance(data, dict):
            problems.append(f"{path.name}: top level must be an object")
            continue
        missing = [field for field in REQUIRED_FIELDS if field not in data]
        if missing:
            problems.append(f"{path.name}: missing fields {', '.join(missing)}")
            continue
        if data["name"] in rulesets:
            problems.append(f"{path.name}: duplicate ruleset name '{data['name']}'")
        rulesets[data["name"]] = data
    return rulesets, problems


def workflow_job_names(workflow_dir: Path) -> set[str]:
    """Collect every indented ``name:`` value in the workflow files."""
    names: set[str] = set()
    for path in sorted([*workflow_dir.glob("*.yml"), *workflow_dir.glob("*.yaml")]):
        for line in path.read_text(encoding="utf-8").splitlines():
            match = JOB_NAME_RE.match(line)
            if match:
                names.add(match.group("name").strip("'\""))
    return names


def required_contexts(ruleset: dict[str, Any]) -> list[str]:
    """Return the required status check contexts of one ruleset."""
    contexts = []
    for rule in ruleset.get("rules", []):
        if rule.get("type") == "required_status_checks":
            for check in rule.get("parameters", {}).get("required_status_checks", []):
                contexts.append(check.get("context", ""))
    return contexts


def validate(ruleset_dir: Path, workflow_dir: Path) -> list[str]:
    """Offline validation of the ruleset files against the workflows."""
    rulesets, problems = load_rulesets(ruleset_dir)
    names = workflow_job_names(workflow_dir)
    for name, data in rulesets.items():
        for context in required_contexts(data):
            if context not in names:
                problems.append(
                    f"{name}: required check '{context}' is no job name in {workflow_dir}"
                )
    return problems


def normalize(ruleset: dict[str, Any]) -> dict[str, Any]:
    """Reduce a ruleset to the fields compared in ``diff`` in a stable order."""
    rules = sorted(
        (
            {"type": r.get("type"), "parameters": r.get("parameters", {})}
            for r in ruleset.get("rules", [])
        ),
        key=lambda r: json.dumps(r, sort_keys=True),
    )
    for rule in rules:
        checks = rule["parameters"].get("required_status_checks")
        if isinstance(checks, list):
            rule["parameters"]["required_status_checks"] = sorted(
                ({"context": c.get("context")} for c in checks),
                key=lambda c: str(c["context"]),
            )
    bypass = sorted(
        (
            {k: b.get(k) for k in ("actor_id", "actor_type", "bypass_mode")}
            for b in ruleset.get("bypass_actors", []) or []
        ),
        key=lambda b: json.dumps(b, sort_keys=True),
    )
    return {
        "target": ruleset.get("target"),
        "enforcement": ruleset.get("enforcement"),
        "conditions": ruleset.get("conditions"),
        "rules": rules,
        "bypass_actors": bypass,
    }


def compare(
    local: dict[str, dict[str, Any]], live: dict[str, dict[str, Any]]
) -> list[str]:
    """Return human-readable differences between local and live rulesets."""
    diffs = []
    for name in sorted(local.keys() - live.keys()):
        diffs.append(f"{name}: in repo but not live")
    for name in sorted(live.keys() - local.keys()):
        diffs.append(f"{name}: live but not in repo")
    for name in sorted(local.keys() & live.keys()):
        want, have = normalize(local[name]), normalize(live[name])
        for key in want:
            if want[key] != have[key]:
                diffs.append(
                    f"{name}.{key}: repo={json.dumps(want[key], sort_keys=True)} live={json.dumps(have[key], sort_keys=True)}"
                )
    return diffs


def gh_api(path: str) -> Any:
    """Run a read-only ``gh api`` GET and return the parsed JSON."""
    result = subprocess.run(
        ["gh", "api", path], capture_output=True, text=True, check=True
    )  # noqa: S603, S607
    return json.loads(result.stdout)


def fetch_live() -> dict[str, dict[str, Any]]:
    """Fetch all live branch rulesets of the current repository."""
    summary = gh_api("repos/{owner}/{repo}/rulesets")
    return {
        item["name"]: gh_api(f"repos/{{owner}}/{{repo}}/rulesets/{item['id']}")
        for item in summary
    }


def main(argv: list[str]) -> int:
    """CLI entry point; exit 1 on problems or drift, 2 on usage errors."""
    if len(argv) < 2 or argv[1] not in ("validate", "diff"):
        print(__doc__)
        return 2
    ruleset_dir = Path(argv[2]) if len(argv) > 2 else Path(".github/rulesets")
    if argv[1] == "validate":
        problems = validate(ruleset_dir, Path(".github/workflows"))
        for problem in problems:
            print(f"::error::{problem}")
        if not problems:
            print(f"Rulesets OK ({ruleset_dir})")
        return 1 if problems else 0
    local, problems = load_rulesets(ruleset_dir)
    if problems:
        print("\n".join(problems))
        return 1
    try:
        live = fetch_live()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"Could not fetch live rulesets: {exc}")
        return 1
    if not live:
        print("No live rulesets found.")
    diffs = compare(local, live)
    for diff in diffs:
        print(f"DRIFT {diff}")
    if not diffs:
        print("No drift: live rulesets match the repo.")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
