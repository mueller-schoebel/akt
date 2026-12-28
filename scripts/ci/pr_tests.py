"""Choose the tests for a feature pull request into ``dev`` from its changed files (issue #73).

Stdlib only; used by ``ci_scope.py``. When a file has no rule, every unit suite runs.

* Backend: a file in ``app/features/<module>/`` runs the tests of that module and of every module
  that names it in an import. Any other file under ``App/Backend`` runs the whole backend suite.
* Frontend: a file in ``src/screens/`` runs ``vitest --changed``, which follows the import graph.
  Any other file under ``App/Frontend`` (shared code, components, types, locales) runs all tests.
* Customer PWA: its own small suite.
* Documentation and repository scripts run nothing, because no unit suite reads them. Exceptions: the
  PII inventory, which a backend test reads, and ``scripts/ci``, which holds this selection.

The weekly full run on ``dev`` and the release pull request catch what this selection misses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = "App/Backend/"
ALL_BACKEND = "app"
# Folders that only group feature modules one level deeper.
FEATURE_GROUPS = ("membership", "tombola")
_GROUP = "|".join(FEATURE_GROUPS)
FEATURE_RE = re.compile(rf"App/Backend/app/features/((?:{_GROUP})/[a-z_]+|(?!(?:{_GROUP})/)[a-z_]+)/.+", re.S)
IMPORT_RE = re.compile(rf"\bapp\.features\.((?:{_GROUP})\.[a-z_]+|[a-z_]+)")
PII_INVENTORY = "Docs/documentation/ops/security/pii-inventory/"
# scripts/ci is left out: it holds this selection.
NO_TESTS_RE = re.compile(r"(Docs|\.agents|\.claude|App/scripts|scripts/(?!ci/)[^/]+)(/.+)?|[^/]+\.md", re.S)
# The app factory names every feature and every test boots it through the ``app`` fixture.
NOT_AN_IMPORTER = "app/core/config"


@dataclass(frozen=True)
class Selection:
    """Tests of one pull request."""

    backend: tuple[str, ...] = ()  # pytest paths below App/Backend
    frontend: str = ""  # "", "changed" or "all"
    pwa: bool = False


EVERYTHING = Selection((ALL_BACKEND,), "all", True)


def test_path(file: Path, backend: Path) -> str | None:
    """The test folder a backend source file belongs to, e.g. ``app/features/tombola/item``."""
    parts = file.relative_to(backend).parts[:-1]
    if parts[:2] == ("app", "features"):
        depth = 4 if len(parts) > 2 and parts[2] in FEATURE_GROUPS else 3
    elif parts[:2] == ("app", "core"):
        depth = 3
    else:
        return None
    return "/".join(parts[:depth]) if len(parts) >= depth else None


def importers(module: str, backend: Path) -> set[str]:
    """Test folders with a file that imports the feature module, without the app factory."""
    found = set()
    for file in (backend / "app").rglob("*.py"):
        path = test_path(file, backend)
        if path is None or path == NOT_AN_IMPORTER:
            continue
        names = {m.replace(".", "/") for m in IMPORT_RE.findall(file.read_text(encoding="utf-8"))}
        if module in names:
            found.add(path)
    return found


def select(files: list[str], repo: Path = REPO) -> Selection:
    """Tests for the changed files."""
    backend: set[str] = set()
    frontend, pwa = "", False
    for f in files:
        feature = FEATURE_RE.fullmatch(f)
        if feature and (repo / BACKEND / "app/features" / feature[1]).is_dir():
            backend |= {f"app/features/{feature[1]}"} | importers(feature[1], repo / BACKEND)
        elif f.startswith(BACKEND):
            backend.add(ALL_BACKEND)
        elif f.startswith("App/Frontend/src/screens/"):
            frontend = frontend or "changed"
        elif f.startswith("App/Frontend/"):
            frontend = "all"
        elif f.startswith("App/CustomerPWA/src/"):
            pwa = True
        elif f.startswith(PII_INVENTORY):
            backend.add("app/core/anonymize")
        elif not NO_TESTS_RE.fullmatch(f):
            return EVERYTHING
    if ALL_BACKEND in backend:
        backend = {ALL_BACKEND}
    return Selection(tuple(sorted(backend)), frontend, pwa)
