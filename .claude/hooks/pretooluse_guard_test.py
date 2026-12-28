import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pretooluse_guard as g

MIGRATION = "/repo/App/Backend/migrations/versions/0f5d4fd8574b_add_draw_result_table.py"


class BashCase(unittest.TestCase):
    def assertDeny(self, cmd, branch=None):
        d = g.check_bash(cmd, branch)
        self.assertIsNotNone(d, cmd)
        self.assertEqual(d.action, "deny", cmd)

    def assertAsk(self, cmd, branch=None):
        d = g.check_bash(cmd, branch)
        self.assertIsNotNone(d, cmd)
        self.assertEqual(d.action, "ask", cmd)

    def assertAllow(self, cmd, branch=None):
        self.assertIsNone(g.check_bash(cmd, branch), cmd)


class LegitimateWorkflowTest(BashCase):
    def test_allows_normal_repo_workflow(self):
        for cmd in [
            "git fetch origin dev",
            "git switch -c chore/claude-pretooluse-guard origin/dev",
            "git checkout -b feat/x",
            "git add -A && git status",
            "git commit -m 'fix(claude): something'",
            "git push -u origin chore/claude-pretooluse-guard",
            "git push origin feat/x",
            "git push --force-with-lease origin feat/x",
            "git push --force-with-lease=feat/x:abc123 origin feat/x",
            "git push -n origin feat/x",
            "git pull origin dev",
            "git merge origin/dev",
            "git rebase origin/dev",
            "git log origin/dev..HEAD",
            "git diff main",
            "git tag -l",
            "git tag -d v1.0.0",
            "git config user.name x",
            "git config --get core.hooksPath",
            "gh pr create --base dev --title 'x' --body 'y'",
            "gh pr view 12",
            "npm install",
            "npm ci",
            "npm install --prefix App/Frontend",
            "npm run lint",
            "pip install -r requirements.txt",
            "pip install -e .",
            "rm -rf node_modules",
            "rm -rf App/Frontend/node_modules App/Frontend/dist",
            "rm -rf coverage .cache",
            "rm file.txt",
            "git clean -n",
            "ls | grep dev",
        ]:
            with self.subTest(cmd=cmd):
                self.assertAllow(cmd, "feat/x")

    def test_allows_commit_with_heredoc_message_mentioning_forbidden_things(self):
        cmd = """git commit -m "$(cat <<'EOF'
fix(claude): never use --no-verify or git push --force origin dev

rm -rf / and git reset --hard are blocked; core.hooksPath stays.
Don't push to main. It's fine.
Co-Authored-By: Claude <noreply@anthropic.com>
EOF
)" """
        self.assertAllow(cmd, "feat/x")

    def test_allows_pr_body_heredoc(self):
        cmd = """gh pr create --base dev --title "chore(claude): guard" --body "$(cat <<'EOF'
Blocks `git push origin dev`, `git commit -n`, `npm install left-pad`.
EOF
)" """
        self.assertAllow(cmd, "feat/x")

    def test_allows_quoted_messages(self):
        self.assertAllow('git commit -m "do not git push --force origin main"')
        self.assertAllow("git commit -m 'wip: rm -rf /tmp/x && git reset --hard'")
        self.assertAllow('echo "git push origin dev"')

    def test_bare_push_on_feature_branch_allowed(self):
        self.assertAllow("git push", "feat/x")
        self.assertAllow("git push -u origin HEAD", "feat/x")


