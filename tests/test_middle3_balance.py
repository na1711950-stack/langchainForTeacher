import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from classpulse.balance import evaluate_pack
from classpulse.langchain_agent import _tool_bundle


class Middle3BalanceTests(unittest.TestCase):
    def setUp(self):
        self.pack = json.loads((ROOT / "data/academy/middle3_2026.json").read_text(encoding="utf-8"))

    def codes(self, result):
        return {w["code"] for w in result["warnings"]}

    def test_balanced_initial_set(self):
        report = evaluate_pack(self.pack)
        self.assertEqual(report["balance_status"], "PASS")
        self.assertEqual(report["total_points"], 30)
        self.assertEqual(report["ready_deadline"], "2026-06-22")
        self.assertEqual(report["approval"], "PENDING_TEACHER_REVIEW")

    def test_scope_revision_excludes_mixed_question_without_deleting_original(self):
        original = copy.deepcopy(self.pack)
        report = evaluate_pack(self.pack, 2)
        self.assertEqual({q["question_id"] for q in report["excluded"]}, {"Q07", "Q08"})
        self.assertEqual(len(report["included_question_ids"]), 4)
        self.assertTrue({"OUT_OF_SCOPE", "QUESTION_COUNT", "BALANCE", "POINT_TOTAL", "LATE_REVISION"} <= self.codes(report))
        self.assertEqual(self.pack, original)

    def test_preference_changes_judgment(self):
        before = evaluate_pack(self.pack)
        self.pack["policy"]["difficulty_weights"] = {"easy": 8, "medium": 1, "hard": 1}
        after = evaluate_pack(self.pack)
        self.assertEqual(before["balance_status"], "PASS")
        self.assertIn("BALANCE", self.codes(after))
        self.assertNotEqual(before["input_sha256"], after["input_sha256"])

    def test_duplicate_not_counted_twice(self):
        self.pack["selected_question_ids"].append("Q05")
        report = evaluate_pack(self.pack)
        self.assertEqual(len(report["included_question_ids"]), 6)
        self.assertIn("DUPLICATE_QUESTION", self.codes(report))

    def test_unknown_question_and_missing_metadata(self):
        self.pack["selected_question_ids"].append("missing")
        self.pack["questions"][4]["unit_ids"] = []
        report = evaluate_pack(self.pack)
        self.assertTrue({"MISSING_QUESTION", "INVALID_METADATA"} <= self.codes(report))
        self.assertNotIn("Q05", report["included_question_ids"])

    def test_empty_set_and_time_budget(self):
        self.pack["policy"]["max_minutes"] = 1
        self.assertIn("TIME_BUDGET", self.codes(evaluate_pack(self.pack)))
        self.pack["selected_question_ids"] = []
        self.assertIn("QUESTION_COUNT", self.codes(evaluate_pack(self.pack)))

    def test_read_only_langchain_tool(self):
        result = _tool_bundle()["check_middle3_balance"].invoke({"scope_version": 2})
        self.assertEqual(result["external_action"], "NONE")
        self.assertEqual(result["balance_status"], "WARNING")


if __name__ == "__main__":
    unittest.main()
