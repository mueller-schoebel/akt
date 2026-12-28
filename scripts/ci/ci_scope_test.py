"""Tests for scripts/ci/ci_scope.py (issue #946). Run: python3 -m unittest scripts/ci/ci_scope_test.py"""

import io
import json
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_scope as cs  # noqa: E402

TESTS_YML = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "tests.yml"
BOT = "dependabot[bot]"


def dependabot(files):
    return cs.decide("pull_request", "dev", BOT, files)


class EventTest(unittest.TestCase):
    def test_push_skips(self):
        self.assertEqual(cs.decide("push", "", "", None), cs.SKIP)

    def test_feature_pr_into_dev_is_never_full(self):
        for files, scope in ((None, "pr-backend-frontend-all-pwa"), (["package.json"], "pr-backend-frontend-all-pwa"),
                             (["App/Frontend/src/screens/DrawScreen/DrawScreen.tsx"], "pr-frontend-changed"),
                             (["Docs/index.md"], cs.SKIP), ([], cs.SKIP)):
            with self.subTest(files=files):
                self.assertEqual(cs.decide("pull_request", "dev", "MaxNize", files), scope)
                self.assertEqual(cs.outputs(scope)["run"], "false")

    def test_release_pr_and_dispatch_are_full(self):
        self.assertEqual(cs.decide("pull_request", "main", "MaxNize", None), cs.FULL)
        self.assertEqual(cs.decide("pull_request", "main", BOT, ["package.json"]), cs.FULL)
        self.assertEqual(cs.decide("workflow_dispatch", "", "github-actions[bot]", None), cs.FULL)


class FilesTest(unittest.TestCase):
    def test_manifest_only(self):
        self.assertEqual(dependabot(["package.json", "package-lock.json", "App/Frontend/package.json"]), "npm")
        self.assertEqual(dependabot(["App/CustomerPWA/package.json", "package-lock.json"]), "npm")
        self.assertEqual(dependabot([".github/workflows/tests.yml", ".github/workflows/codeql.yml"]), "github-actions")

    def test_requirements_variants(self):
        for name in ("requirements.txt", "requirements-dev.txt", "requirements-semgrep.txt", "requirements_ci.txt"):
            with self.subTest(name=name):
                self.assertEqual(dependabot([f"App/Backend/{name}"]), "pip")

    def test_lookalikes_are_other_files(self):
        for path in ("App/Backend/requirements/extra.txt", "App/Backend/requirements.in", "requirements.txt",
                     "App/Frontend/package-lock.json", "App/Backend/package.json", ".github/workflows/sub/x.yml",
                     ".github/dependabot.yml", "App/Frontend/src/main.tsx"):
            with self.subTest(path=path):
                self.assertIsNone(cs.ecosystem(path))
                self.assertEqual(dependabot([path]), cs.FULL)

    def test_mixed_ecosystems_are_full(self):
        self.assertEqual(dependabot(["package-lock.json", "App/Backend/requirements.txt"]), cs.FULL)
        self.assertEqual(dependabot(["package.json", ".github/workflows/tests.yml"]), cs.FULL)

    def test_other_file_forces_full(self):
        self.assertEqual(dependabot(["package-lock.json", "App/Frontend/vite.config.ts"]), cs.FULL)

    def test_empty_diff_is_full(self):
        self.assertEqual(dependabot([]), cs.FULL)
        self.assertEqual(dependabot(None), cs.FULL)

    def test_rename_out_of_a_manifest_is_full(self):
        # --no-renames reports a rename as deletion of the old and addition of the new path.
        self.assertEqual(dependabot(["App/Backend/requirements.txt", "App/Backend/reqs.txt"]), cs.FULL)

    def test_deletion_of_a_manifest_keeps_its_scope(self):
        self.assertEqual(dependabot(["App/Backend/requirements-semgrep.txt"]), "pip")


class OutputTest(unittest.TestCase):
    def run_main(self, argv, stdin=b""):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(cs.main(argv, stdin), 0)
        return dict(line.split("=", 1) for line in out.getvalue().splitlines()), err.getvalue()

    def test_outputs_per_scope(self):
        self.assertEqual(cs.outputs(cs.FULL), {"run": "true", "scope": "full", "scoped": "[]", "backend-paths": ""})
        self.assertEqual(cs.outputs(cs.SKIP), {"run": "false", "scope": "skip", "scoped": "[]", "backend-paths": ""})
        npm = cs.outputs("npm")
        self.assertEqual(npm["run"], "false")
        self.assertEqual(json.loads(npm["scoped"]), list(cs.SCOPED_JOBS["npm"]))

    def test_main_reads_nul_separated_diff(self):
        out, _ = self.run_main(["--event", "pull_request", "--base-ref", "dev", "--author", BOT,
                                "--files-from-stdin"], b"package.json\0package-lock.json\0")
        self.assertEqual(out["scope"], "npm")

    def test_file_names_never_start_a_workflow_command(self):
        evil = "x\n::set-output name=run::false\n.txt"
        out, err = self.run_main(["--event", "pull_request", "--base-ref", "dev", "--author", BOT,
                                  "--files-from-stdin"], evil.encode() + b"\0")
        self.assertEqual(out["scope"], cs.FULL)
        self.assertFalse(any(line.startswith("::") for line in err.splitlines()))
        self.assertEqual(len(out), 4)

    def test_feature_pr_passes_the_selected_paths(self):
        argv = ["--event", "pull_request", "--base-ref", "dev", "--author", "MaxNize", "--files-from-stdin"]
        out, _ = self.run_main(argv, b"App/Backend/app/features/tombola/donator_import/api/routes.py\0")
        self.assertEqual(out["scope"], "pr-backend")
        self.assertEqual(json.loads(out["scoped"]), ["pr-backend-tests"])
        self.assertEqual(out["backend-paths"], "app/features/tombola/donator_import")

    def test_release_and_dispatch_runs_never_get_a_selection(self):
        for argv in (["--event", "pull_request", "--base-ref", "main"], ["--event", "workflow_dispatch"]):
            with self.subTest(argv=argv):
                out, _ = self.run_main(argv)
                self.assertEqual(out, {"run": "true", "scope": "full", "scoped": "[]", "backend-paths": ""})

    def test_without_diff(self):
        out, _ = self.run_main(["--event", "push"])
        self.assertEqual(out, {"run": "false", "scope": "skip", "scoped": "[]", "backend-paths": ""})


class WorkflowSyncTest(unittest.TestCase):
    def test_scoped_job_ids_exist_in_tests_yml(self):
        text = TESTS_YML.read_text(encoding="utf-8")
        jobs = set(re.findall(r"^  ([a-z][\w-]*):\s*$", text, re.M))
        for scope, ids in cs.SCOPED_JOBS.items():
            for job in ids:
                with self.subTest(scope=scope, job=job):
                    self.assertIn(job, jobs)
                    self.assertIn(f"contains(fromJSON(needs.gate.outputs.scoped-jobs), '{job}')", text)


if __name__ == "__main__":
    unittest.main()
