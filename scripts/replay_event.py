import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.pipeline import run_event


def main() -> int:
    if len(sys.argv) not in {2, 4} or (len(sys.argv) == 4 and sys.argv[2] != "--output-dir"):
        print("usage: python scripts/replay_event.py events/001_exam_scope_created.json [--output-dir outputs/runtime]")
        return 2
    if len(sys.argv) == 4:
        import classpulse.pipeline as pipeline
        pipeline.OUTPUTS = Path(sys.argv[3])
    event = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = run_event(event)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
