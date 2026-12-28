import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_make_target_drift as g

ROOT_MAKE = """.PHONY: help build lint
help:
\t@echo "  build   - Build"
\t@echo "  lint    - Lint"
build:
\techo build
lint:
\tcd App/Backend && make lint
"""
BACKEND_MAKE = """.PHONY: help lint lint-docs
help:
\t@echo "  lint       - Lint"
\t@echo "  lint-docs  - Docs"
lint:
\techo lint
lint-docs:
\techo docs
"""
WORKFLOW = """name: x
jobs:
  j:
    steps:
      - name: Lint
        working-directory: App/Backend
        run: |
          export A=1
          make lint-docs
      - name: Build
        run: make build
"""


def makes():
    return {".": g.Makefile(ROOT_MAKE), "App/Backend": g.Makefile(BACKEND_MAKE)}


def calls(text):
    return g.check_calls("w.yml", g.run_lines(text), makes())


class CallTest(unittest.TestCase):
    def test_existing_targets_ok(self):
        self.assertEqual(calls(WORKFLOW), [])

    def test_missing_target_fails(self):
        problems = calls(WORKFLOW.replace("make build", "make deploy-all"))
        self.assertEqual(len(problems), 1)
        self.assertIn("'make deploy-all'", problems[0])

    def test_working_directory_selects_makefile(self):
        # lint-docs exists only in App/Backend, not in the root Makefile
        self.assertEqual(len(calls(WORKFLOW.replace("        working-directory: App/Backend\n", ""))), 1)

    def test_dash_c_and_cd(self):
        ok = "steps:\n  - run: make -C App/Backend lint-docs\n  - run: cd App/Backend && make lint-docs\n"
        self.assertEqual(calls(ok), [])
        bad = "steps:\n  - run: make -C App/Backend build\n"
        self.assertEqual(len(calls(bad)), 1)

    def test_variables_flags_and_multi_targets(self):
        self.assertEqual(calls("steps:\n  - run: make -j4 CI=1 build lint $(EXTRA)\n"), [])
        self.assertEqual(len(calls("steps:\n  - run: make build nope lint\n")), 1)

    def test_prose_and_comments_ignored(self):
        self.assertEqual(calls("steps:\n  - run: |\n      # make nope\n      echo hi\n"), [])

    def test_docs_spans_and_fences(self):
        md = "Run `make lint-docs` or `make ghost`.\n```bash\n$ make build\nmake missing\n```\nplain make sure\n"
        problems = g.check_calls("d.md", g.doc_lines(md), makes())
        self.assertEqual(len(problems), 2)
        self.assertTrue(any("ghost" in p for p in problems) and any("missing" in p for p in problems))

    def test_pattern_rule_and_include(self):
        make = g.Makefile("%.o: %.c\n\tcc\ninclude extra.mk\n", lambda inc: "extra:\n\techo\n")
        self.assertTrue(make.has("foo.o") and make.has("extra") and not make.has("zzz"))


class HelpDriftTest(unittest.TestCase):
    def test_consistent(self):
        self.assertEqual(g.check_help("Makefile", g.Makefile(ROOT_MAKE)), [])

    def test_target_missing_from_help(self):
        text = ROOT_MAKE.replace('\t@echo "  lint    - Lint"\n', "")
        self.assertEqual(len(g.check_help("Makefile", g.Makefile(text))), 1)

    def test_help_lists_ghost(self):
        text = ROOT_MAKE.replace("build:\n", '\t@echo "  ghost   - Nope"\nbuild:\n')
        problems = g.check_help("Makefile", g.Makefile(text))
        self.assertEqual(len(problems), 1)
        self.assertIn("ghost", problems[0])

    def test_not_phony(self):
        text = ROOT_MAKE.replace(".PHONY: help build lint", ".PHONY: help build")
        self.assertIn("not declared in .PHONY", g.check_help("Makefile", g.Makefile(text))[0])

    def test_phony_ghost_and_usage_header(self):
        text = "#   make build  - x\n#   make gone   - y\n" + ROOT_MAKE.replace("lint\nhelp", "lint ghost\nhelp")
        problems = g.check_help("Makefile", g.Makefile(text))
        self.assertTrue(any("usage header" in p and "gone" in p for p in problems))
        self.assertTrue(any(".PHONY names 'ghost'" in p for p in problems))


class DirectToolTest(unittest.TestCase):
    def test_direct_tool_flagged_and_allowlisted(self):
        text = "steps:\n  - run: |\n      echo mypy is fine\n      pip install x && mypy app/\n      python -m ruff check\n      make lint\n"
        self.assertEqual(len(g.check_direct_tools("w.yml", text)), 2)
        self.assertEqual(g.check_direct_tools("tests.yml", "steps:\n  - run: pytest app/\n"), [])


class RepoTest(unittest.TestCase):
    def test_fixture_repo(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "App/Backend").mkdir(parents=True)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".husky").mkdir()
            (root / "Makefile").write_text(ROOT_MAKE)
            (root / "App/Backend/Makefile").write_text(BACKEND_MAKE)
            (root / ".github/workflows/w.yml").write_text(WORKFLOW)
            (root / ".husky/pre-push").write_text("cd App/Backend && make lint\n")
            self.assertEqual(g.check_repo(root), [])
            (root / ".husky/pre-push").write_text("make nope\n")
            self.assertEqual(len(g.check_repo(root)), 1)

    def test_real_repo_is_clean(self):
        self.assertEqual(g.check_repo(Path(__file__).resolve().parents[2]), [])


if __name__ == "__main__":
    unittest.main()
