"""Replay 2026 Middle-3 customized homework alerts with Deep Agents HITL approval."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.homework_agent import DEFAULT_STATE_DIR, HomeworkAgentRunner, HomeworkStateStore  # noqa: E402
from classpulse.pipeline import load_json  # noqa: E402


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if not os.getenv("LANGSMITH_API_KEY"):
        os.environ["LANGSMITH_TRACING"] = "false"


def run_golden_demo(model: str | None = None) -> list[dict]:
    if DEFAULT_STATE_DIR.exists():
        shutil.rmtree(DEFAULT_STATE_DIR)
    store = HomeworkStateStore(DEFAULT_STATE_DIR)
    runner = HomeworkAgentRunner(store=store, model=model)
    events_dir = ROOT / "events" / "m3_homework"
    records: list[dict] = []

    # 1. 중반 학생 반복 오답 -> 맞춤 2문항 생성 -> 강사 승인(approve)
    r1 = runner.process_event(load_json(events_dir / "01_mid_track_repeat_wrong.json", {}))
    records.append(r1)
    if r1["decision"] == "AWAITING_APPROVAL":
        records.append(runner.resolve_approval(r1["run_id"], "approve", reason="중반 맞춤 2문항 적합, 학생에게 부여 승인"))

    # 2. 만점 알림 -> 사전 필터 침묵(LLM 미호출)
    records.append(runner.process_event(load_json(events_dir / "02_perfect_score_silent.json", {})))

    # 3. 평소 정답률 높은 학생 1회 실수 -> Deep Agents 판단 침묵
    records.append(runner.process_event(load_json(events_dir / "03_single_careless_silent.json", {})))

    # 4. 이미 PENDING 숙제가 있는 하반 학생 동일 단원 오답 -> 사전 필터 중복 보류
    records.append(runner.process_event(load_json(events_dir / "04_active_homework_duplicate.json", {})))

    # 5. 상반 학생 심화 오답 -> 강사 거절(reject) + 규칙 학습 -> 후속 알림 시 규칙 자동 반영
    r5 = runner.process_event(load_json(events_dir / "05_high_track_reject_feedback.json", {}))
    records.append(r5)
    if r5["decision"] == "AWAITING_APPROVAL":
        records.append(
            runner.resolve_approval(
                r5["run_id"],
                "reject",
                reason="내신 직전이라 객관식/단답형 비중을 높이고(3:1) 1문항 핵심만 출제하세요",
                learned_rule={"type_weights": {"objective": 3, "constructed": 1}, "max_count": 1},
            )
        )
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
    r5b = runner.process_event(followup)
    records.append(r5b)
    if r5b["decision"] == "AWAITING_APPROVAL":
        records.append(runner.resolve_approval(r5b["run_id"], "approve", reason="거절 피드백 반영(서술형 제외·1문항) 확인 후 승인"))

    # 6. 하반 학생 이차방정식 오답 -> 선수단원(M3-U2) 포함 맞춤 문제 생성 -> 강사 정정(edit) 후 승인
    r6 = runner.process_event(load_json(events_dir / "06_low_track_prerequisite.json", {}))
    records.append(r6)
    if r6["decision"] == "AWAITING_APPROVAL":
        edited = {
            "title": "[하반 보완·강사수정] 가상학생 도윤 - 이차방정식 기초 + 인수분해 복습",
            "problem_count": 1,
        }
        records.append(runner.resolve_approval(r6["run_id"], "edit", reason="오늘 타 과목 숙제가 많아 1문항으로 축소 정정", edited_args=edited))

    # 7. 학생 체감 난이도 피드백("너무 어려움") -> 개념/하향 난이도 제안 -> 승인 후 반영(발송은 초안까지만)
    r7 = runner.process_event(load_json(events_dir / "07_student_too_hard_feedback.json", {}))
    records.append(r7)
    if r7["decision"] == "AWAITING_APPROVAL":
        r7_res = runner.resolve_approval(r7["run_id"], "approve", reason="학생 체감 난이도 반영해 개념(easy)으로 하향 승인")
        records.append(r7_res)
        # 직접 지시 없이는 발송 차단 확인
        records.append(runner.dispatch_external_message(r7["run_id"], channel="kakao", explicit_user_command=False))

    # 8~11. 학생 피드백 보류(HOLD) 4종: AI가 보류 사유·선택지 작성 후 사용자가 결정
    for hold_file, choice in (
        ("08_feedback_hold_floor_too_hard.json", "현 단계 유지"),
        ("09_feedback_hold_ceiling_too_easy.json", "강사 직접 문제 지정"),
        ("10_feedback_hold_ambiguous.json", "서술형만 제외하고 재출제"),
        ("11_feedback_hold_pending_conflict.json", "기존 PENDING 숙제 유지"),
        ("12_feedback_hold_missing_question.json", "학생에게 대상 문항 번호 재확인 요청"),
    ):
        rh = runner.process_event(load_json(events_dir / hold_file, {}))
        records.append(rh)
        if rh.get("decision") == "HOLD":
            records.append(runner.resolve_hold(rh["run_id"], choice))

    summary_lines = [
        "# 2026 중3 상·중·하 반 맞춤형 숙제 에이전트 실행 기록 요약",
        "",
        "| Run ID | 학생 | 단원 | 단계 | 판정 / 통제 상태 | LLM | 판단·난이도·보류 근거 |",
        "| :--- | :--- | :--- | :--- | :--- | :---: | :--- |",
    ]
    for rec in records:
        audit = rec.get("audit_reasoning", {})
        ctrl = audit.get("control_status") or rec.get("status") or rec.get("decision")
        why = str(audit.get("why_intervened_or_silent") or rec.get("reason") or "").replace("\n", " ")[:60]
        diff_why = str(audit.get("difficulty_rationale") or "").replace("\n", " ")[:45]
        note = f"{why} / {diff_why}".strip(" /")
        summary_lines.append(
            f"| {rec['run_id']} | {rec.get('student_id', '-')} | {rec.get('unit_code', '-')} | {rec.get('stage', rec.get('channel', '-'))} | **{rec.get('decision', rec.get('status'))}** ({ctrl}) | {rec.get('llm_called', '-')} | {note} |"
        )
    (DEFAULT_STATE_DIR / "SUMMARY.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    runner.build_teacher_briefing()
    return records


def main() -> None:
    _load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Replay 2026 Middle-3 customized homework events.")
    parser.add_argument("--demo", action="store_true", help="Run all 6+ golden scenarios into outputs/m3_homework/")
    parser.add_argument("--event", type=Path, help="Path to a single event JSON file")
    parser.add_argument("--decision", choices=["approve", "edit", "reject"], help="Auto-resolve HITL decision for --event")
    parser.add_argument("--reason", default="", help="Reason for edit or reject")
    parser.add_argument("--model", default=os.getenv("CLASSPULSE_MODEL") or None, help="Optional live LangChain model string")
    args = parser.parse_args()

    if args.demo or not args.event:
        records = run_golden_demo(model=args.model)
        print(json.dumps({"total_records": len(records), "summary_path": str(DEFAULT_STATE_DIR / "SUMMARY.md")}, ensure_ascii=False, indent=2))
        return

    runner = HomeworkAgentRunner(model=args.model)
    result = runner.process_event(load_json(args.event, {}))
    if result.get("decision") == "AWAITING_APPROVAL" and args.decision:
        result = runner.resolve_approval(result["run_id"], args.decision, reason=args.reason)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
