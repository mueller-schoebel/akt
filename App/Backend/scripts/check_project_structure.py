"""Enforce backend project-structure rules (BE-1..3). See
Docs/documentation/specs/platform/structure/2026-08-08-project-structure-design.md.
"""
from __future__ import annotations
import re, sys
from pathlib import Path

SKIP = {"__pycache__", ".mypy_cache", "venv", "build", "dist"}
IGNORE = re.compile(r"STRUCTURE_IGNORE:")


def _ignored(p: Path) -> bool:
    try:
        head = p.read_text(errors="ignore").splitlines()[:5]
    except OSError:
        return False
    return any(IGNORE.search(line) for line in head)


def find_violations(root: Path) -> list[str]:
    out: list[str] = []
    py = [p for p in root.rglob("*.py") if not (SKIP & set(p.relative_to(root).parts))]
    for p in py:
        if _ignored(p):
            continue
        rel = p.relative_to(root)
        if p.name.startswith("test_") and p.name.endswith(".py"):
            out.append(f"BE-1 app/{rel}: rename to <name>_test.py")
    for d in root.rglob("*"):
        if d.is_dir() and d.name in {"tests", "__tests__"} and not (SKIP & set(d.relative_to(root).parts)):
            out.append(f"BE-1 app/{d.relative_to(root)}: no separate tests/ dir (co-locate)")
    features = root / "features"
    if features.is_dir():
        for d in features.rglob("*"):
            if not d.is_dir() or (SKIP & set(d.relative_to(root).parts)):
                continue
            mods = [f for f in d.glob("*.py") if f.name != "__init__.py"]
            if mods and d.name not in {"api", "domain"}:
                # feature-leaf holding modules directly
                if not any(part in {"api", "domain"} for part in d.relative_to(features).parts):
                    for f in mods:
                        if not _ignored(f):
                            out.append(f"BE-2 app/{f.relative_to(root)}: move under api/ or domain/")
    for d in root.rglob("*"):
        if not d.is_dir() or (SKIP & set(d.relative_to(root).parts)):
            continue
        if any(not _ignored(f) for f in d.glob("*.py")) and not (d / "__init__.py").exists():
            out.append(f"BE-3 app/{d.relative_to(root)}: missing __init__.py")
    return sorted(set(out))


def main() -> int:
    root = Path(__file__).resolve().parent.parent / "app"
    v = find_violations(root)
    if v:
        print("❌ Project structure violations (backend):\n  " + "\n  ".join(v))
        return 1
    print("✅ Backend project structure OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
