#!/usr/bin/env python3
"""Development-only dependencies must never reach a server (issue #179). Stdlib only.

``static``
    The production sets: ``requirements.txt`` and what ``dependencies`` of each shipped npm
    workspace pull in, plus CSS, fonts and other assets imported from packages.
``image <service>`` (file list of the image on stdin)
    What is installed in a built image.
``bundle <service> <html dir> <maps dir>``
    Which npm packages are in the JavaScript of a static image. ``maps dir`` is a rebuild of the
    same bundle with source maps; every shipped script must be identical to it.

``image`` and ``bundle`` are called by ``App/scripts/check_image_neutral.sh``.
Docs: Docs/documentation/ops/devops/docker-setup/operations/image-scanning.md
"""

from __future__ import annotations

import json
import posixpath
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACES = {"frontend": "App/Frontend", "customer-pwa": "App/CustomerPWA"}
# Tools that stay development-only even if somebody moves them to the production declarations.
NPM_TOOLS = re.compile(
    r"^(vite|vitest|eslint|typescript|typescript-eslint|prettier|msw|jsdom|fallow|typedoc|playwright|husky|concurrently"
    r"|semantic-release|markdownlint-cli|markdown-link-check|vite-plugin-.+|eslint-plugin-.+"
    r"|@(types|testing-library|vitest|vitejs|playwright|axe-core|eslint|commitlint|semantic-release|lhci)/.+)$"
)
PYTHON_TOOLS = re.compile(
    r"^(pytest(-.+)?|ruff|flake8|mypy|pyright|pydocstyle|bandit|black|deptry|semgrep|coverage|virtualenv|types-.+)$"
)
# Generated without a source map, no package code: the service worker registration of vite-plugin-pwa,
# the kill switch of App/Frontend/vite-plugins/serviceWorker and the module helpers of the bundler.
GENERATED = re.compile(r"^(registerSW\.js|sw-kill\.js|assets/rolldown-runtime-[\w-]+\.js)$")
BUILD_ROOT = "/app"  # WORKDIR of the build stages
MAPS_DIR = "/tmp/maps"  # --outDir of the rebuild inside the container
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==", re.MULTILINE)
DIST_INFO = re.compile(r"(?:^|/)([^/]+?)(?:-[^/-]+)?\.(?:dist|egg)-info(?:/|$)")
CSS_REF = re.compile(r"@import\s+['\"]([^'\"]+)['\"]|url\(\s*['\"]?([^'\")\s]+)")
JS_REF = re.compile(
    r"\bimport\s+['\"]([^'\"]+)['\"]"
    r"|\bfrom\s+['\"]([^'\"]+\.(?:css|svg|png|jpe?g|gif|webp|ico|woff2?|ttf|otf|json)(?:\?[^'\"]*)?)['\"]"
)
TEST_FILE = re.compile(r"(^|/)(tests?|e2e|__tests__)/|\.(test|spec)\.")


class CheckError(Exception):
    """The check cannot decide, so it must not pass."""


