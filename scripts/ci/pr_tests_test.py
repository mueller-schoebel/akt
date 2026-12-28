"""Tests for scripts/ci/pr_tests.py (issue #73). Run: python3 -m unittest scripts/ci/pr_tests_test.py"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pr_tests as pt  # noqa: E402

FEATURES = "App/Backend/app/features"


class SelectTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        self.write("features/tombola/item/domain/models.py", "")
        self.write("features/tombola/item_extra/x.py", "")
        self.write("features/tombola/draw/domain/service.py", "from app.features.tombola.item.domain import models\n")
        self.write("features/tombola/export/x.py", "from app.features.tombola.draw.domain import service\n")
        self.write("features/audit_broker/x_test.py", "import app.features.tombola.item.domain.models\n")
        self.write("core/cli/commands.py", "def f():\n    from app.features.tombola.item.domain import models\n")
        self.write("core/config/factory.py", "from app.features.tombola.item.domain import models\n")

    def write(self, name, text):
        file = self.repo / "App/Backend/app" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def select(self, *files):
        return pt.select(list(files), self.repo)

    def test_feature_runs_itself_and_its_direct_importers(self):
        self.assertEqual(
            self.select(f"{FEATURES}/tombola/item/domain/models.py"),
            pt.Selection(("app/core/cli", "app/features/audit_broker", "app/features/tombola/draw",
                          "app/features/tombola/item")),
        )

    def test_unused_feature_runs_alone(self):
        self.assertEqual(self.select(f"{FEATURES}/tombola/item_extra/x.py").backend, ("app/features/tombola/item_extra",))

    def test_shared_backend_files_run_the_whole_backend(self):
        for path in ("App/Backend/app/core/shared/db/org_engine.py", "App/Backend/migrations/versions/x.py",
                     "App/Backend/app/conftest.py", f"{FEATURES}/tombola/__init__.py", f"{FEATURES}/__init__.py",
                     f"{FEATURES}/tombola/gone/x.py", "App/Backend/requirements.txt",
                     f"{FEATURES}/tombola/$(id)/x.py"):
            with self.subTest(path=path):
                self.assertEqual(self.select(f"{FEATURES}/tombola/item/a.py", path), pt.Selection(("app",)))

    def test_frontend(self):
        screen = "App/Frontend/src/screens/DrawScreen/DrawScreen.tsx"
        self.assertEqual(self.select(screen), pt.Selection(frontend="changed"))
        for path in ("App/Frontend/src/shared/i18n/locales/shared.de.json", "App/Frontend/src/components/X/X.tsx",
                     "App/Frontend/vite.config.ts", "App/Frontend/nginx.conf"):
            with self.subTest(path=path):
                self.assertEqual(self.select(path, screen), pt.Selection(frontend="all"))

    def test_customer_pwa(self):
        self.assertEqual(self.select("App/CustomerPWA/src/main.tsx"), pt.Selection(pwa=True))
        # Its nginx.conf is read by a test in App/Frontend.
        self.assertEqual(self.select("App/CustomerPWA/nginx.conf"), pt.EVERYTHING)

    def test_docs_and_scripts_run_nothing_except_the_pii_inventory(self):
        self.assertEqual(self.select("Docs/index.md", "README.md", ".claude/skills/x/SKILL.md", "scripts/agent_run.py",
                                     "scripts/workflow/workflow.py", "App/scripts/deploy/deploy.sh"), pt.Selection())
        self.assertEqual(self.select(f"{pt.PII_INVENTORY}README.md").backend, ("app/core/anonymize",))

    def test_files_without_a_rule_run_everything(self):
        for path in ("package-lock.json", ".github/workflows/tests.yml", "scripts/ci/ci_scope.py", "Makefile",
                     "App/Caddyfile", "new/README.md"):
            with self.subTest(path=path):
                self.assertEqual(self.select("README.md", path), pt.EVERYTHING)


class RepositoryTest(unittest.TestCase):
    def test_groups_hold_modules_and_nothing_else_does(self):
        """A new grouping folder in app/features must be added to FEATURE_GROUPS."""
        features = pt.REPO / FEATURES
        layers = {"api", "domain"}
        for folder in features.iterdir():
            if folder.is_dir() and folder.name != "__pycache__":
                has_layer = any((folder / layer).is_dir() for layer in layers)
                self.assertEqual(has_layer, folder.name not in pt.FEATURE_GROUPS, folder.name)


if __name__ == "__main__":
    unittest.main()