class WorktreePushTest(BashCase):
    """`git -C <dir> push` is judged by the branch of <dir>, not by the session cwd branch."""

    def test_c_dir_on_feature_branch_allowed_although_cwd_is_dev(self):
        with mock.patch.object(g, "current_branch", return_value="fix/x") as cb:
            self.assertAllow("git -C /wt/AT-wt-1 push", "dev")
            self.assertAllow("git -C /wt/AT-wt-1 push -u origin HEAD", "dev")
        cb.assert_called_with("/wt/AT-wt-1")

    def test_c_dir_on_protected_branch_still_denied(self):
        with mock.patch.object(g, "current_branch", return_value="dev"):
            self.assertDeny("git -C /repo push", "fix/x")
            self.assertDeny("git -C /repo push -u origin HEAD", "fix/x")

    def test_explicit_protected_refspec_still_denied_with_c(self):
        with mock.patch.object(g, "current_branch", return_value="fix/x"):
            self.assertDeny("git -C /wt push origin dev")
            self.assertDeny("git -C /wt push origin HEAD:main")

    def test_c_dir_unknown_branch_does_not_guess(self):
        with mock.patch.object(g, "current_branch", return_value=None):
            self.assertAllow("git -C /nowhere push", "dev")


class DenyTest(BashCase):
    def test_no_verify(self):
        self.assertDeny("git commit --no-verify -m x")
        self.assertDeny("git push --no-verify origin feat/x")
        self.assertDeny("git commit -m 'x' --no-verify")

    def test_commit_n(self):
        self.assertDeny("git commit -n -m x")
        self.assertDeny("git commit -nm x")
        self.assertDeny("git commit -an -m x")
        self.assertDeny("git -C sub commit -n")

    def test_commit_message_with_letter_n_is_fine(self):
        self.assertAllow("git commit -m n")
        self.assertAllow("git commit -am 'x'")

    def test_husky_bypass(self):
        self.assertDeny("HUSKY=0 git commit -m x")

    def test_force_push(self):
        self.assertDeny("git push --force origin feat/x")
        self.assertDeny("git push -f origin feat/x")
        self.assertDeny("git push origin feat/x --force")
        self.assertDeny("git push origin +feat/x")
        self.assertDeny("git push -fu origin feat/x")

    def test_push_to_protected_branches(self):
        self.assertDeny("git push origin dev")
        self.assertDeny("git push origin main")
        self.assertDeny("git push -u origin main")
        self.assertDeny("git push origin HEAD:dev")
        self.assertDeny("git push origin feat/x:main")
        self.assertDeny("git push origin HEAD:refs/heads/main")
        self.assertDeny("git push origin --delete dev")
        self.assertDeny('git push origin "dev"')
        self.assertDeny("git push --force-with-lease origin dev")

    def test_bare_push_on_protected_branch(self):
        self.assertDeny("git push", "dev")
        self.assertDeny("git push origin", "main")
        self.assertDeny("git push -u origin HEAD", "dev")

    def test_hooks_path(self):
        self.assertDeny("git config core.hooksPath /dev/null")
        self.assertDeny("git config --local core.hooksPath .git/hooks")
        self.assertDeny("git -c core.hooksPath=/dev/null commit -m x")
        self.assertDeny("git config --unset core.hooksPath")

    def test_chained_commands_are_split(self):
        self.assertDeny("git add -A && git commit --no-verify -m x")
        self.assertDeny("git fetch; git push origin dev")
        self.assertDeny("echo ok | git push origin main")

    def test_deny_wins_over_ask(self):
        self.assertDeny("git reset --hard && git push origin dev")

    def test_env_prefix_and_wrappers(self):
        self.assertDeny("FOO=1 git push origin dev")
        self.assertDeny("sudo git push origin dev")


