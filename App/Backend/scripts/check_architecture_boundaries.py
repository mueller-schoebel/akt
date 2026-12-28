"""Enforce architecture-boundary rules (AT-196), on top of the folder-structure
checks in check_project_structure.py:

- AB-1: a `domain/` module must never import from any feature's `api/` layer
  (api -> domain is the only allowed direction).
- AB-2: nothing outside `app/features/customer_portal/` may import from it —
  it's the Projektpraktikum team's additive surface (see .agents/AGENTS.md's
  Customer PWA boundary); mainline code depending on it would let their
  changes break mainline. A short, explicit KNOWN_EXCEPTIONS list carries
  the pre-existing violations found when this check was introduced, so it's
  gate-worthy against *new* violations without silently blocking the build
  on history it doesn't fix. Each entry there is a real cross-boundary
  dependency to resolve separately, not a rubber stamp.
"""
from __future__ import annotations
import re, sys
from pathlib import Path

SKIP = {"__pycache__", ".mypy_cache", "venv", "build", "dist"}
IGNORE = re.compile(r"STRUCTURE_IGNORE:")
IMPORT_RE = re.compile(r"^\s*from (app\.features\.[\w.]+) import", re.MULTILINE)

# Pre-existing at the time this check was introduced (2026-09-03) — flagged
# for the team to decide whether to invert the dependency or accept it.
# Do not add new entries here; fix the import instead — unless the new file
# is a same-directory split of an already-accepted file for the 200-line
# convention (see cross_org_assignments_routes.py below), which isn't a new
# dependency, just the existing one relocated.
KNOWN_CUSTOMER_PORTAL_EXCEPTIONS = {
    "app/features/membership/customer_account/api/routes.py",
    "app/features/membership/customer_account/api/contact_routes.py",
    "app/features/tombola/draw/domain/notification_trigger_service.py",
    # Split out of routes.py (also in this list) purely to keep both files
    # under the 200-line limit, per its own module docstring — same
    # customer_portal dependency (CrossOrgAssignmentService wraps routes.py's
    # own PortalAssignmentService import), not a new one.
    "app/features/membership/customer_account/api/cross_org_assignments_routes.py",
    # Also split out of routes.py for the same 200-line limit — same
    # pre-existing CrossOrgAssignmentService dependency (list_my_organizations),
    # not a new one.
    "app/features/membership/customer_account/api/organizations_routes.py",
}


def _ignored(p: Path) -> bool:
    try:
        head = p.read_text(errors="ignore").splitlines()[:5]
    except OSError:
        return False
    return any(IGNORE.search(line) for line in head)


def find_violations(root: Path) -> list[str]:
    out: list[str] = []
    features = root / "features"
    if not features.is_dir():
        return out

    for p in features.rglob("*.py"):
        if (
            p.name == "__init__.py"
            or p.name.endswith("_test.py")
            or (SKIP & set(p.relative_to(root).parts))
        ):
            continue
        if _ignored(p):
            continue
        rel = p.relative_to(root)
        rel_str = f"app/{rel}"
        content = p.read_text(errors="ignore")
        imports = IMPORT_RE.findall(content)

        in_domain = "domain" in rel.parts
        for imp in imports:
            if in_domain and re.match(r"app\.features\.[\w.]*?\.api(\.|$)", imp):
                out.append(f"AB-1 {rel_str}: domain module imports from an api layer ({imp})")

        if imp_is_customer_portal := [i for i in imports if i.startswith("app.features.customer_portal")]:
            if "customer_portal" not in rel.parts and rel_str not in KNOWN_CUSTOMER_PORTAL_EXCEPTIONS:
                out.append(
                    f"AB-2 {rel_str}: imports customer_portal ({imp_is_customer_portal[0]}) "
                    "from outside it — see .agents/AGENTS.md Customer PWA boundary"
                )
    return sorted(set(out))


def main() -> int:
    root = Path(__file__).resolve().parent.parent / "app"
    v = find_violations(root)
    if v:
        print("❌ Architecture boundary violations (backend):\n  " + "\n  ".join(v))
        return 1
    print("✅ Backend architecture boundaries OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
