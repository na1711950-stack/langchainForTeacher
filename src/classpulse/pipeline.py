from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "academy"
OUTPUTS = ROOT / "outputs"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical_exam_key(exam: dict[str, Any], scope_units: list[dict[str, Any]]) -> str:
    units = ",".join(sorted(unit["unit_id"] for unit in scope_units))
    return f"{exam['school_id']}:{exam['subject']}:{exam['exam_date']}:{units}"


def _risk_units(exam: dict[str, Any], progress: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    scope = {unit["unit_id"]: unit for unit in exam["scope_units"]}
    by_student: dict[str, list[dict[str, Any]]] = {}
    for row in progress:
        if row["unit_id"] not in scope:
            continue
        if row.get("status") == "NOT_STARTED" or (row.get("correct_rate") is not None and row["correct_rate"] < 0.6):
            priority = scope[row["unit_id"]]["priority"]
            risk = 2 if row.get("status") == "NOT_STARTED" else 1
            by_student.setdefault(row["student_id"], []).append({**row, "scope_priority": priority, "risk_score": risk})
    for rows in by_student.values():
        rows.sort(key=lambda row: (-row["risk_score"], row["scope_priority"]))
    return by_student


def _question_sets(exam: dict[str, Any], risk_units: dict[str, list[dict[str, Any]]], questions: list[dict[str, Any]]) -> dict[str, dict[str, list[str]]]:
    result: dict[str, dict[str, list[str]]] = {}
    for student_id, units in risk_units.items():
        unit_ids = {unit["unit_id"] for unit in units}
        past = [q["question_id"] for q in questions if q.get("origin") == "past_question" and q.get("unit_id") in unit_ids and q.get("scope_verified")]
        derived = [q["question_id"] for q in questions if q.get("origin") == "derived_question" and q.get("unit_id") in unit_ids]
        result[student_id] = {"past_question_ids": past, "derived_question_ids": derived}
    return result


def _next_weekday(start: date, offset: int) -> date:
    current = start
    seen = 0
    while seen < offset:
        current += timedelta(days=1)
        if current.weekday() < 5:
            seen += 1
    return current


def build_work_plan(exam: dict[str, Any], risk_units: dict[str, list[dict[str, Any]]], questions: list[dict[str, Any]], virtual_teachers: list[dict[str, Any]], event_timestamp: str) -> dict[str, Any]:
    start = datetime.fromisoformat(event_timestamp).date()
    exam_day = date.fromisoformat(exam["exam_date"])
    problem_prep_start = start
    concept_review_end = exam_day - timedelta(days=15)
    problem_prep_deadline = exam_day - timedelta(days=14)
    review_deadline = problem_prep_deadline
    question_map = {q["question_id"]: q for q in questions}
    sets = _question_sets(exam, risk_units, questions)
    tasks: list[dict[str, Any]] = []
    task_no = 1
    for student_id, units in risk_units.items():
        for unit in units:
            past = [qid for qid in sets[student_id]["past_question_ids"] if question_map[qid].get("unit_id") == unit["unit_id"]]
            derived = [qid for qid in sets[student_id]["derived_question_ids"] if question_map[qid].get("unit_id") == unit["unit_id"]]
            tasks.append({"task_id": f"TASK-{task_no:03d}", "type": "past_exam_curation", "owner_teacher_id": "TEACHER-002", "student_id": student_id, "unit_id": unit["unit_id"], "priority": "P0" if unit["risk_score"] == 2 else "P1", "inputs": past, "due_date": _next_weekday(start, task_no - 1).isoformat(), "status": "ASSIGNED"})
            task_no += 1
            tasks.append({"task_id": f"TASK-{task_no:03d}", "type": "derived_question_creation", "owner_teacher_id": "TEACHER-003", "student_id": student_id, "unit_id": unit["unit_id"], "priority": "P0" if unit["risk_score"] == 2 else "P1", "inputs": past, "outputs": derived, "due_date": _next_weekday(start, task_no - 1).isoformat(), "status": "ASSIGNED"})
            task_no += 1
    latest_due = max((date.fromisoformat(task["due_date"]) for task in tasks), default=start)
    emergency = start > problem_prep_deadline or latest_due > problem_prep_deadline
    return {"plan_id": f"PLAN-{exam['exam_id']}-{exam['scope_version']}", "exam_id": exam["exam_id"], "school_id": exam["school_id"], "exam_date": exam["exam_date"], "principle": "문제 제작·조합·검토는 시험 14일 전까지 완료", "schedule": {"concept_review_end": concept_review_end.isoformat(), "problem_prep_start": problem_prep_start.isoformat(), "problem_prep_deadline": problem_prep_deadline.isoformat(), "review_deadline": review_deadline.isoformat(), "status": "EMERGENCY" if emergency else "ON_TRACK", "alerts": ([{"type": "EMERGENCY_SCHEDULE_ALERT", "reason": "시험 14일 전까지 문제 제작·조합·검토를 완료할 수 없음", "deadline": problem_prep_deadline.isoformat()}] if emergency else [])}, "tasks": tasks, "student_practice_sets": [{"student_id": sid, **sets[sid], "status": "PENDING_LEAD_REVIEW"} for sid in sorted(sets)]}


def run_event(event: dict[str, Any]) -> dict[str, Any]:
    exam = load_json(DATA / "exam_scope.json", {})
    students = load_json(DATA / "students.json", [])
    progress = load_json(DATA / "unit_progress.json", [])
    catalog = load_json(DATA / "question_catalog.json", {"questions": []})
    virtual_teachers = load_json(DATA / "virtual_teachers.json", [])
    ledger_path = OUTPUTS / "logs" / "execution_ledger.json"
    ledger = load_json(ledger_path, [])
    key = canonical_exam_key(exam, exam.get("scope_units", []))
    if any(row.get("canonical_exam_key") == key and row.get("decision") in {"PROCESS", "PENDING_LEAD_REVIEW"} for row in ledger):
        result = {"run_id": "RUN-SILENT-DUPLICATE", "event_id": event["event_id"], "decision": "SILENT", "blocked_reason": "DUPLICATE_EXAM_SCOPE", "canonical_exam_key": key}
        ledger.append(result)
        save_json(ledger_path, ledger)
        return result
    risks = _risk_units(exam, progress)
    plan = build_work_plan(exam, risks, catalog.get("questions", []), virtual_teachers, event["timestamp"])
    run_id = "RUN-" + hashlib.sha1(event["event_id"].encode()).hexdigest()[:8].upper()
    result = {"run_id": run_id, "event_id": event["event_id"], "decision": "PENDING_LEAD_REVIEW", "canonical_exam_key": key, "students_considered": [s["student_id"] for s in students if s.get("school_id") == exam["school_id"]], "risk_units": risks, "work_plan": plan, "references": ["exam_scope.json", "unit_progress.json", "question_catalog.json", "virtual_teachers.json"], "tool_calls": ["get_exam_scope", "search_drive_exam_materials", "extract_questions_from_material", "match_questions_to_scope", "build_practice_set"], "approval": "PENDING"}
    ledger.append({"run_id": run_id, "event_id": event["event_id"], "canonical_exam_key": key, "decision": result["decision"], "references": result["references"], "tool_calls": result["tool_calls"]})
    save_json(ledger_path, ledger)
    save_json(OUTPUTS / "drafts" / f"{plan['plan_id']}.json", result)
    save_json(OUTPUTS / "practice_sets" / f"{plan['plan_id']}.json", plan)
    return result
