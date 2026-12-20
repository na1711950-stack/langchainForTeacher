import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.langchain_agent import run_langchain_replay


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: python scripts/replay_langchain_agent.py events/001_exam_scope_created.json outputs/langchain_demo")
        return 2
    event = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = run_langchain_replay(event, Path(sys.argv[2]))
    print(json.dumps({"run_id": result["run_id"], "decision": result["decision"], "tool_count": len(result["tool_calls"]), "practice_plan": result["work_plan"]["plan_id"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