def normalise(name: str) -> str:
    """Return the canonical Python distribution name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(path: Path) -> set[str]:
    """Return the names pinned with ``==`` in a requirements file."""
    found = {normalise(name) for name in PIN.findall(path.read_text(encoding="utf-8"))}
    if not found:
        raise CheckError(f"no pins found in {path}")
    return found


def load_lock(root: Path) -> dict[str, Any]:
    """Return ``packages`` of the npm lockfile."""
    return json.loads((root / "package-lock.json").read_text(encoding="utf-8"))["packages"]


# --- production sets ----------------------------------------------------------------------


def resolve(lock: dict[str, Any], start: str, name: str) -> str | None:
    """Return the lock path that ``name`` resolves to from ``start`` (nearest node_modules wins)."""
    base = start
    while True:
        candidate = f"{base}/node_modules/{name}".lstrip("/")
        if candidate in lock:
            return candidate
        if not base:
            return None
        base = posixpath.dirname(base)


def closure(lock: dict[str, Any], workspace: str) -> set[str]:
    """Return the lock paths of everything the ``dependencies`` of a workspace install."""
    found: set[str] = set()
    todo = [workspace]
    while todo:
        path = todo.pop()
        entry = lock[path]
        optional = {n for n, meta in entry.get("peerDependenciesMeta", {}).items() if meta.get("optional")}
        peers = {n for n in entry.get("peerDependencies", {}) if n not in optional}
        may_miss = peers | set(entry.get("optionalDependencies", {}))
        for name in set(entry.get("dependencies", {})) | may_miss:
            target = resolve(lock, path, name)
            if target is None:
                if name not in may_miss:
                    raise CheckError(f"package-lock.json: {name}, needed by {path}, is missing")
            elif target not in found:
                found.add(target)
                todo.append(target)
    return found


def npm_findings(lock: dict[str, Any], workspace: str) -> list[str]:
    """Return development dependencies in the production set of one workspace."""
    shipped = closure(lock, workspace)
    entry = lock[workspace]
    found = [
        f"{workspace}: devDependency {name} is also installed as a production dependency"
        for name in sorted(entry.get("devDependencies", {}))
        if resolve(lock, workspace, name) in shipped
    ]
    found += [
        f"{workspace}: {name} is a development tool, but listed in dependencies"
        for name in sorted(entry.get("dependencies", {}))
        if NPM_TOOLS.match(name)
    ]
    return found


def python_findings(production: set[str], dev_direct: set[str]) -> list[str]:
    """Return development dependencies in the backend production lock."""
    return [
        f"App/Backend/requirements.txt: {name} is development-only"
        for name in sorted(production)
        if name in dev_direct or PYTHON_TOOLS.match(name)
    ]


def package_of(specifier: str) -> str | None:
    """Return the npm package of an import specifier, None for local files, aliases and URLs."""
    if "node_modules/" in specifier:
        specifier = specifier.rsplit("node_modules/", 1)[1]
    specifier = specifier.removeprefix("~")
    if re.match(r"[./#]|@/|@(shared|screens|components|utils|services)/|[a-z][a-z0-9+.-]*:", specifier):
        return None
    parts = specifier.split("/")
    return "/".join(parts[:2]) if specifier.startswith("@") else parts[0]


def asset_import_findings(src: Path, dependencies: set[str]) -> list[str]:
    """Return CSS and asset imports from undeclared packages: source maps do not show those."""
    found = []
    for path in sorted(src.rglob("*")):
        name = path.relative_to(src).as_posix()
        if path.suffix not in (".css", ".ts", ".tsx") or TEST_FILE.search(name):
            continue
        pattern = CSS_REF if path.suffix == ".css" else JS_REF
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            package = package_of(match.group(1) or match.group(2))
            if package and package not in dependencies:
                found.append(f"{name}: imports {package}, which is not in dependencies")
    return found


def static_findings(root: Path) -> list[str]:
    """Return every finding in the production dependency sets of the repository."""
    backend = root / "App" / "Backend"
    dev_direct = pins(backend / "requirements-dev.in") | pins(backend / "requirements-semgrep.in")
    found = python_findings(pins(backend / "requirements.txt"), dev_direct)
    lock = load_lock(root)
    for workspace in WORKSPACES.values():
        found += npm_findings(lock, workspace)
        dependencies = set(lock[workspace].get("dependencies", {}))
        found += [f"{workspace}/src/{f}" for f in asset_import_findings(root / workspace / "src", dependencies)]
    return found


# --- built images -------------------------------------------------------------------------


def image_file_findings(service: str, files: Iterable[str], production: set[str]) -> list[str]:
    """Return packages in the file list of an image that are not production dependencies."""
    files = list(files)
    found = [f"node_modules is in the image: {f}" for f in files if re.search(r"(^|/)node_modules(/|$)", f)][:5]
    # A package vendored by another one (pip, bleach) belongs to that package.
    names = {normalise(m.group(1)) for f in files if "/_vendor/" not in f and (m := DIST_INFO.search(f))}
    if service == "backend":
        if not names:
            found.append("no Python distribution found, the check did not work")
        names -= production | {"pip"}  # pip is part of the base image
    else:
        found += [f"source map in the image: {f}" for f in files if f.endswith((".js.map", ".css.map"))][:5]
    return found + [f"{name} is installed, but not a production dependency" for name in sorted(names)]


def bundle_findings(lock: dict[str, Any], workspace: str, html: Path, maps: Path, public: Path) -> list[str]:
    """Return npm packages in the shipped scripts that are not production dependencies."""
    shipped = closure(lock, workspace)
    found: list[str] = []
    packages: set[str] = set()
    scripts = sorted(p for p in html.rglob("*") if p.suffix in (".js", ".mjs"))
    if not scripts:
        return ["no JavaScript in the image, the check did not work"]
    for script in scripts:
        name = script.relative_to(html).as_posix()
        rebuilt, source_map = maps / name, maps / f"{name}.map"
        if not rebuilt.is_file() or rebuilt.read_bytes() != script.read_bytes():
            found.append(f"{name} differs from the rebuild, so its content is unknown")
        elif source_map.is_file():
            data = json.loads(source_map.read_text(encoding="utf-8"))
            base = posixpath.join(MAPS_DIR, posixpath.dirname(name), data.get("sourceRoot") or "")
            for source in data["sources"]:
                path = posixpath.normpath(posixpath.join(base, source or ""))
                package = re.match(rf"{BUILD_ROOT}/(.*\bnode_modules/(?:@[^/]+/)?[^/]+)/", path)
                if package:
                    packages.add(package.group(1))
                elif not path.startswith(f"{BUILD_ROOT}/{workspace}/"):
                    found.append(f"{name}: unknown source {source!r}")
        elif not GENERATED.match(name) and not (public / name).is_file():
            found.append(f"{name} has no source map, so its content is unknown")
    if not packages and not found:
        found.append("no npm package in any source map, the check did not work")
    return found + [f"{p} is in the bundle, but not a production dependency" for p in sorted(packages - shipped)]


def main(argv: list[str]) -> int:
    """Run one mode and return the exit code."""
    match argv:
        case ["static"]:
            found = static_findings(REPO_ROOT)
        case ["image", service] if service == "backend" or service in WORKSPACES:
            production = pins(REPO_ROOT / "App" / "Backend" / "requirements.txt")
            found = image_file_findings(service, sys.stdin.read().splitlines(), production)
        case ["bundle", service, html, maps] if service in WORKSPACES:
            workspace = WORKSPACES[service]
            found = bundle_findings(load_lock(REPO_ROOT), workspace, Path(html), Path(maps), REPO_ROOT / workspace / "public")
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    for finding in found:
        print(f"❌ {finding}", file=sys.stderr)
    if not found:
        print(f"✅ {' '.join(argv[:2])}: no development-only dependency.")
    return 1 if found else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except CheckError as error:
        sys.exit(f"❌ {error}")
