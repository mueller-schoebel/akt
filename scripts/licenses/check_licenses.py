#!/usr/bin/env python3
"""Dependency licence gate (#1154): checks third-party packages against an allowlist.

Stdlib only. The package data comes from the CI tools, which run only in CI and locally
when you want the same result:

* Python: ``pip-licenses --format=json`` (run in the backend venv)
* npm:    ``npx license-checker-rseidelsohn@4.4.2 --start . --json --out <file>``

Verdicts per package: ``allowed`` (ok), ``conditional`` (warning, e.g. MPL-2.0),
``unknown`` or ``denied`` (GPL/AGPL/LGPL) -> error, exit 1. Expressions with ``OR``
pick the most favourable branch; ``AND``, ``;`` (several metadata sources) and lists
require every part to pass. Exceptions live in ``license_policy.json``, are per package
(never per licence class) and need a reason and a review date;
never add one just to turn a red gate green, report the finding instead.

Usage::

    python3 scripts/licenses/check_licenses.py --python pip-licenses.json --npm license-checker.json
    python3 scripts/licenses/check_licenses.py --npm license-checker.json --summary "$GITHUB_STEP_SUMMARY"

Exit codes: 0 no errors, 1 at least one error finding, 2 bad input or policy.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_POLICY = Path(__file__).resolve().parent / "license_policy.json"
DENIED_RE = re.compile(
    r"(?:^|[^A-Za-z])(?:A|L)?GPL|General Public License", re.IGNORECASE
)
RANK = {"allowed": 0, "conditional": 1, "unknown": 2, "denied": 3}
REVIEWED_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class PolicyError(ValueError):
    """The policy file is malformed; the gate cannot run."""


@dataclass(frozen=True)
class Package:
    ecosystem: str
    name: str
    version: str
    license: str


@dataclass
class Policy:
    allowed: frozenset[str]
    conditional: dict[str, str]
    aliases: dict[str, str]
    own: dict[str, frozenset[str]]
    exceptions: dict[tuple[str, str, str], str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> Policy:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise PolicyError(f"cannot read policy {path}: {error}") from error
        exceptions: dict[tuple[str, str, str], str] = {}
        for entry in raw.get("exceptions", []):
            reason = str(entry.get("reason", "")).strip()
            reviewed = str(entry.get("reviewed", "")).strip()
            key = (
                entry.get("ecosystem", ""),
                entry.get("name", ""),
                entry.get("license", ""),
            )
            if not all(key) or not reason:
                raise PolicyError(
                    f"exception needs ecosystem, name, license and a reason: {entry}"
                )
            if not REVIEWED_RE.fullmatch(reviewed):
                raise PolicyError(
                    f"exception needs a review date (YYYY-MM-DD): {entry}"
                )
            exceptions[key] = reason
        return cls(
            allowed=frozenset(raw["allowed"]),
            conditional=dict(raw["conditional"]),
            aliases=dict(raw["aliases"]),
            own={eco: frozenset(names) for eco, names in raw["own_packages"].items()},
            exceptions=exceptions,
        )


def load_python(path: Path) -> list[Package]:
    """Parse ``pip-licenses --format=json`` output."""
    return [
        Package(
            "python",
            item["Name"],
            item.get("Version", ""),
            item.get("License", "UNKNOWN"),
        )
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]


def load_npm(path: Path) -> list[Package]:
    """Parse ``license-checker-rseidelsohn --json`` output (keys are ``name@version``)."""
    packages = []
    for key, info in json.loads(path.read_text(encoding="utf-8")).items():
        name, _, version = key.rpartition("@")
        licenses: Any = info.get("licenses", "UNKNOWN")
        # A list means several licence fields: all of them apply, like ';'.
        text = "; ".join(licenses) if isinstance(licenses, list) else str(licenses)
        packages.append(Package("npm", name, version, text))
    return packages


def _splitter(policy: Policy) -> re.Pattern[str]:
    """Split on operators, but keep known licence phrases that contain parentheses whole."""
    phrases = sorted((k for k in policy.aliases if "(" in k), key=len, reverse=True)
    alternatives = [re.escape(phrase) for phrase in phrases] + [
        r"\(",
        r"\)",
        ";",
        r"\bAND\b",
        r"\bOR\b",
    ]
    return re.compile("(" + "|".join(alternatives) + ")")


def _leaf(term: str, policy: Policy) -> str:
    if DENIED_RE.search(term):
        return "denied"
    spdx = policy.aliases.get(term)
    if spdx is None:
        return "unknown"
    if DENIED_RE.search(spdx):
        return "denied"
    if spdx in policy.allowed:
        return "allowed"
    if spdx in policy.conditional:
        return "conditional"
    return "unknown"


def evaluate(text: str, policy: Policy) -> str:
    """Return the verdict for a licence expression as reported by a tool."""
    tokens = [t.strip() for t in _splitter(policy).split(text)]
    tokens = [t for t in tokens if t]
    if not tokens:
        return "unknown"

    def parse_or(pos: int) -> tuple[str, int]:
        verdict, pos = parse_and(pos)
        while pos < len(tokens) and tokens[pos] == "OR":
            other, pos = parse_and(pos + 1)
            verdict = min(verdict, other, key=RANK.__getitem__)
        return verdict, pos

    def parse_and(pos: int) -> tuple[str, int]:
        verdict, pos = parse_atom(pos)
        while pos < len(tokens) and tokens[pos] in ("AND", ";"):
            other, pos = parse_atom(pos + 1)
            verdict = max(verdict, other, key=RANK.__getitem__)
        return verdict, pos

    def parse_atom(pos: int) -> tuple[str, int]:
        if pos >= len(tokens):
            return "unknown", pos
        if tokens[pos] == "(":
            verdict, pos = parse_or(pos + 1)
            if pos < len(tokens) and tokens[pos] == ")":
                return verdict, pos + 1
            return "unknown", pos
        if tokens[pos] in (")", "OR", "AND", ";"):
            return "unknown", pos + 1
        return _leaf(tokens[pos], policy), pos + 1

    verdict, end = parse_or(0)
    return verdict if end == len(tokens) else "unknown"


def check(packages: list[Package], policy: Policy) -> list[tuple[Package, str, str]]:
    """Return findings as (package, level, message); level is ``error`` or ``warning``."""
    findings: list[tuple[Package, str, str]] = []
    for pkg in packages:
        if pkg.name in policy.own.get(pkg.ecosystem, frozenset()):
            continue
        reason = policy.exceptions.get((pkg.ecosystem, pkg.name, pkg.license))
        if reason is not None:
            findings.append((pkg, "warning", f"exception applied: {reason}"))
            continue
        verdict = evaluate(pkg.license, policy)
        if verdict == "allowed":
            continue
        if verdict == "conditional":
            findings.append((pkg, "warning", _conditional_note(pkg.license, policy)))
            continue
        findings.append((pkg, "error", f"licence {verdict}: '{pkg.license}'"))
    return findings


def _conditional_note(text: str, policy: Policy) -> str:
    """Explain a conditional verdict with the policy reasons of the licences involved."""
    ids = {policy.aliases.get(term.strip()) for term in _splitter(policy).split(text)}
    reasons = [
        policy.conditional[spdx]
        for spdx in sorted(i for i in ids if i in policy.conditional)
    ]
    return " / ".join(reasons) or f"conditional licence: '{text}'"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--python", type=Path, help="pip-licenses JSON output")
    parser.add_argument(
        "--npm", type=Path, help="license-checker-rseidelsohn JSON output"
    )
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument(
        "--summary",
        type=Path,
        help="append a Markdown summary (e.g. $GITHUB_STEP_SUMMARY)",
    )
    args = parser.parse_args(argv)
    if not args.python and not args.npm:
        parser.error("give --python and/or --npm")
    try:
        policy = Policy.load(args.policy)
        packages: list[Package] = []
        if args.python:
            packages += load_python(args.python)
        if args.npm:
            packages += load_npm(args.npm)
    except (
        PolicyError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    findings = check(packages, policy)
    errors = [f for f in findings if f[1] == "error"]
    for pkg, level, message in sorted(
        findings, key=lambda f: (f[1], f[0].ecosystem, f[0].name)
    ):
        print(
            f"{level.upper():7} {pkg.ecosystem:6} {pkg.name}@{pkg.version}: {message}"
        )
    counts = {
        eco: sum(1 for p in packages if p.ecosystem == eco) for eco in ("python", "npm")
    }
    print(
        f"Checked {counts['python']} Python and {counts['npm']} npm packages: "
        f"{len(errors)} error(s), {len(findings) - len(errors)} warning(s)."
    )
    if args.summary:
        with args.summary.open("a", encoding="utf-8") as handle:
            handle.write("### Dependency licence gate\n\n")
            handle.write(
                f"{len(errors)} error(s), {len(findings) - len(errors)} warning(s).\n\n"
            )
            for pkg, level, message in findings:
                handle.write(
                    f"- {level}: `{pkg.ecosystem}` `{pkg.name}@{pkg.version}`: {message}\n"
                )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
