"""Local scenario replay. No model or external messaging credentials required."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from classpulse.balance import evaluate_pack
from classpulse.pipeline import save_json


def main():
    pack = json.loads((ROOT / "data/academy/middle3_2026.json").read_text(encoding="utf-8"))
    output = ROOT / "outputs/middle3_2026"
    for scope in pack["scopes"]:
        report = evaluate_pack(pack, scope["version"])
        save_json(output / f"scope_v{scope['version']}_report.json", report)
        lines = [f"# 중3 1학기 수학 — 범위 v{scope['version']}", "", pack["provenance"], "", "교사 검토 전 초안 / 외부 발송 없음", "", f"검토 완료 목표: {report['ready_deadline']}", "", "## 문제", ""]
        questions = {q["id"]: q for q in pack["questions"]}
        for number, qid in enumerate(report["included_question_ids"], 1):
            lines.extend([f"{number}. [{qid}, {questions[qid]['points']}점] {questions[qid]['stem']}", ""])
        lines.extend(["## 정답·해설 (교사용)", ""])
        for qid in report["included_question_ids"]:
            lines.extend([f"- {qid}: {questions[qid]['answer']} — {questions[qid]['explanation']}", ""])
        lines.extend(["## 경고 및 제외 근거", "", "```json", json.dumps({"excluded": report["excluded"], "warnings": report["warnings"]}, ensure_ascii=False, indent=2), "```", ""])
        (output / f"scope_v{scope['version']}_worksheet.md").write_text("\n".join(lines), encoding="utf-8")
        print(f"scope_v{scope['version']}: {report['balance_status']}, questions={len(report['included_question_ids'])}, warnings={len(report['warnings'])}")


if __name__ == "__main__":
    main()
