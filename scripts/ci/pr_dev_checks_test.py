"""Tests for the draft handling of ``.github/workflows/pr-dev-checks.yml`` (#192).

A push and "ready for review" a few seconds apart can leave a push run whose event
payload still says ``draft: true`` as the newest run on the commit. Its failing
``PR Fast Check`` then blocks the ready PR. The workflow therefore reads the live
draft state. The shell blocks run here as written, with a fake ``gh``.

Run: python3 -m unittest scripts/ci/pr_dev_checks_test.py
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "pr-dev-checks.yml"
JOBS = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
CHECK_JOBS = ("frontend", "backend", "backup-scripts", "edge-config")


def run_step(job: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    script = JOBS[job]["steps"][0]["run"]
    return subprocess.run(
        ["bash", "-eo", "pipefail", "-c", script],
        env={"PATH": os.environ["PATH"], **env},
        capture_output=True,
        text=True,
        check=False,
    )


class DraftStateTest(unittest.TestCase):
    def read_state(self, gh_body: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as tmp:
            gh = Path(tmp) / "gh"
            gh.write_text(f"#!/bin/sh\n{gh_body}\n", encoding="utf-8")
            gh.chmod(0o755)
            output = Path(tmp) / "output"
            output.touch()
            result = run_step(
                "state",
                {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "GITHUB_OUTPUT": str(output),
                    "REPO": "o/r",
                    "PR": "7",
                },
            )
            return result.returncode, output.read_text(encoding="utf-8")

    def test_reports_the_live_draft_state(self) -> None:
        self.assertEqual(self.read_state("echo false"), (0, "draft=false\n"))
        self.assertEqual(self.read_state("echo true"), (0, "draft=true\n"))

    def test_fails_when_the_state_cannot_be_read(self) -> None:
        self.assertNotEqual(self.read_state("exit 1")[0], 0)
        self.assertNotEqual(self.read_state("echo null")[0], 0)

    def test_no_job_trusts_the_draft_flag_of_the_event_payload(self) -> None:
        self.assertNotIn("github.event.pull_request.draft", str(JOBS))

    def test_check_jobs_run_only_for_a_live_non_draft(self) -> None:
        for job in CHECK_JOBS:
            with self.subTest(job=job):
                self.assertIn("state", JOBS[job]["needs"])
                self.assertIn("needs.state.outputs.draft == 'false'", JOBS[job]["if"])

    def test_edge_config_also_runs_for_dependabot_and_needs_no_secrets(self) -> None:
        # A Dependabot update of a pinned image (Caddy, Vector) must run the edge tests.
        self.assertNotIn("dependabot", JOBS["edge-config"]["if"])
        self.assertNotIn("secrets.", str(JOBS["edge-config"]))


class FastCheckTest(unittest.TestCase):
    def verdict(self, state: str = "success", draft: str = "false", results: str = "success") -> int:
        env = {"STATE": state, "DRAFT": draft, "RESULTS": results}
        return run_step("pr-fast-check", env).returncode

    def test_waits_for_the_state_and_every_check_job(self) -> None:
        self.assertEqual(set(JOBS["pr-fast-check"]["needs"]), {"state", *CHECK_JOBS})
        self.assertEqual(JOBS["pr-fast-check"]["if"], "always()")

    def test_passes_for_successful_or_skipped_jobs(self) -> None:
        self.assertEqual(self.verdict(results="success skipped success success"), 0)

    def test_blocks_a_draft(self) -> None:
        self.assertNotEqual(self.verdict(draft="true", results="skipped"), 0)

    def test_blocks_failed_or_cancelled_jobs(self) -> None:
        self.assertNotEqual(self.verdict(results="success failure"), 0)
        self.assertNotEqual(self.verdict(results="cancelled success"), 0)

    def test_blocks_when_the_state_is_unknown(self) -> None:
        for state, draft in (("failure", ""), ("cancelled", ""), ("success", "")):
            with self.subTest(state=state):
                self.assertNotEqual(self.verdict(state=state, draft=draft, results="skipped"), 0)


if __name__ == "__main__":
    unittest.main()