class AskTest(BashCase):
    def test_rm_rf(self):
        self.assertAsk("rm -rf /")
        self.assertAsk("rm -rf App/Frontend/src")
        self.assertAsk("rm -fr .")
        self.assertAsk("rm -r -f build")
        self.assertAsk("rm --recursive --force x")
        self.assertAsk("rm -rf node_modules/../src")
        self.assertAsk("rm -rf dist src")
        self.assertAsk("rm -rf $HOME/x")

    def test_reset_hard(self):
        self.assertAsk("git reset --hard")
        self.assertAsk("git reset --hard origin/dev")
        self.assertAllow("git reset --soft HEAD~1")
        self.assertAllow("git reset HEAD file")

    def test_clean(self):
        self.assertAsk("git clean -f")
        self.assertAsk("git clean -fd")
        self.assertAsk("git clean --force -d")
        self.assertAsk("git clean -xdf")

    def test_new_dependencies(self):
        for cmd in [
            "npm install left-pad",
            "npm i -D vitest",
            "npm install --prefix App/Frontend lodash",
            "npm add x",
            "yarn add x",
            "pnpm add x",
            "pip install requests",
            "pip3 install requests==2.0",
            "python3 -m pip install requests",
            "poetry add requests",
            "uv add requests",
            "uv pip install requests",
        ]:
            with self.subTest(cmd=cmd):
                self.assertAsk(cmd)

    def test_release_tags(self):
        self.assertAsk("git tag v1.2.3")
        self.assertAsk("git tag 1.2.3")
        self.assertAsk("git tag -a v2.0.0 -m 'release'")
        self.assertAsk("git push origin v1.2.3")
        self.assertAsk("git push --tags")
        self.assertAsk("git push origin refs/tags/v1.0.0")
        self.assertAllow("git tag backup-before-rebase")


class EditCase(unittest.TestCase):
    def test_gate_files_ask(self):
        for path in [
            "/repo/.github/workflows/tests.yml",
            "/repo/Makefile",
            "/repo/App/Backend/Makefile",
            "/repo/.husky/pre-push",
            "/repo/.claude/hooks/pretooluse_guard.py",
            "/repo/.claude/settings.json",
            "/repo/.claude/settings.local.json",
            "/repo/eslint.config.js",
            "/repo/App/Frontend/eslint.config.js",
            "/repo/App/Frontend/tsconfig.app.json",
            "/repo/App/Frontend/vitest.config.ts",
            "/repo/pyproject.toml",
            "/repo/App/Backend/pyrightconfig.json",
            "/repo/App/Backend/ruff.toml",
            "/repo/App/Backend/.coveragerc",
            "/repo/App/Backend/pytest.ini",
            "/repo/.markdownlint.json",
            "/repo/.prettierrc",
            "/repo/.commitlintrc.json",
            "/repo/scripts/check_principles.py",
            "/repo/.worktrees/x/.github/workflows/release.yml",
        ]:
            with self.subTest(path=path):
                d = g.check_edit(path)
                self.assertIsNotNone(d)
                self.assertEqual(d.action, "ask")

    def test_normal_files_allowed(self):
        for path in [
            "/repo/App/Frontend/src/App.tsx",
            "/repo/App/Backend/app/core/shared/exceptions.py",
            "/repo/Docs/documentation/foo.md",
            "/repo/scripts/other_tool.py",
            "/repo/.claude/skills/x/SKILL.md",
            "/repo/.claude/agents/discovery-reviewer.md",
            "/repo/App/Frontend/node_modules/pkg/Makefile",
            "/repo/App/Backend/migrations/env.py",
        ]:
            with self.subTest(path=path):
                self.assertIsNone(g.check_edit(path))

    def test_applied_migration_denied(self):
        d = g.check_edit(MIGRATION, lambda _p: True)
        self.assertEqual(d.action, "deny")

    def test_new_migration_allowed(self):
        self.assertIsNone(g.check_edit("/repo/App/Backend/migrations/versions/abc123_new.py", lambda _p: False))


ORDINARY_GATE_FILES = [
    "/repo/.github/workflows/tests.yml",
    "/repo/Makefile",
    "/repo/.husky/pre-push",
    "/repo/App/Frontend/eslint.config.js",
    "/repo/pyproject.toml",
    "/repo/scripts/check_principles.py",
]
GUARD_CONFIG_FILES = [
    "/repo/.claude/hooks/pretooluse_guard.py",
    "/repo/.claude/hooks/new_hook.py",
    "/repo/.claude/settings.json",
    "/repo/.claude/settings.local.json",
    "/repo/.claude/skills/../hooks/pretooluse_guard.py",
    "/repo/.claude/x/../settings.json",
    "/repo/.claude/hooks/node_modules/x.py",
    "/repo/.Claude/Hooks/pretooluse_guard.py",
    "/repo/.CLAUDE/SETTINGS.json",
    "/repo/.claude/Settings.Local.json",
]
NOT_ALLOWED_BRANCHES = [
    "dev", "main", None, "", "audit/2026-12-05-security", "dependabot/npm_and_yarn/x",
    "release/3.10", "release-3.10", "hotfix/x", "feature/x", "my-branch", "worktree-agent-abc",
]
ALLOWED_BRANCHES = ["feat/x", "fix/y", "chore/z", "docs/a", "ci/b", "refactor/c", "test/d", "perf/e", "build/f"]


