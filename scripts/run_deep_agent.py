import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.langchain_agent import build_deep_agent


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python scripts/run_deep_agent.py events/001_exam_scope_created.json")
        return 2
    model = os.getenv("CLASSPULSE_MODEL", "google_genai:gemini-2.5-flash")
    if not os.getenv("GOOGLE_API_KEY") and model.startswith("google_genai:"):
        print("GOOGLE_API_KEY is required for a real Deep Agents model run")
        return 1
    event = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    agent = build_deep_agent(model)
    prompt = {"event": event, "instruction": "자료를 조회하고 기출·예상문제 연습 세트, 가상 보조 선생님 업무표, 시험 14일 전 준비 일정과 근거를 구조화하라. 외부 발송은 하지 말고 승인 대기로 끝내라."}
    result = agent.invoke({"messages": [{"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}]})
    output = ROOT / "outputs" / "traces" / "deep_agent_live_result.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, default=str, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "output": str(output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
