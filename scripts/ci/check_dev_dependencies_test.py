"""Tests for check_dev_dependencies.py (issue #179): every rule fails on a planted case.

Run with ``python3 -m unittest scripts/ci/check_dev_dependencies_test.py``.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_dev_dependencies as cdd

FRONTEND = "App/Frontend"


def lock(**extra: dict) -> dict:
    """Return a small workspace lock: Frontend ships react, the PWA ships other."""
    packages = {
        "": {"devDependencies": {"react": "1"}},  # a root dev declaration does not make react dev-only
        FRONTEND: {"dependencies": {"react": "1"}, "devDependencies": {"msw": "1"}},
        "App/CustomerPWA": {"dependencies": {"other": "1"}, "devDependencies": {}},
        "node_modules/react": {"dependencies": {"scheduler": "1"}},
        "node_modules/react/node_modules/scheduler": {},
        "node_modules/scheduler": {"dev": True},
        "node_modules/msw": {"dev": True, "dependencies": {"scheduler": "1"}},
        "node_modules/other": {},
    }
    packages.update(extra)
    return packages


class ClosureTest(unittest.TestCase):
    def test_follows_the_nearest_copy(self):
        self.assertEqual(
            {"node_modules/react", "node_modules/react/node_modules/scheduler"}, cdd.closure(lock(), FRONTEND)
        )

    def test_optional_peers_are_not_followed(self):
        react = {"peerDependencies": {"msw": "1"}, "peerDependenciesMeta": {"msw": {"optional": True}}}
        self.assertEqual({"node_modules/react"}, cdd.closure(lock(**{"node_modules/react": react}), FRONTEND))

    def test_a_missing_dependency_is_an_error(self):
        with self.assertRaises(cdd.CheckError):
            cdd.closure(lock(**{"node_modules/react": {"dependencies": {"gone": "1"}}}), FRONTEND)


class NpmSetTest(unittest.TestCase):
    def test_clean(self):
        self.assertEqual([], cdd.npm_findings(lock(), FRONTEND))

    def test_dev_dependency_pulled_in_by_a_production_package(self):
        found = cdd.npm_findings(lock(**{"node_modules/react": {"dependencies": {"msw": "1"}}}), FRONTEND)
        self.assertEqual(1, len(found))
        self.assertIn("msw", found[0])

    def test_tool_moved_to_dependencies(self):
        for tool in ("vitest", "@testing-library/dom", "eslint-plugin-react"):
            with self.subTest(tool=tool):
                moved = {FRONTEND: {"dependencies": {tool: "1"}}, f"node_modules/{tool}": {}}
                self.assertIn(tool, "".join(cdd.npm_findings(lock(**moved), FRONTEND)))


class PythonSetTest(unittest.TestCase):
    def test_clean(self):
        self.assertEqual([], cdd.python_findings({"flask", "click"}, {"ruff"}))

    def test_direct_dev_pin_and_moved_tool(self):
        found = "".join(cdd.python_findings({"flask", "types-qrcode", "pytest-cov"}, {"types-qrcode"}))
        self.assertIn("types-qrcode", found)
        self.assertIn("pytest-cov", found)


class SourceImportTest(unittest.TestCase):
    def findings(self, name: str, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            return cdd.asset_import_findings(Path(tmp), {"@fontsource/inter"})

    def test_planted_imports_fail(self):
        for name, text in (
            ("a.css", "@import '@fontsource/lora/latin.css';"),
            ("a.css", "@import url(lora/x.css);"),
            ("a.css", "src: url('../../../node_modules/lora/x.woff2');"),
            ("a.tsx", "import 'lora/x.css'"),
            ("a.ts", "import icon from 'lora/x.svg?url'"),
        ):
            with self.subTest(text=text):
                self.assertIn("lora", "".join(self.findings(name, text)))

    def test_production_local_and_test_imports_pass(self):
        for name, text in (
            ("a.css", "@import '@fontsource/inter/latin.css'; a { b: url(./x.png) url(data:x) url(#y) url(/z.svg) }"),
            ("a.tsx", "import './index.css'\nimport logo from '@/logo.svg'\nimport { x } from 'lora'"),
            ("tests/setup.ts", "import '@testing-library/jest-dom'"),
            ("a.test.tsx", "import 'lora/x.css'"),
        ):
            with self.subTest(text=text):
                self.assertEqual([], self.findings(name, text))


class ImageFilesTest(unittest.TestCase):
    SITE = "usr/local/lib/python3.13/site-packages/"

    def backend(self, *names: str) -> list[str]:
        return cdd.image_file_findings("backend", [self.SITE + n for n in names], {"flask-migrate"})

    def test_backend_clean(self):
        self.assertEqual(
            [],
            self.backend("Flask_Migrate-4.1.0.dist-info/METADATA", "pip-26.3.dist-info/", "bleach/_vendor/html5lib-1.1.dist-info/"),
        )

    def test_backend_planted(self):
        self.assertIn("pytest", "".join(self.backend("Flask_Migrate-4.1.0.dist-info/", "pytest-9.2.0.dist-info/METADATA")))
        self.assertIn("ruff", "".join(self.backend("Flask_Migrate-4.1.0.dist-info/", "ruff.egg-info/")))

    def test_backend_without_any_distribution_is_an_error(self):
        self.assertTrue(self.backend("flask/app.py"))

    def test_node_modules_and_source_maps(self):
        self.assertEqual([], cdd.image_file_findings("frontend", ["usr/share/nginx/html/index.html"], set()))
        for path in ("app/node_modules/vite/package.json", "usr/share/nginx/html/a.js.map"):
            with self.subTest(path=path):
                self.assertTrue(cdd.image_file_findings("frontend", [path], set()))


class BundleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("html/assets", "maps/assets", "public"):
            (self.root / name).mkdir(parents=True)
        self.write("html/assets/a.js", "x")
        self.write("maps/assets/a.js", "x")
        self.sources("../../../app/node_modules/react/index.js", "../../../app/App/Frontend/src/main.tsx")

    def write(self, name: str, text: str) -> None:
        (self.root / name).write_text(text, encoding="utf-8")

    def sources(self, *sources: str | None) -> None:
        self.write("maps/assets/a.js.map", json.dumps({"sources": sources}))

    def findings(self) -> str:
        r = self.root
        return "\n".join(cdd.bundle_findings(lock(), FRONTEND, r / "html", r / "maps", r / "public"))

    def test_clean(self):
        self.write("html/theme.js", "p")
        self.write("maps/theme.js", "p")
        self.write("public/theme.js", "p")
        self.assertEqual("", self.findings())

    def test_dev_package_in_the_bundle(self):
        self.sources("../../../app/node_modules/react/index.js", "../../../app/node_modules/msw/index.js")
        self.assertIn("node_modules/msw", self.findings())

    def test_dev_copy_of_a_production_package_name(self):
        self.sources("../../../app/node_modules/scheduler/index.js")
        self.assertIn("node_modules/scheduler", self.findings())

    def test_package_of_the_other_workspace(self):
        self.sources("../../../app/node_modules/other/index.js")
        self.assertIn("node_modules/other", self.findings())

    def test_fails_closed(self):
        cases = {
            "differs": lambda: self.write("html/assets/a.js", "changed"),
            "no source map": lambda: (self.root / "maps/assets/a.js.map").unlink(),
            "unknown source": lambda: self.sources(None),
            "no npm package": lambda: self.sources("../../../app/App/Frontend/src/main.tsx"),
            "no JavaScript": lambda: (self.root / "html/assets/a.js").unlink(),
        }
        for expected, plant in cases.items():
            with self.subTest(expected=expected):
                self.setUp()
                plant()
                self.assertIn(expected, self.findings())


class RepositoryTest(unittest.TestCase):
    def test_this_repository_is_clean(self):
        self.assertEqual([], cdd.static_findings(cdd.REPO_ROOT))


if __name__ == "__main__":
    unittest.main()