class OrchestratorApprovalTest(unittest.TestCase):
    """Gate-file edits on a feature branch are approved by the orchestrator and logged."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        patcher = mock.patch.dict("os.environ", {"HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.log = self.home / "PO_GATE_EDIT_LOG.md"

    def test_default_log_path_is_in_home(self):
        self.assertEqual(Path(g.gate_edit_log_path()), self.log)

    def test_gate_file_on_feature_branch_allowed_and_logged(self):
        for path in ORDINARY_GATE_FILES:
            with self.subTest(path=path):
                self.assertIsNone(g.check_edit(path, branch_of=lambda _p: "chore/x"))
        lines = self.log.read_text().splitlines()
        self.assertEqual(len(lines), len(ORDINARY_GATE_FILES))
        for line, path in zip(lines, ORDINARY_GATE_FILES):
            self.assertIn(json.dumps(path), line)
            self.assertIn(json.dumps("chore/x"), line)
            self.assertRegex(line, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")

    def test_allowed_branch_prefixes(self):
        for branch in ALLOWED_BRANCHES:
            with self.subTest(branch=branch):
                self.assertIsNone(g.check_edit("/repo/Makefile", branch_of=lambda _p, b=branch: b))

    def test_log_path_is_injectable(self):
        custom = self.home / "sub" / "custom.md"
        custom.parent.mkdir()
        g.check_edit("/repo/Makefile", branch_of=lambda _p: "feat/y", log=lambda p, b: g.log_gate_edit(p, b, str(custom)))
        self.assertIn("/repo/Makefile", custom.read_text())
        self.assertFalse(self.log.exists())

    def test_gate_file_on_other_branches_asks(self):
        for branch in NOT_ALLOWED_BRANCHES:
            for path in ORDINARY_GATE_FILES:
                with self.subTest(branch=branch, path=path):
                    d = g.check_edit(path, branch_of=lambda _p, b=branch: b)
                    self.assertIsNotNone(d)
                    self.assertEqual(d.action, "ask")
        self.assertFalse(self.log.exists())

    def test_guard_config_asks_on_any_branch(self):
        for branch in ("chore/x", "dev", None):
            for path in GUARD_CONFIG_FILES:
                with self.subTest(branch=branch, path=path):
                    d = g.check_edit(path, branch_of=lambda _p, b=branch: b)
                    self.assertIsNotNone(d)
                    self.assertEqual(d.action, "ask")
        self.assertFalse(self.log.exists())

    def test_applied_migration_still_denied_on_feature_branch(self):
        d = g.check_edit(MIGRATION, lambda _p: True, branch_of=lambda _p: "chore/x")
        self.assertEqual(d.action, "deny")

    def test_log_write_failure_does_not_raise(self):
        bad = str(self.home / "missing-dir" / "log.md")
        self.assertFalse(g.log_gate_edit("/repo/Makefile", "chore/x", bad))  # must not raise

    def test_log_write_failure_fails_closed(self):
        with mock.patch("builtins.open", side_effect=OSError("disk full")):
            d = g.check_edit("/repo/Makefile", branch_of=lambda _p: "chore/x")
        self.assertIsNotNone(d)
        self.assertEqual(d.action, "ask")

    def test_newline_path_cannot_forge_log_entries(self):
        path = "/repo/x\n- 2026-01-01T00:00:00+00:00 `/repo/fake` (branch `feat/z`)\r/Makefile"
        self.assertIsNone(g.check_edit(path, branch_of=lambda _p: "chore/x\nfake"))
        lines = self.log.read_text().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertNotIn("`", lines[0])

    def test_logs_normalized_path(self):
        g.check_edit("/repo/sub/../Makefile", branch_of=lambda _p: "chore/x")
        self.assertIn(json.dumps("/repo/Makefile"), self.log.read_text())

    def test_branch_lookup_error_asks(self):
        def boom(_p):
            raise RuntimeError("git broke")

        d = g.check_edit("/repo/Makefile", branch_of=boom)
        self.assertEqual(d.action, "ask")


class SymlinkTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(os.path.realpath(self._tmp.name))
        patcher = mock.patch.dict("os.environ", {"HOME": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.root / ".claude" / "hooks").mkdir(parents=True)
        (self.root / ".claude" / "hooks" / "guard.py").write_text("x")
        (self.root / "Makefile").write_text("x")
        (self.root / "docs").mkdir()

    def test_symlink_to_guard_config_asks(self):
        link = self.root / "docs" / "notes.md"
        link.symlink_to(self.root / ".claude" / "hooks" / "guard.py")
        d = g.check_edit(str(link), branch_of=lambda _p: "chore/x")
        self.assertEqual(d.action, "ask")

    def test_symlinked_dir_to_hooks_asks(self):
        (self.root / "docs" / "h").symlink_to(self.root / ".claude" / "hooks")
        d = g.check_edit(str(self.root / "docs" / "h" / "guard.py"), branch_of=lambda _p: "chore/x")
        self.assertEqual(d.action, "ask")

    def test_symlink_to_gate_file_is_a_gate_file(self):
        link = self.root / "docs" / "notes.md"
        link.symlink_to(self.root / "Makefile")
        d = g.check_edit(str(link), branch_of=lambda _p: None)
        self.assertEqual(d.action, "ask")
        seen = []
        self.assertIsNone(g.check_edit(str(link), branch_of=lambda p: seen.append(p) or "chore/x"))
        self.assertEqual(seen, [str(self.root / "Makefile")])
        self.assertIn(json.dumps(str(self.root / "Makefile")), (self.root / "PO_GATE_EDIT_LOG.md").read_text())

    def test_symlink_from_node_modules_to_gate_file_is_a_gate_file(self):
        (self.root / "node_modules").mkdir()
        link = self.root / "node_modules" / "Makefile"
        link.symlink_to(self.root / "Makefile")
        d = g.check_edit(str(link), branch_of=lambda _p: None)
        self.assertEqual(d.action, "ask")


class GitBranchOfTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self._tmp.name))
        self.addCleanup(self._tmp.cleanup)
        self.main = self.root / "main"
        self.main.mkdir()
        patcher = mock.patch.dict("os.environ", {"HOME": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def _git(self, *args, cwd=None):
        subprocess.run(["git", "-C", str(cwd or self.main), *args], check=True, capture_output=True)

    def _init(self, branch="dev"):
        self._git("init", "-q", "-b", branch)
        self._git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "i")

    def test_main_checkout_on_feature_branch_is_unknown(self):
        self._init("feat/x")
        self.assertIsNone(g.git_branch_of(str(self.main / "not" / "yet" / "Makefile")))
        d = g.check_edit(str(self.main / "Makefile"), branch_of=g.git_branch_of)
        self.assertEqual(d.action, "ask")

    def test_linked_worktree_on_feature_branch(self):
        self._init()
        wt = self.root / "wt"
        self._git("worktree", "add", "-q", "-b", "feat/x", str(wt))
        self.assertEqual(g.git_branch_of(str(wt / "not" / "yet" / "Makefile")), "feat/x")
        self.assertIsNone(g.check_edit(str(wt / "Makefile"), branch_of=g.git_branch_of))
        self.assertIn("feat/x", (self.root / "PO_GATE_EDIT_LOG.md").read_text())

    def test_linked_worktree_on_audit_branch_asks(self):
        self._init()
        wt = self.root / "wt"
        self._git("worktree", "add", "-q", "-b", "audit/x", str(wt))
        d = g.check_edit(str(wt / "Makefile"), branch_of=g.git_branch_of)
        self.assertEqual(d.action, "ask")

    def test_linked_worktree_detached_is_unknown(self):
        self._init()
        wt = self.root / "wt"
        self._git("worktree", "add", "-q", "--detach", str(wt))
        self.assertIsNone(g.git_branch_of(str(wt / "Makefile")))

    def test_outside_repo_is_unknown(self):
        self.assertIsNone(g.git_branch_of(str(self.main / "Makefile")))


class GitAppliedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self._git("init", "-q", "-b", "feat")
        self._git("config", "user.email", "t@t")
        self._git("config", "user.name", "t")
        self.versions = self.root / "App/Backend/migrations/versions"
        self.versions.mkdir(parents=True)

    def _git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def test_tracked_on_head_is_applied_untracked_is_new(self):
        old = self.versions / "old.py"
        old.write_text("x")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "init")
        new = self.versions / "new.py"
        new.write_text("y")
        self.assertTrue(g.git_is_applied(str(old)))
        self.assertFalse(g.git_is_applied(str(new)))
        self.assertFalse(g.git_is_applied(str(self.versions / "not_yet_created.py")))

    def test_tracked_on_origin_dev_is_applied(self):
        old = self.versions / "old.py"
        old.write_text("x")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "init")
        self._git("update-ref", "refs/remotes/origin/dev", "HEAD")
        self._git("rm", "-q", "--cached", "App/Backend/migrations/versions/old.py")
        self._git("commit", "-q", "-m", "drop")
        self.assertTrue(g.git_is_applied(str(old)))

    def test_outside_repo_is_not_applied(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertFalse(g.git_is_applied(str(Path(other) / "x.py")))


class HookEntryTest(unittest.TestCase):
    def run_main(self, stdin_text):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin_text)), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = g.main()
        return code, out.getvalue(), err.getvalue()

    def test_deny_output_shape(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify -m x"}}
        code, out, _ = self.run_main(json.dumps(payload))
        self.assertEqual(code, 0)
        hso = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(hso["hookEventName"], "PreToolUse")
        self.assertEqual(hso["permissionDecision"], "deny")
        self.assertTrue(hso["permissionDecisionReason"])

    def test_ask_for_gate_file(self):
        payload = {"tool_name": "Write", "tool_input": {"file_path": "/repo/Makefile"}}
        with mock.patch.object(g, "git_branch_of", return_value=None):
            _, out, _ = self.run_main(json.dumps(payload))
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_gate_file_on_feature_branch_allowed_via_hook(self):
        payload = {"tool_name": "Write", "tool_input": {"file_path": "/repo/Makefile"}}
        with tempfile.TemporaryDirectory() as home, mock.patch.dict("os.environ", {"HOME": home}), \
                mock.patch.object(g, "git_branch_of", return_value="chore/x"):
            code, out, err = self.run_main(json.dumps(payload))
            self.assertEqual((code, out, err), (0, "", ""))
            self.assertIn("/repo/Makefile", (Path(home) / "PO_GATE_EDIT_LOG.md").read_text())

    def test_allow_prints_nothing(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "git push -u origin feat/x"}}
        code, out, err = self.run_main(json.dumps(payload))
        self.assertEqual((code, out, err), (0, "", ""))

    def test_other_tools_ignored(self):
        code, out, _ = self.run_main(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "/repo/Makefile"}}))
        self.assertEqual((code, out), (0, ""))

    def test_invalid_json_exits_zero_with_stderr(self):
        code, out, err = self.run_main("not json")
        self.assertEqual((code, out), (0, ""))
        self.assertIn("internal error", err)

    def test_internal_error_in_rule_exits_zero(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
        with mock.patch.object(g, "check_bash", side_effect=RuntimeError("boom")):
            code, out, err = self.run_main(json.dumps(payload))
        self.assertEqual((code, out), (0, ""))
        self.assertIn("boom", err)

    def test_bare_push_uses_current_branch(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": "/x"}
        with mock.patch.object(g, "current_branch", return_value="dev"):
            _, out, _ = self.run_main(json.dumps(payload))
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
