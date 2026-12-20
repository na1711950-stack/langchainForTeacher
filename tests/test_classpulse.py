import json
import tempfile
import unittest
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse import pipeline
from classpulse.langchain_agent import build_deep_agent, run_langchain_replay
from langchain_core.language_models.fake_chat_models import FakeListChatModel


class ClassPulsePipelineTests(unittest.TestCase):
    def setUp(self):
        self.original_outputs = pipeline.OUTPUTS
        self.temp_dir = tempfile.TemporaryDirectory()
        pipeline.OUTPUTS = Path(self.temp_dir.name)
        self.event = json.loads((ROOT / "events/001_exam_scope_created.json").read_text(encoding="utf-8"))

    def tearDown(self):
        pipeline.OUTPUTS = self.original_outputs
        self.temp_dir.cleanup()

    def test_scope_creates_student_sets_and_virtual_teacher_schedule(self):
        result = pipeline.run_event(self.event)
        self.assertEqual(result["decision"], "PENDING_LEAD_REVIEW")
        self.assertEqual(len(result["work_plan"]["tasks"]), 6)
        owners = {task["owner_teacher_id"] for task in result["work_plan"]["tasks"]}
        self.assertEqual(owners, {"TEACHER-002", "TEACHER-003"})
        self.assertTrue((pipeline.OUTPUTS / "practice_sets/PLAN-MATH-MID-2027-01-1.json").exists())

    def test_duplicate_scope_is_silent(self):
        first = pipeline.run_event(self.event)
        duplicate = dict(self.event)
        duplicate["event_id"] = self.event["event_id"] + "-REPLAY"
        result = pipeline.run_event(duplicate)
        self.assertEqual(first["decision"], "PENDING_LEAD_REVIEW")
        self.assertEqual(result["decision"], "SILENT")
        self.assertEqual(result["blocked_reason"], "DUPLICATE_EXAM_SCOPE")

    def test_generated_question_is_separated_from_past_question(self):
        result = pipeline.run_event(self.event)
        practice = result["work_plan"]["student_practice_sets"][0]
        self.assertIn("DRIVE-Q-101", practice["past_question_ids"])
        self.assertIn("GEN-Q-201", practice["derived_question_ids"])

    def test_langchain_tools_connect_source_reads_to_result_trace(self):
        result = run_langchain_replay(self.event, Path(self.temp_dir.name))
        self.assertEqual(result["execution_mode"], "langchain_tool_replay")
        self.assertEqual(len(result["tool_calls"]), 4)
        self.assertEqual(result["tool_calls"][0]["tool"], "get_exam_scope")
        self.assertEqual(result["tool_calls"][-1]["tool"], "get_student_state")
        self.assertTrue((Path(self.temp_dir.name) / "traces" / "LC-EVT-SCOPE-MATH-MID-2027-01-V1.json").exists())

    def test_schedule_reserves_mock_deadline_and_assembly_window(self):
        result = pipeline.run_event(self.event)
        schedule = result["work_plan"]["schedule"]
        self.assertEqual(schedule["problem_prep_start"], "2026-12-13")
        self.assertEqual(schedule["problem_prep_deadline"], "2027-01-06")
        self.assertEqual(schedule["review_deadline"], "2027-01-06")
        self.assertEqual(schedule["status"], "ON_TRACK")
        self.assertEqual(schedule["alerts"], [])

    def test_real_deep_agent_graph_can_be_constructed(self):
        agent = build_deep_agent(model=FakeListChatModel(responses=["검토 대기"]))
        self.assertIsNotNone(agent)


if __name__ == "__main__":
    unittest.main()
