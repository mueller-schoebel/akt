import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_reminder as gr


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(cwd)})


class RepoCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        git(self.root, "init", "-q", "-b", "main")
        self.write("README.txt", "x")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def payload(self, **extra):
        return {"cwd": str(self.root), **extra}

    def bash_ok(self, command, **response):
        return self.payload(tool_name="Bash", tool_input={"command": command}, tool_response=response)

    def stop(self):
        return gr.stop(self.payload())


class GateRecognitionTest(unittest.TestCase):
    def test_make_lint_covers_both_code_areas(self):
        self.assertEqual(gr.gate_areas("make lint"), {"backend", "frontend"})

    def test_cd_backend_narrows_scope(self):
        self.assertEqual(gr.gate_areas("cd App/Backend && make lint"), {"backend"})

    def test_frontend_commands(self):
        self.assertEqual(gr.gate_areas("cd App/Frontend && npm run lint && npm run type-check"), {"frontend"})

    def test_docs_and_tooling(self):
        self.assertEqual(gr.gate_areas("npm run lint:docs"), {"docs"})
        self.assertEqual(gr.gate_areas('python3 -m unittest discover -s .claude/hooks -p "*_test.py"'), {"tooling"})

    def test_masked_exit_status_is_ignored(self):
        self.assertEqual(gr.gate_areas("make lint 2>&1 | tail -5"), set())
        self.assertEqual(gr.gate_areas("make lint || true"), set())

    def test_partial_test_runs_are_not_a_gate(self):
        self.assertEqual(gr.gate_areas("pytest app/x_test.py::test_a"), set())
        self.assertEqual(gr.gate_areas("npx vitest run -t foo"), set())

    def test_unrelated_command(self):
        self.assertEqual(gr.gate_areas("git status && ls"), set())


class StopTest(RepoCase):
    def test_no_change_is_quiet(self):
        self.assertIsNone(self.stop())

    def test_changed_code_reminds_with_commands(self):
        self.write("App/Backend/app/a.py", "x = 1")
        result = self.stop()
        self.assertIn("backend", result["systemMessage"])
        self.assertIn("make lint", result["systemMessage"])
        self.assertNotIn("frontend:", result["systemMessage"])

    def test_docs_only_is_quiet(self):
        self.write("Docs/a.md", "# a")
        self.assertIsNone(self.stop())

    def test_docs_listed_next_to_stale_code(self):
        self.write("Docs/a.md", "# a")
        self.write("App/Frontend/src/a.ts", "x")
        text = self.stop()["systemMessage"]
        self.assertIn("frontend:", text)
        self.assertIn("docs:", text)

    def test_green_after_change_is_quiet(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("cd App/Backend && make lint"))
        self.assertIsNone(self.stop())

    def test_stale_after_later_edit(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("make lint"))
        self.write("App/Backend/app/a.py", "x = 2")
        self.assertIn("backend", self.stop()["systemMessage"])

    def test_green_for_other_area_does_not_cover(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("cd App/Frontend && npm run lint"))
        self.assertIsNotNone(self.stop())

    def test_never_fires_twice_for_same_state(self):
        self.write("App/Backend/app/a.py", "x = 1")
        self.assertIsNotNone(self.stop())
        self.assertIsNone(self.stop())
        self.write("App/Backend/app/a.py", "x = 2")
        self.assertIsNotNone(self.stop())

    def test_stop_hook_active_never_loops(self):
        self.write("App/Backend/app/a.py", "x = 1")
        self.assertIsNone(gr.stop(self.payload(stop_hook_active=True)))

    def test_committed_change_keeps_same_fingerprint(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("make lint"))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "c")
        self.assertIsNone(self.stop())

    def test_state_is_in_git_dir(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("make lint"))
        self.assertTrue((self.root / ".git" / gr.STATE_NAME).exists())

    def test_interrupted_run_is_not_recorded(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("make lint", interrupted=True))
        self.assertIsNotNone(self.stop())

    def test_worktree_has_own_state(self):
        self.write("App/Backend/app/a.py", "x = 1")
        gr.record(self.bash_ok("make lint"))
        wt = self.root.parent / (self.root.name + "-wt")
        git(self.root, "worktree", "add", "-q", "-b", "other", str(wt))
        try:
            (wt / "App/Backend/app").mkdir(parents=True)
            (wt / "App/Backend/app/a.py").write_text("x = 1", encoding="utf-8")
            self.assertIsNotNone(gr.stop({"cwd": str(wt)}))
        finally:
            git(self.root, "worktree", "remove", "--force", str(wt))


class RobustnessTest(unittest.TestCase):
    def test_no_git_repo_is_quiet(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(gr.stop({"cwd": tmp}))
            gr.record({"cwd": tmp, "tool_name": "Bash", "tool_input": {"command": "make lint"}})

    def run_main(self, mode, stdin):
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out):
            code = gr.main(["gate_reminder.py", mode])
        return code, out.getvalue()

    def test_invalid_input_exits_zero(self):
        self.assertEqual(self.run_main("stop", "not json"), (0, ""))
        self.assertEqual(self.run_main("stop", "[1]"), (0, ""))

    def test_internal_error_exits_zero_with_stderr(self):
        err = io.StringIO()
        with mock.patch.object(gr, "stop", side_effect=RuntimeError("boom")), mock.patch("sys.stderr", err):
            code, out = self.run_main("stop", "{}")
        self.assertEqual((code, out), (0, ""))
        self.assertIn("boom", err.getvalue())

    def test_main_stop_prints_system_message(self):
        with mock.patch.object(gr, "stop", return_value={"systemMessage": "m"}):
            code, out = self.run_main("stop", "{}")
        self.assertEqual((code, json.loads(out)), (0, {"systemMessage": "m"}))


if __name__ == "__main__":
    unittest.main()
