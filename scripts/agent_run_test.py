"""Tests for scripts/agent_run.py (AT-320)."""
import io
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_run  # noqa: E402


def py(code: str) -> list[str]:
    return [sys.executable, "-c", code]


class AgentRunTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.log_dir = Path(self._tmp.name)
        self.out = io.StringIO()
        patcher = unittest.mock.patch.dict(os.environ, {"AGENT_LOG_DIR": str(self.log_dir)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_it(self, steps, **kw):
        code = agent_run.run_target("t", steps, log_dir=self.log_dir, out=self.out, **kw)
        return code, self.out.getvalue()

    def test_success_prints_one_line_per_step_and_hides_output(self):
        code, text = self.run_it([("a", py("print('noisy')")), ("b", py("pass"))])
        self.assertEqual(code, 0)
        self.assertNotIn("noisy", text)
        self.assertRegex(text, r"ok   a \(\d+\.\ds\)\nok   b \(\d+\.\ds\)\nPASS t \(2 step")

    def test_failure_stops_and_passes_exit_code_through(self):
        code, text = self.run_it([("bad", py("import sys; print('boom'); sys.exit(3)")),
                                  ("never", py("print('ran')"))])
        self.assertEqual(code, 3)
        self.assertIn("FAIL bad (exit 3", text)
        self.assertIn("boom", text)
        self.assertNotIn("never", text)

    def test_failure_prints_only_head_and_tail(self):
        code, text = self.run_it([("bad", py("import sys\nfor i in range(100): print('line', i)\nsys.exit(1)"))],
                                 head=2, tail=3)
        self.assertEqual(code, 1)
        self.assertIn("line 0", text)
        self.assertIn("line 99", text)
        self.assertNotIn("line 50", text)
        self.assertIn("95 lines omitted", text)

    def test_log_file_has_full_output_and_path_printed(self):
        _, text = self.run_it([("bad", py("import sys\nfor i in range(100): print('line', i)\nsys.exit(1)"))])
        logs = list(self.log_dir.glob("*-t.log"))
        self.assertEqual(len(logs), 1)
        self.assertIn("line 50", logs[0].read_text())
        self.assertIn(f"log: {logs[0]}", text)

    def test_clean_lines_strips_ansi_dedupes_and_truncates(self):
        lines = agent_run.clean_lines("\x1b[31mred\x1b[0m\nsame\nsame\nsame\n\nx" + "y" * 500 + "\nprog 1%\rprog 99%")
        self.assertEqual(lines[0], "red")
        self.assertEqual(lines[1], "same  (x3)")
        self.assertTrue(lines[2].endswith("...") and len(lines[2]) == 200)
        self.assertEqual(lines[3], "prog 99%")

    def test_timeout_kills_step_and_returns_124(self):
        code, text = self.run_it([("slow", py("import time; time.sleep(30)"))], timeout=0.5)
        self.assertEqual(code, agent_run.TIMEOUT_EXIT)
        self.assertIn("FAIL slow (timeout", text)

    def test_missing_executable_fails_visibly(self):
        code, text = self.run_it([("x", ["definitely-not-a-command-xyz"])])
        self.assertEqual(code, 127)
        self.assertIn("FAIL x", text)

    def test_main_custom_propagates_exit_code(self):
        self.assertEqual(agent_run.main(["custom", "--", sys.executable, "-c", "raise SystemExit(7)"]), 7)

    def test_targets_only_reference_existing_commands(self):
        for steps in agent_run.TARGETS.values():
            for _, cmd in steps:
                self.assertIn(cmd[0], {"make", "npm", sys.executable})


class ToolchainEnvTest(unittest.TestCase):
    def test_prefixes_node_major_from_nvmrc_and_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            nvm = Path(tmp) / "nvm"
            (nvm / "versions/node/v22.1.0/bin").mkdir(parents=True)
            (nvm / "versions/node/v22.23.2/bin").mkdir(parents=True)
            (nvm / "versions/node/v25.8.2/bin").mkdir(parents=True)
            venv = Path(tmp) / "repo/App/Backend/venv/bin"
            venv.mkdir(parents=True)
            with unittest.mock.patch.object(agent_run, "REPO_ROOT", Path(tmp) / "repo"):
                (Path(tmp) / "repo/.nvmrc").write_text("22\n", encoding="utf-8")
                env = agent_run.toolchain_env({"PATH": "/usr/bin", "NVM_DIR": str(nvm)})
        parts = env["PATH"].split(os.pathsep)
        self.assertEqual(parts[0], str(nvm / "versions/node/v22.23.2/bin"))
        self.assertEqual(parts[1], str(venv))
        self.assertEqual(parts[-1], "/usr/bin")

    def test_without_nvmrc_or_venv_path_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(agent_run, "REPO_ROOT", Path(tmp)), \
                    unittest.mock.patch.object(agent_run, "_main_checkout", return_value=None):
                env = agent_run.toolchain_env({"PATH": "/usr/bin"})
        self.assertEqual(env["PATH"], "/usr/bin")


if __name__ == "__main__":
    unittest.main()
