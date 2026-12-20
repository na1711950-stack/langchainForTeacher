from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.tools import StructuredTool, tool

from .pipeline import DATA, build_work_plan, load_json, save_json, _risk_units


def _tool_bundle() -> dict[str, StructuredTool]:
    @tool
    def get_exam_scope(exam_id: str) -> dict[str, Any]:
        """Read the normalized school math exam scope."""
        exam = load_json(DATA / "exam_scope.json", {})
        return exam if exam.get("exam_id") == exam_id else {"error": "EXAM_NOT_FOUND"}

    @tool
    def search_drive_exam_materials(school_id: str, subject: str) -> list[dict[str, Any]]:
        """Read candidate Google Drive materials for a school and subject."""
        rows = load_json(DATA / "drive_catalog.json", [])
        return [row for row in rows if row.get("school_id") == school_id and row.get("subject") == subject]

    @tool
    def read_drive_question_catalog(exam_id: str) -> dict[str, Any]:
        """Read extracted question metadata linked to an exam."""
        catalog = load_json(DATA / "question_catalog.json", {"questions": []})
        return {"exam_id": exam_id, "questions": catalog.get("questions", [])}

    @tool
    def get_student_state(school_id: str) -> dict[str, Any]:
        """Read students and math progress for one school."""
        students = [s for s in load_json(DATA / "students.json", []) if s.get("school_id") == school_id]
        progress = [p for p in load_json(DATA / "unit_progress.json", []) if any(s["student_id"] == p["student_id"] for s in students)]
        return {"students": students, "progress": progress}

    @tool
    def check_middle3_balance(scope_version: int = 1) -> dict[str, Any]:
        """Read the 2026 grade-3 semester-1 demo and check scope and question balance. No sending."""
        from .balance import evaluate_pack
        return evaluate_pack(load_json(DATA / "middle3_2026.json", {}), scope_version)

    return {item.name: item for item in [get_exam_scope, search_drive_exam_materials, read_drive_question_catalog, get_student_state, check_middle3_balance]}


def build_deep_agent(model: str | None = None):
    """Build the real Deep Agents graph using the same read-only tool contract."""
    from deepagents import create_deep_agent

    return create_deep_agent(
        model=model or "google_genai:gemini-2.5-flash",
        tools=list(_tool_bundle().values()),
        system_prompt=(
            "시험범위와 원문 자료를 먼저 읽어라. 실제 기출과 생성 변형문제를 구분하고 "
            "출처·범위·정답 근거를 남겨라. 시험 15일 전까지 개념 정리를 끝내고, "
            "시험 14일 전까지 문제 제작·조합·검토를 모두 완료하는 일정을 만들어라. "
            "2026년 중3 데모의 균형 검사는 check_middle3_balance를 호출하고 경고를 숨기지 마라. "
            "외부 발송은 하지 말고 총괄 선생님 승인 대기로 끝내라."
        ),
        name="classpulse-deep-agent",
    )


def run_langchain_replay(event: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    """Run the read-tools-to-result scene with LangChain tools and a replay trace.

    This deterministic path is the local substitute when the optional deepagents
    package or a model credential is unavailable; the tool contract is identical.
    """
    tools = _tool_bundle()
    trace: list[dict[str, Any]] = []

    def call(name: str, args: dict[str, Any]) -> Any:
        value = tools[name].invoke(args)
        trace.append({"tool": name, "args": args, "result_summary": _summary(value)})
        return value

    exam = call("get_exam_scope", {"exam_id": event["payload"]["exam_id"]})
    materials = call("search_drive_exam_materials", {"school_id": exam["school_id"], "subject": exam["subject"]})
    catalog = call("read_drive_question_catalog", {"exam_id": exam["exam_id"]})
    students = call("get_student_state", {"school_id": exam["school_id"]})
    risks = _risk_units(exam, students["progress"])
    work_plan = build_work_plan(exam, risks, catalog["questions"], load_json(DATA / "virtual_teachers.json", []), event["timestamp"])
    result = {"run_id": f"LC-{event['event_id']}", "agent": "ClassPulseDeepAgent", "execution_mode": "langchain_tool_replay", "decision": "PENDING_LEAD_REVIEW", "tool_calls": trace, "materials_found": len(materials), "students_found": len(students["students"]), "work_plan": work_plan, "references": ["exam_scope.json", "drive_catalog.json", "question_catalog.json", "students.json", "unit_progress.json"]}
    save_json(output_dir / "traces" / f"{result['run_id']}.json", result)
    save_json(output_dir / "practice_sets" / f"{work_plan['plan_id']}.json", work_plan)
    return result


def _summary(value: Any) -> dict[str, Any]:
    if isinstance(value, list):
        return {"type": "list", "count": len(value)}
    if isinstance(value, dict):
        return {"type": "object", "keys": sorted(value.keys())}
    return {"type": type(value).__name__}
