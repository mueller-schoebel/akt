#!/usr/bin/env python3
"""Validate review principle files under Docs/documentation/strategy/process/review/principles/.

Usage:
    python3 scripts/check_principles.py              # validate, exit 1 on errors
    python3 scripts/check_principles.py --checklist  # print compliance checklist
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = ("observed", "measurable", "checked", "gated")
RANK = {status: index for index, status in enumerate(STATUSES)}
FIELDS = ("Warum besser", "Woran messbar", "Prüfbar durch", "Gate", "Belege")
FIELD_RE = re.compile(r"^\*\*(" + "|".join(FIELDS) + r"):\*\*\s*(.*)$")
EVIDENCE_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} · .+ · .+ · (discovery|compliance)$")
SKIP = {"README.md", "template.md"}
REPO_ROOT = Path(__file__).resolve().parent.parent
PRINCIPLES_DIR = REPO_ROOT / "Docs" / "documentation" / "strategy" / "process" / "review" / "principles"


@dataclass
class Principle:
    path: Path
    slug: str = ""
    status: str = ""
    fields: dict[str, str] = field(default_factory=dict)


def parse(path: Path) -> Principle:
    principle = Principle(path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    body_start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                body_start = index + 1
                break
            key, _, value = lines[index].partition(":")
            if key.strip() == "slug":
                principle.slug = value.strip()
            elif key.strip() == "status":
                principle.status = value.strip()
    current = None
    for line in lines[body_start:]:
        match = FIELD_RE.match(line)
        if match:
            current = match.group(1)
            principle.fields[current] = match.group(2).strip()
        elif current:
            principle.fields[current] = (principle.fields[current] + "\n" + line).strip()
    return principle


def _is_path_like(token: str) -> bool:
    return re.fullmatch(r"\S+", token) is not None and ("/" in token or re.search(r"\.\w+$", token) is not None)


def _referenced_paths_valid(text: str, root: Path) -> bool:
    """True if the text names at least one path in backticks and every named path is an existing file."""
    paths = [t.split("#")[0].strip() for t in re.findall(r"`([^`]+)`", text) if _is_path_like(t)]
    paths = [p for p in paths if p]
    return bool(paths) and all((root / p).is_file() for p in paths)


def validate(principle: Principle, root: Path) -> list[str]:
    name = principle.path.name
    errors: list[str] = []
    if principle.slug != principle.path.stem:
        errors.append(f"{name}: slug '{principle.slug}' does not match filename")
    if principle.status not in RANK:
        errors.append(f"{name}: invalid status '{principle.status}'")
        return errors
    rank = RANK[principle.status]
    fields = principle.fields
    if not fields.get("Warum besser"):
        errors.append(f"{name}: 'Warum besser' is empty")
    evidence = [line.strip() for line in fields.get("Belege", "").splitlines() if line.strip()]
    if not evidence:
        errors.append(f"{name}: 'Belege' needs at least one entry")
    for line in evidence:
        if not EVIDENCE_RE.match(line):
            errors.append(f"{name}: malformed Beleg line: {line!r}")
    if rank >= RANK["measurable"] and not fields.get("Woran messbar"):
        errors.append(f"{name}: status {principle.status} requires 'Woran messbar'")
    if rank >= RANK["checked"] and not _referenced_paths_valid(fields.get("Prüfbar durch", ""), root):
        errors.append(f"{name}: status {principle.status} requires only existing files in 'Prüfbar durch'")
    if rank >= RANK["gated"] and not _referenced_paths_valid(fields.get("Gate", ""), root):
        errors.append(f"{name}: status gated requires only existing files in 'Gate'")
    return errors


def load_all(principles_dir: Path) -> list[Principle]:
    return [parse(p) for p in sorted(principles_dir.glob("*.md")) if p.name not in SKIP]


def check_index(principles: list[Principle], readme: Path) -> list[str]:
    text = readme.read_text(encoding="utf-8") if readme.exists() else ""
    return [f"README.md: missing index entry for '{p.slug}'" for p in principles if f"{p.slug}.md" not in text]


def checklist(principles: list[Principle]) -> str:
    lines = []
    for p in principles:
        if p.status == "gated":
            continue
        warum = p.fields.get("Warum besser", "").splitlines()[0] if p.fields.get("Warum besser") else ""
        lines.append(f"- {p.slug} ({p.status}): {warum}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    principles = load_all(PRINCIPLES_DIR)
    if "--checklist" in argv:
        print(checklist(principles))
        return 0
    errors: list[str] = []
    for principle in principles:
        errors.extend(validate(principle, REPO_ROOT))
    errors.extend(check_index(principles, PRINCIPLES_DIR / "README.md"))
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
