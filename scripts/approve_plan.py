import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[2] not in {"approve", "reject", "cancel"}:
        print("usage: python scripts/approve_plan.py PLAN-MATH-MID-2027-01-1 approve|reject|cancel")
        return 2
    plan_id, action = sys.argv[1:]
    draft_path = ROOT / "outputs" / "drafts" / f"{plan_id}.json"
    if not draft_path.exists():
        print(f"not found: {draft_path}")
        return 1
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    if action == "approve":
        catalog_path = ROOT / "data" / "academy" / "question_catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        by_id = {q["question_id"]: q for q in catalog.get("questions", [])}
        question_ids = [qid for item in draft.get("work_plan", {}).get("student_practice_sets", []) for qid in item.get("derived_question_ids", [])]
        unverified = [qid for qid in question_ids if not (by_id.get(qid, {}).get("scope_verified") and by_id.get(qid, {}).get("answer_verified"))]
        if unverified:
            print(json.dumps({"plan_id": plan_id, "approval": "HOLD", "blocked_reason": "UNVERIFIED_DERIVED_QUESTIONS", "question_ids": unverified}, ensure_ascii=False))
            return 1
    draft["approval"] = {"approve": "APPROVED", "reject": "REJECTED", "cancel": "CANCELLED"}[action]
    draft["approval_at"] = datetime.now(timezone.utc).isoformat()
    draft_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log_path = ROOT / "outputs" / "logs" / "approval_history.json"
    history = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    history.append({"plan_id": plan_id, "action": action, "actor": "lead_teacher", "at": draft["approval_at"]})
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ledger_path = ROOT / "outputs" / "logs" / "execution_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else []
    ledger.append({"event_type": "HITL_DECISION", "plan_id": plan_id, "action": action, "actor": "lead_teacher", "at": draft["approval_at"], "result_status": draft["approval"]})
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if action == "approve":
        kakao_dir = ROOT / "outputs" / "notifications" / "kakao"
        kakao_dir.mkdir(parents=True, exist_ok=True)
        payload = {"plan_id": plan_id, "status": "SENT_SIMULATED", "requires_teacher_approval": False, "message": "승인된 시험 대비 연습 세트를 확인해 주세요."}
        (kakao_dir / f"{plan_id}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if action == "cancel":
        kakao_path = ROOT / "outputs" / "notifications" / "kakao" / f"{plan_id}.json"
        if kakao_path.exists():
            payload = json.loads(kakao_path.read_text(encoding="utf-8"))
            payload["status"] = "CANCELLED"
            payload["cancelled_at"] = draft["approval_at"]
            kakao_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"plan_id": plan_id, "approval": draft["approval"], "kakao_called": action == "approve", "cancel_recorded": action == "cancel"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
