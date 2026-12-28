import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_analysis as ra


def tool_use(name, id="toolu_x", **tool_input):
    return {"message": {"content": [{"type": "tool_use", "id": id, "name": name, "input": tool_input}]}}


def tool_result(id, text):
    return {"message": {"content": [{"type": "tool_result", "tool_use_id": id, "content": text}]}}


def notification(id="toolu_x", text='Agent "/code-review low" finished'):
    body = f"<task-notification><tool-use-id>{id}</tool-use-id><summary>{text}</summary></task-notification>"
    return {"type": "queue-operation", "operation": "enqueue", "content": body}


def analysis_skill():
    return tool_use("Skill", id="toolu_a", skill="review-failure-analysis")


class ReviewAnalysisTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.state = self.dir / "state"
        self.state.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def transcript(self, *entries):
        path = self.dir / "t.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
        return path

    def stop(self, transcript):
        return ra.stop({"transcript_path": str(transcript)}, state_dir=self.state)

    # --- what counts as a finished review -------------------------------------------------
    def test_pending_after_report_findings(self):
        self.assertTrue(ra.analysis_pending(self.transcript(tool_use("ReportFindings"))))

    def test_background_discovery_launch_is_not_pending_yet(self):
        t = self.transcript(tool_use("Agent", id="toolu_1", subagent_type="discovery-reviewer"),
                            tool_result("toolu_1", "Async agent launched successfully."))
        self.assertFalse(ra.analysis_pending(t))

    def test_background_discovery_pending_after_its_notice(self):
        t = self.transcript(tool_use("Agent", id="toolu_1", subagent_type="discovery-reviewer"),
                            tool_result("toolu_1", "Async agent launched successfully."),
                            notification("toolu_1", 'Agent "Review" finished'))
        self.assertTrue(ra.analysis_pending(t))

    def test_foreground_discovery_pending_after_its_result(self):
        t = self.transcript(tool_use("Agent", id="toolu_1", subagent_type="discovery-reviewer"),
                            tool_result("toolu_1", "Findings: ..."))
        self.assertTrue(ra.analysis_pending(t))

    def test_notice_of_unrelated_agent_is_ignored(self):
        t = self.transcript(tool_use("Agent", id="toolu_1", subagent_type="discovery-reviewer"),
                            notification("toolu_other", 'Agent "Something else" finished'))
        self.assertFalse(ra.analysis_pending(t))

    def test_repeated_notice_counts_one_review(self):
        t = self.transcript(tool_use("Agent", id="toolu_1", subagent_type="discovery-reviewer"),
                            notification("toolu_1"), notification("toolu_1"))
        self.assertEqual(ra.review_state(t)[0], 1)

    def test_code_review_skill_pending_after_notice_by_id(self):
        t = self.transcript(tool_use("Skill", id="toolu_c", skill="code-review"),
                            tool_result("toolu_c", 'Skill "code-review" launched (forked execution, running in the background).'),
                            notification("toolu_c"))
        self.assertTrue(ra.analysis_pending(t))

    def test_code_review_launch_alone_is_not_pending(self):
        t = self.transcript(tool_use("Skill", id="toolu_c", skill="code-review"),
                            tool_result("toolu_c", 'Skill "code-review" launched (forked execution, running in the background).'))
        self.assertFalse(ra.analysis_pending(t))

    def test_slash_command_review_detected_by_notice_text(self):
        self.assertTrue(ra.analysis_pending(self.transcript(notification("toolu_none"))))

    def test_notice_in_text_block_is_detected(self):
        block = {"message": {"content": [{"type": "text", "text": 'Agent "/code-review high" finished'}]}}
        self.assertTrue(ra.analysis_pending(self.transcript(block)))

    def test_no_review_not_pending(self):
        self.assertFalse(ra.analysis_pending(self.transcript(tool_use("Bash", command="ls"))))

    # --- what clears pending --------------------------------------------------------------
    def test_not_pending_after_analysis_skill(self):
        self.assertFalse(ra.analysis_pending(self.transcript(tool_use("ReportFindings"), analysis_skill())))

    def test_not_pending_after_analysis_slash_command(self):
        cmd = {"message": {"role": "user",
                           "content": "<command-name>/review-failure-analysis</command-name>"}}
        self.assertFalse(ra.analysis_pending(self.transcript(tool_use("ReportFindings"), cmd)))

    def test_new_review_after_analysis_is_pending_again(self):
        t = self.transcript(tool_use("ReportFindings"), analysis_skill(), tool_use("ReportFindings"))
        self.assertTrue(ra.analysis_pending(t))

    # --- robustness -----------------------------------------------------------------------
    def test_missing_transcript_not_pending(self):
        self.assertFalse(ra.analysis_pending(self.dir / "nope.jsonl"))

    def test_garbage_lines_ignored(self):
        path = self.dir / "t.jsonl"
        path.write_text("not json\n\n" + json.dumps(tool_use("ReportFindings")) + "\n", encoding="utf-8")
        self.assertTrue(ra.analysis_pending(path))

    # --- stop hook ------------------------------------------------------------------------
    def test_stop_only_shows_a_message_and_never_blocks(self):
        result = self.stop(self.transcript(tool_use("ReportFindings")))
        self.assertNotIn("decision", result)
        self.assertNotIn("reason", result)
        self.assertIn("review-failure-analysis", result["systemMessage"])

    def test_stop_reminds_only_once_per_review(self):
        t = self.transcript(tool_use("ReportFindings"))
        self.assertIsNotNone(self.stop(t))
        self.assertIsNone(self.stop(t))

    def test_stop_reminds_again_for_a_new_review(self):
        self.assertIsNotNone(self.stop(self.transcript(tool_use("ReportFindings"))))
        t = self.transcript(tool_use("ReportFindings"), tool_use("Bash", command="x"), tool_use("ReportFindings"))
        self.assertIsNotNone(self.stop(t))

    def test_stop_does_not_loop(self):
        t = self.transcript(tool_use("ReportFindings"))
        self.assertIsNone(ra.stop({"transcript_path": str(t), "stop_hook_active": True}, state_dir=self.state))

    def test_stop_without_transcript_path_allows(self):
        self.assertIsNone(ra.stop({}, state_dir=self.state))

    def test_no_hook_injects_instructions_into_the_model_context(self):
        self.assertFalse(hasattr(ra, "post_findings"))


if __name__ == "__main__":
    unittest.main()
