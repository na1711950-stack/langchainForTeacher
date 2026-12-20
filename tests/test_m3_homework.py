import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.homework_agent import HomeworkAgentRunner, HomeworkStateStore  # noqa: E402
from classpulse.pipeline import load_json  # noqa: E402

EVENTS = ROOT / "events" / "m3_homework"


class Middle3HomeworkAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = HomeworkStateStore(state_dir=Path(self.tmp.name))
        self.runner = HomeworkAgentRunner(store=self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_01_mid_track_repeat_wrong_and_approve(self):
        evt = load_json(EVENTS / "01_mid_track_repeat_wrong.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "AWAITING_APPROVAL")
        self.assertTrue(res["llm_called"])
        tool_names = [c["tool"] for c in res["tool_calls"]]
        self.assertEqual(tool_names, ["read_m3_2026_curriculum", "read_student_profile_and_history", "select_or_draft_custom_problems"])
        self.assertEqual(res["proposed_assignment"]["target_difficulty"], "medium")

        resolved = self.runner.resolve_approval(res["run_id"], "approve")
        self.assertEqual(resolved["decision"], "ASSIGNED")
        student = self.store.get_student("STU-M3-MID-01")
        self.assertEqual(len(student["active_homeworks"]), 1)
        self.assertEqual(student["active_homeworks"][0]["unit_code"], "M3-U3")
        self.assertTrue(Path(student["active_homeworks"][0]["artifact_path"]).exists())

    def test_02_perfect_score_and_duplicate_blocked_without_llm(self):
        evt = load_json(EVENTS / "02_perfect_score_silent.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "SILENT")
        self.assertEqual(res["reason_code"], "NO_WRONG_ANSWERS")
        self.assertFalse(res["llm_called"])

        # Same active homework on STU-M3-LOW-01 M3-U2 should be blocked without calling LLM
        dup_hw_evt = load_json(EVENTS / "04_active_homework_duplicate.json", {})
        res_dup = self.runner.process_event(dup_hw_evt)
        self.assertEqual(res_dup["decision"], "SILENT")
        self.assertEqual(res_dup["reason_code"], "ACTIVE_HOMEWORK_EXISTS")
        self.assertFalse(res_dup["llm_called"])

        # Duplicate event_id after prior processing is also blocked
        evt_repeat = load_json(EVENTS / "01_mid_track_repeat_wrong.json", {})
        self.runner.process_event(evt_repeat)
        res_again = self.runner.process_event(evt_repeat)
        self.assertEqual(res_again["decision"], "SILENT")
        self.assertEqual(res_again["reason_code"], "DUPLICATE_EVENT_ID")
        self.assertFalse(res_again["llm_called"])

    def test_03_single_careless_mistake_is_silent_via_deep_agent(self):
        evt = load_json(EVENTS / "03_single_careless_silent.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "SILENT")
        self.assertEqual(res["reason_code"], "SINGLE_CARELESS_ERROR")
        self.assertTrue(res["llm_called"])
        self.assertEqual([c["tool"] for c in res["tool_calls"]], ["read_m3_2026_curriculum", "read_student_profile_and_history"])

    def test_04_reject_cancels_assignment_and_updates_subsequent_behavior(self):
        evt = load_json(EVENTS / "05_high_track_reject_feedback.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "AWAITING_APPROVAL")
        self.assertEqual(res["proposed_assignment"]["problem_count"], 2)

        rejected = self.runner.resolve_approval(
            res["run_id"],
            "reject",
            reason="내신 직전이라 객관식/단답형 비중을 높이고(3:1) 1문항만 출제하세요",
            learned_rule={"type_weights": {"objective": 3, "constructed": 1}, "max_count": 1},
        )
        self.assertEqual(rejected["decision"], "REJECTED")
        student = self.store.get_student("STU-M3-HIGH-01")
        self.assertEqual(student["active_homeworks"], [])
        self.assertEqual(len(student["learned_rules"]), 1)

        followup = {
            "event_id": "EVT-M3-05B-HIGH-AFTER-REJECT",
            "timestamp": "2026-12-19T10:22:00+09:00",
            "type": "grading_alert",
            "source": "academy_grading_replay",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "score": 70,
                "wrong_items": [{"question_no": 9, "concept_tag": "최댓값_범위"}],
            },
        }
        res_next = self.runner.process_event(followup)
        self.assertEqual(res_next["decision"], "AWAITING_APPROVAL")
        self.assertEqual(res_next["proposed_assignment"]["problem_count"], 1)
        self.assertIn("객관식/단답형 3 : 서술형 1", res_next["proposed_assignment"]["problems_markdown"])

    def test_05_edit_approval_modifies_assigned_homework(self):
        evt = load_json(EVENTS / "06_low_track_prerequisite.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "AWAITING_APPROVAL")
        edited = self.runner.resolve_approval(
            res["run_id"],
            "edit",
            reason="1문항으로 축소",
            edited_args={"problem_count": 1, "title": "[하반·수정] 1문항 보충"},
        )
        self.assertEqual(edited["decision"], "ASSIGNED_EDITED")
        self.assertIn("homework_id", edited)
        student = self.store.get_student("STU-M3-LOW-01")
        u3_hw = [h for h in student["active_homeworks"] if h["unit_code"] == "M3-U3"]
        self.assertEqual(len(u3_hw), 1)
        self.assertEqual(u3_hw[0]["problem_count"], 1)
        self.assertEqual(u3_hw[0]["title"], "[하반·수정] 1문항 보충")

    def test_06_personalization_low_vs_high_track_changes_strategy(self):
        low_evt = load_json(EVENTS / "06_low_track_prerequisite.json", {})
        low_res = self.runner.process_event(low_evt)
        self.assertEqual(low_res["proposed_assignment"]["target_difficulty"], "easy")
        self.assertIn("선수개념 복습=포함", low_res["proposed_assignment"]["problems_markdown"])

        high_evt = load_json(EVENTS / "05_high_track_reject_feedback.json", {})
        high_res = self.runner.process_event(high_evt)
        self.assertEqual(high_res["proposed_assignment"]["target_difficulty"], "hard")
        self.assertIn("선수개념 복습=미포함", high_res["proposed_assignment"]["problems_markdown"])

    def test_07_unchanged_wrong_and_correct_types_and_counts_do_not_change_anything(self):
        # 1) First event processed (e.g. rejected or handled)
        first_evt = {
            "event_id": "EVT-SAME-01",
            "timestamp": "2026-12-19T11:00:00+09:00",
            "type": "grading_alert",
            "source": "academy_grading_replay",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "score": 70,
                "wrong_items": [
                    {"question_no": 8, "concept_tag": "꼭짓점_평행이동"},
                    {"question_no": 10, "concept_tag": "최댓값_범위"},
                ],
                "correct_items": [
                    {"question_no": 1, "concept_tag": "표준형_변환"},
                    {"question_no": 2, "concept_tag": "축의_방정식"},
                ],
            },
        }
        r1 = self.runner.process_event(first_evt)
        self.assertEqual(r1["decision"], "AWAITING_APPROVAL")
        self.runner.resolve_approval(r1["run_id"], "reject", reason="일시 보류")
        before_students = self.store.students()

        # 2) New event_id, different question_no, reversed order, BUT identical wrong/correct types & counts -> SILENT, no LLM, no mutation
        same_profile_evt = {
            "event_id": "EVT-SAME-02",
            "timestamp": "2026-12-19T11:05:00+09:00",
            "type": "grading_alert",
            "source": "academy_grading_replay",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "score": 70,
                "wrong_items": [
                    {"question_no": 20, "concept_tag": "최댓값_범위"},
                    {"question_no": 18, "concept_tag": "꼭짓점_평행이동"},
                ],
                "correct_items": [
                    {"question_no": 12, "concept_tag": "축의_방정식"},
                    {"question_no": 11, "concept_tag": "표준형_변환"},
                ],
            },
        }
        r2 = self.runner.process_event(same_profile_evt)
        self.assertEqual(r2["decision"], "SILENT")
        self.assertEqual(r2["reason_code"], "UNCHANGED_PERFORMANCE_PROFILE")
        self.assertFalse(r2["llm_called"])
        self.assertEqual(self.store.students(), before_students)

        # 3) Student with baseline_profile matching incoming event on very first event -> SILENT, no change
        def _set_baseline(row):
            row["unit_stats"]["M3-U3"]["baseline_profile"] = {
                "score": 60,
                "wrong_type_counts": {"인수분해_풀이": 1, "이차방정식_근의공식": 1},
                "correct_type_counts": {"제곱근_풀이": 3},
            }
            return row

        self.store.update_student("STU-M3-MID-01", _set_baseline)
        mid_before = self.store.get_student("STU-M3-MID-01")
        baseline_match_evt = {
            "event_id": "EVT-BASELINE-MATCH",
            "timestamp": "2026-12-19T11:10:00+09:00",
            "type": "grading_alert",
            "source": "academy_grading_replay",
            "payload": {
                "student_id": "STU-M3-MID-01",
                "unit_code": "M3-U3",
                "score": 60,
                "wrong_items": [
                    {"question_no": 4, "concept_tag": "인수분해_풀이"},
                    {"question_no": 7, "concept_tag": "이차방정식_근의공식"},
                ],
                "correct_items": [
                    {"question_no": 1, "concept_tag": "제곱근_풀이"},
                    {"question_no": 2, "concept_tag": "제곱근_풀이"},
                    {"question_no": 3, "concept_tag": "제곱근_풀이"},
                ],
            },
        }
        r3 = self.runner.process_event(baseline_match_evt)
        self.assertEqual(r3["decision"], "SILENT")
        self.assertEqual(r3["reason_code"], "UNCHANGED_PERFORMANCE_PROFILE")
        self.assertFalse(r3["llm_called"])
        self.assertEqual(self.store.get_student("STU-M3-MID-01"), mid_before)

        # 4) When wrong count/type actually changes -> passes pre-filter and invokes Deep Agents
        changed_evt = {
            **baseline_match_evt,
            "event_id": "EVT-BASELINE-CHANGED",
            "payload": {
                **baseline_match_evt["payload"],
                "score": 50,
                "wrong_items": [
                    *baseline_match_evt["payload"]["wrong_items"],
                    {"question_no": 8, "concept_tag": "이차방정식_근의공식"},
                ],
            },
        }
        r4 = self.runner.process_event(changed_evt)
        self.assertEqual(r4["decision"], "AWAITING_APPROVAL")
        self.assertTrue(r4["llm_called"])

    def test_08_student_difficulty_feedback_calibrates_and_just_right_is_silent(self):
        # 1) "적당함" -> 침묵, 변화 없음
        jr_evt = {
            "event_id": "EVT-FB-JUST-RIGHT",
            "timestamp": "2026-12-19T12:00:00+09:00",
            "type": "student_feedback_submitted",
            "payload": {"student_id": "STU-M3-MID-01", "unit_code": "M3-U3", "feedback": "just_right"},
        }
        r_jr = self.runner.process_event(jr_evt)
        self.assertEqual(r_jr["decision"], "SILENT")
        self.assertEqual(r_jr["reason_code"], "FEEDBACK_JUST_RIGHT")
        self.assertFalse(r_jr["llm_called"])

        # 2) "너무 어려움" -> 중반(기본/medium)에서 개념(easy)+선수개념으로 하향 제안, 승인 후 override 저장
        hard_evt = load_json(EVENTS / "07_student_too_hard_feedback.json", {})
        r_hard = self.runner.process_event(hard_evt)
        self.assertEqual(r_hard["decision"], "AWAITING_APPROVAL")
        self.assertEqual(r_hard["proposed_assignment"]["target_difficulty"], "easy")
        self.assertEqual(r_hard["proposed_assignment"]["target_category"], "개념")
        self.assertIn("difficulty_rationale", r_hard["audit_reasoning"])

        resolved = self.runner.resolve_approval(r_hard["run_id"], "approve", reason="개념 하향 승인")
        self.assertEqual(resolved["decision"], "ASSIGNED")
        stu = self.store.get_student("STU-M3-MID-01")
        self.assertEqual(stu["unit_stats"]["M3-U4"]["difficulty_override"]["target_category"], "개념")

        # 3) 이미 최하위(하반 개념/easy + 선수개념 포함)에서 또 "너무 어려움" -> 강사 확인 보류(HOLD)
        floor_evt = {
            "event_id": "EVT-FB-FLOOR",
            "timestamp": "2026-12-19T12:05:00+09:00",
            "type": "student_feedback_submitted",
            "payload": {"student_id": "STU-M3-LOW-01", "unit_code": "M3-U4", "question_id": "M3H-U4-E01", "feedback": "too_hard"},
        }
        r_floor = self.runner.process_event(floor_evt)
        self.assertEqual(r_floor["decision"], "HOLD")
        self.assertEqual(r_floor["reason_code"], "DIFFICULTY_AT_BOUNDARY")

    def test_09_external_channels_draft_only_until_explicit_user_command(self):
        evt = load_json(EVENTS / "01_mid_track_repeat_wrong.json", {})
        r1 = self.runner.process_event(evt)
        # 승인 전 발송 차단
        self.assertEqual(self.runner.dispatch_external_message(r1["run_id"], "kakao", explicit_user_command=True)["status"], "BLOCKED_NOT_APPROVED")

        resolved = self.runner.resolve_approval(r1["run_id"], "approve")
        self.assertEqual(resolved["control_status"], "APPROVED_NO_EXTERNAL_SEND")
        # 메일/카톡/Drive 초안 파일 생성 확인
        drafts = resolved["channel_drafts"]
        self.assertTrue(Path(drafts["kakao_draft"]).exists())
        self.assertTrue(Path(drafts["email_draft"]).exists())
        self.assertTrue(Path(drafts["drive_draft"]).exists())
        # 직접 지시 없이는 승인 후에도 발송 차단
        blocked = self.runner.dispatch_external_message(r1["run_id"], "kakao", explicit_user_command=False)
        self.assertEqual(blocked["status"], "BLOCKED_DRAFT_ONLY")
        # 사용자가 직접 발송 지시할 때만 발송
        sent = self.runner.dispatch_external_message(r1["run_id"], "kakao", explicit_user_command=True, command_note="카톡 지금 보내")
        self.assertEqual(sent["status"], "DISPATCHED_MOCK")
        self.assertEqual(sent["control_status"], "DISPATCHED_BY_EXPLICIT_COMMAND")

    def test_10_category_counts_unchanged_stays_silent(self):
        e1 = {
            "event_id": "EVT-CAT-01",
            "timestamp": "2026-12-19T12:10:00+09:00",
            "type": "grading_alert",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "score": 80,
                "wrong_items": [{"question_no": 5, "category": "응용", "concept_tag": "꼭짓점_평행이동"}],
                "correct_items": [{"question_no": 1, "category": "개념", "concept_tag": "꼭짓점_좌표"}],
            },
        }
        r1 = self.runner.process_event(e1)
        self.assertEqual(r1["decision"], "AWAITING_APPROVAL")
        self.runner.resolve_approval(r1["run_id"], "reject", reason="보류")

        e2 = {
            "event_id": "EVT-CAT-02",
            "timestamp": "2026-12-19T12:15:00+09:00",
            "type": "grading_alert",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "score": 80,
                "wrong_items": [{"question_no": 15, "category": "응용", "concept_tag": "꼭짓점_평행이동"}],
                "correct_items": [{"question_no": 11, "category": "개념", "concept_tag": "꼭짓점_좌표"}],
            },
        }
        r2 = self.runner.process_event(e2)
        self.assertEqual(r2["decision"], "SILENT")
        self.assertEqual(r2["reason_code"], "UNCHANGED_PERFORMANCE_PROFILE")
        self.assertFalse(r2["llm_called"])

    def test_11_feedback_hold_scenarios_floor_ceiling_ambiguous_and_pending_conflict(self):
        # 1) 최하위(하반 개념/easy + 선수개념)에서 too_hard -> HOLD
        r_floor = self.runner.process_event(load_json(EVENTS / "08_feedback_hold_floor_too_hard.json", {}))
        self.assertEqual(r_floor["decision"], "HOLD")
        self.assertEqual(r_floor["reason_code"], "DIFFICULTY_AT_BOUNDARY")

        # 2) 최상위(상반 응용/hard)에서 too_easy -> HOLD
        r_ceil = self.runner.process_event(load_json(EVENTS / "09_feedback_hold_ceiling_too_easy.json", {}))
        self.assertEqual(r_ceil["decision"], "HOLD")
        self.assertEqual(r_ceil["reason_code"], "DIFFICULTY_AT_BOUNDARY")

        # 3) 상충·모호 피드백(mixed_or_ambiguous) -> AI가 보류 사유 및 선택지 작성 후 HOLD
        r_amb = self.runner.process_event(load_json(EVENTS / "10_feedback_hold_ambiguous.json", {}))
        self.assertEqual(r_amb["decision"], "HOLD")
        self.assertEqual(r_amb["reason_code"], "AMBIGUOUS_OR_CONFLICTING_FEEDBACK")
        self.assertTrue(r_amb["llm_called"])
        self.assertIn("[AI 보류 사유]", r_amb["reason"])
        self.assertTrue(len(r_amb.get("suggested_options", [])) >= 2)
        u_amb = self.runner.resolve_hold(r_amb["run_id"], "서술형만 제외하고 재출제", note="강사 선택 반영")
        self.assertEqual(u_amb["decision"], "HOLD_RESOLVED")

        # 4) 해당 단원에 PENDING 숙제가 이미 있는 상태에서 피드백 도착 -> AI가 보류 사유 및 선택지 작성 후 HOLD
        r_pend = self.runner.process_event(load_json(EVENTS / "11_feedback_hold_pending_conflict.json", {}))
        self.assertEqual(r_pend["decision"], "HOLD")
        self.assertEqual(r_pend["reason_code"], "PENDING_HOMEWORK_FEEDBACK_CONFLICT")
        self.assertTrue(r_pend["llm_called"])
        self.assertIn("[AI 보류 사유]", r_pend["reason"])
        u_pend = self.runner.resolve_hold(r_pend["run_id"], "기존 PENDING 숙제 유지")
        self.assertEqual(u_pend["control_status"], "USER_DECIDED_ON_HOLD")

    def test_12_missing_target_problem_in_feedback_holds_for_user_decision(self):
        evt = load_json(EVENTS / "12_feedback_hold_missing_question.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["decision"], "HOLD")
        self.assertEqual(res["reason_code"], "MISSING_TARGET_PROBLEM")
        self.assertTrue(res["llm_called"])
        self.assertIn("어떤 문제", res["reason"])
        self.assertIn("학생에게 대상 문항 번호 재확인 요청", res.get("suggested_options", []))
        resolved = self.runner.resolve_hold(res["run_id"], "학생에게 대상 문항 번호 재확인 요청")
        self.assertEqual(resolved["decision"], "HOLD_RESOLVED")

    def test_13_server_validation_and_teacher_briefing(self):
        from classpulse.homework_agent import validate_assignment_proposal

        evt = load_json(EVENTS / "01_mid_track_repeat_wrong.json", {})
        res = self.runner.process_event(evt)
        self.assertEqual(res["server_validation"]["status"], "PASS")

        bad_val = validate_assignment_proposal(
            self.store,
            "STU-M3-MID-01",
            "M3-U99",
            {"problem_count": 99, "problems_markdown": ""},
            calls=[],
        )
        self.assertEqual(bad_val["status"], "FAIL")
        self.assertIn("read_tools_called_first", bad_val["failed_checks"])
        self.assertIn("curriculum_2026_m3_unit", bad_val["failed_checks"])
        self.assertIn("problem_count_within_rule_limit", bad_val["failed_checks"])

        briefing = self.runner.build_teacher_briefing()
        self.assertTrue(Path(briefing["briefing_path"]).exists())
        self.assertEqual(briefing["counts"]["awaiting"], 1)

    def test_14_exam_scope_update_blocks_out_of_scope_unit(self):
        # 1) 시험범위를 M3-U1, M3-U3으로 축소
        scope_evt = {
            "event_id": "EVT-SCOPE-01",
            "timestamp": "2026-12-19T13:00:00+09:00",
            "type": "exam_scope_updated",
            "payload": {"unit_codes": ["M3-U1", "M3-U3"]},
        }
        r_scope = self.runner.process_event(scope_evt)
        self.assertEqual(r_scope["decision"], "SCOPE_UPDATED")
        self.assertEqual(r_scope["active_exam_scope"], ["M3-U1", "M3-U3"])

        # 2) 동일 시험범위 재수신 -> SILENT
        r_same = self.runner.process_event({**scope_evt, "event_id": "EVT-SCOPE-02"})
        self.assertEqual(r_same["decision"], "SILENT")
        self.assertEqual(r_same["reason_code"], "UNCHANGED_EXAM_SCOPE")

        # 3) 시험범위 밖 단원(M3-U4) 오답 알림 -> HOLD (OUT_OF_EXAM_SCOPE)
        out_evt = load_json(EVENTS / "05_high_track_reject_feedback.json", {})
        r_out = self.runner.process_event(out_evt)
        self.assertEqual(r_out["decision"], "HOLD")
        self.assertEqual(r_out["reason_code"], "OUT_OF_EXAM_SCOPE")

    def test_15_repeated_wrong_rotates_explanation_style_and_logs_note(self):
        from classpulse.homework_agent import build_homework_draft

        draft = build_homework_draft(
            self.store,
            student_id="STU-M3-MID-01",
            unit_code="M3-U3",
            target_difficulty="medium",
            problem_count=2,
            include_prerequisite=False,
        )
        self.assertTrue(draft["explanation_changed"])
        self.assertNotEqual(draft["explanation_style"], "step_by_step_hint")
        self.assertIn("설명 방식 전환", draft["explanation_note"])
        self.assertIn("설명 노트", draft["problems_markdown"])

    def test_16_too_many_pending_homeworks_holds_and_exam_d3_switches_to_review(self):
        # 1) PENDING 숙제 2건 누적 시 추가 출제 중단(HOLD)
        def _add_two_pending(row):
            row["active_homeworks"] = [
                {"homework_id": "HW-P1", "unit_code": "M3-U1", "status": "PENDING"},
                {"homework_id": "HW-P2", "unit_code": "M3-U2", "status": "PENDING"},
            ]
            return row

        self.store.update_student("STU-M3-MID-01", _add_two_pending)
        evt = load_json(EVENTS / "01_mid_track_repeat_wrong.json", {})
        r_hold = self.runner.process_event(evt)
        self.assertEqual(r_hold["decision"], "HOLD")
        self.assertEqual(r_hold["reason_code"], "TOO_MANY_PENDING_HOMEWORKS")

        # 2) 시험 D-3 이내 시 상반도 신규 심화 대신 기존 오답 복습(기본/medium)으로 전환
        d3_evt = {
            "event_id": "EVT-D3-REVIEW",
            "timestamp": "2026-12-19T14:00:00+09:00",
            "type": "grading_alert",
            "payload": {
                "student_id": "STU-M3-HIGH-01",
                "unit_code": "M3-U4",
                "exam_days_left": 2,
                "score": 75,
                "wrong_items": [{"question_no": 8, "concept_tag": "꼭짓점_평행이동"}],
            },
        }
        r_d3 = self.runner.process_event(d3_evt)
        self.assertEqual(r_d3["decision"], "AWAITING_APPROVAL")
        self.assertEqual(r_d3["proposed_assignment"]["target_category"], "기본")
        self.assertIn("시험 D-2 직전 모드", r_d3["proposed_assignment"]["difficulty_rationale"])

    def test_17_per_school_exam_scope_isolation(self):
        # SCH-A(민재·도윤)는 M3-U4 제외, SCH-B(서연)는 M3-U4 포함
        self.runner.process_event({
            "event_id": "EVT-SCH-A",
            "timestamp": "2026-12-19T16:00:00+09:00",
            "type": "exam_scope_updated",
            "payload": {"school_id": "SCH-A", "unit_codes": ["M3-U1", "M3-U3"]},
        })
        self.runner.process_event({
            "event_id": "EVT-SCH-B",
            "timestamp": "2026-12-19T16:00:00+09:00",
            "type": "exam_scope_updated",
            "payload": {"school_id": "SCH-B", "unit_codes": ["M3-U3", "M3-U4"]},
        })

        # SCH-A 학생(STU-M3-HIGH-01)의 M3-U4 오답 -> 범위 밖 HOLD
        r_a = self.runner.process_event(load_json(EVENTS / "05_high_track_reject_feedback.json", {}))
        self.assertEqual(r_a["decision"], "HOLD")
        self.assertEqual(r_a["reason_code"], "OUT_OF_EXAM_SCOPE")

        # SCH-B 학생(STU-M3-MID-01)의 M3-U4 오답 -> 정상 개입(AWAITING_APPROVAL)
        r_b = self.runner.process_event({
            "event_id": "EVT-SCH-B-U4",
            "timestamp": "2026-12-19T16:05:00+09:00",
            "type": "grading_alert",
            "payload": {
                "student_id": "STU-M3-MID-01",
                "unit_code": "M3-U4",
                "score": 65,
                "wrong_items": [{"question_no": 5, "concept_tag": "축의_방정식"}],
            },
        })
        self.assertEqual(r_b["decision"], "AWAITING_APPROVAL")

    def test_18_scope_notation_prior_plus_context_classifier(self):
        from classpulse.homework_agent import disambiguate_scope_notation

        # 중3 학생 + 단원 문맥 -> unit
        r_unit = disambiguate_scope_notation("쌤 시험범위 2-2 단원 인수분해까지래요", student_grade=3)
        self.assertEqual(r_unit["interpretation"], "unit")
        self.assertGreaterEqual(r_unit["p_unit"], 0.75)

        # 중3 학생이어도 "중2-2 선행" 문맥이면 -> grade_semester
        r_grade = disambiguate_scope_notation("저 중2-2 선행 도형의 닮음 하고 있어요", student_grade=3)
        self.assertEqual(r_grade["interpretation"], "grade_semester")
        self.assertGreaterEqual(r_grade["p_grade_semester"], 0.75)

        # 학년 미상(1학년) + 모호한 입력 -> 임계치 미만 HOLD
        r_hold = disambiguate_scope_notation("2-2까지래요", student_grade=1)
        self.assertEqual(r_hold["interpretation"], "HOLD")

    def test_19_textbook_mapping_resolves_scope_and_filters_problems(self):
        from classpulse.homework_agent import build_homework_draft, resolve_textbook_scope_units

        # SCH-A(비상교육) 학생 도윤이 "2-2"라고 말하면 M3-U1~M3-U3 및 해당 주제들로 매핑
        resolved = resolve_textbook_scope_units(self.store, "STU-M3-LOW-01", "2-2")
        self.assertEqual(resolved["textbook"], "비상교육")
        self.assertEqual(resolved["target_unit"], "M3-U3")
        self.assertEqual(resolved["included_units"], ["M3-U1", "M3-U2", "M3-U3"])
        self.assertIn("이차방정식의 활용", resolved["topics"])

        # 범위가 M3-U3만으로 제한되면 선수단원(M3-U2) 문제는 제외되고 M3-U3만 포함
        self.store.set_active_exam_scope(["M3-U3"], school_id="SCH-A")
        draft = build_homework_draft(self.store, "STU-M3-LOW-01", "M3-U3", "easy", 2, include_prerequisite=True)
        self.assertEqual(draft["included_units"], ["M3-U3"])

    def test_20_fair_unit_allocation_adapts_to_scope_changes(self):
        from classpulse.homework_agent import allocate_fair_unit_counts

        # 4개 단원, 22문항 -> 6, 6, 5, 5
        c4 = allocate_fair_unit_counts(["M3-U1", "M3-U2", "M3-U3", "M3-U4"], total_questions=22)
        self.assertEqual(sum(c4.values()), 22)
        self.assertLessEqual(max(c4.values()) - min(c4.values()), 1)

        # 범위 축소(2개 단원, 22문항) -> 11, 11
        c2 = allocate_fair_unit_counts(["M3-U1", "M3-U3"], total_questions=22)
        self.assertEqual(c2, {"M3-U1": 11, "M3-U3": 11})

    def test_21_school_reported_question_count_overrides_default(self):
        from classpulse.homework_agent import allocate_fair_unit_counts

        # 기본값(22)에서 SCH-A 학생이 "이번 시험 25문제래요" 보고 시 25로 고정
        res = self.runner.process_event({
            "event_id": "EVT-SCH-A-25Q",
            "timestamp": "2026-12-19T20:30:00+09:00",
            "type": "exam_scope_updated",
            "payload": {"school_id": "SCH-A", "unit_codes": ["M3-U1", "M3-U2", "M3-U3"], "total_questions": 25},
        })
        self.assertEqual(res["exam_total_questions"], 25)
        self.assertEqual(self.store.get_school_exam_question_count("SCH-A"), 25)
        self.assertEqual(self.store.get_school_exam_question_count("SCH-B"), 22)

        dist = allocate_fair_unit_counts(res["active_exam_scope"], total_questions=self.store.get_school_exam_question_count("SCH-A"))
        self.assertEqual(sum(dist.values()), 25)
        self.assertEqual(dist, {"M3-U1": 9, "M3-U2": 8, "M3-U3": 8})

    def test_22_auto_choose_balanced_total_when_not_fixed(self):
        from classpulse.homework_agent import allocate_fair_unit_counts

        # 3개 단원 + 고정값 없음 -> 24문항(8, 8, 8) 최대 균등 선택
        d3 = allocate_fair_unit_counts(["M3-U1", "M3-U2", "M3-U3"])
        self.assertEqual(d3, {"M3-U1": 8, "M3-U2": 8, "M3-U3": 8})

        # 4개 단원 + 고정값 없음 -> 24문항(6, 6, 6, 6) 최대 균등 선택
        d4 = allocate_fair_unit_counts(["M3-U1", "M3-U2", "M3-U3", "M3-U4"])
        self.assertEqual(d4, {"M3-U1": 6, "M3-U2": 6, "M3-U3": 6, "M3-U4": 6})

    def test_23_stuck_in_same_progress_stage_alerts_teacher_to_edit_branch(self):
        def _mark_stuck(row):
            row["unit_stats"]["M3-U3"]["solution_progress"] = "partial_setup"
            row["unit_stats"]["M3-U3"]["same_progress_streak"] = 3
            return row

        self.store.update_student("STU-M3-MID-01", _mark_stuck)
        res = self.runner.process_event(load_json(EVENTS / "01_mid_track_repeat_wrong.json", {}))
        self.assertEqual(res["decision"], "HOLD")
        self.assertEqual(res["reason_code"], "STUCK_IN_PROGRESS_STAGE")
        self.assertIn("새 풀이 분기 추가", res.get("suggested_options", []))


if __name__ == "__main__":
    unittest.main()
