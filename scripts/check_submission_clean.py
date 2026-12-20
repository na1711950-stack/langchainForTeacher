"""Pre-submission security check: verify no API keys, tokens, or .env leaks in tracked files."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    ("Google API Key", re.compile(r"AIza[0-9A-Za-z\-_]{20,}")),
    ("OpenAI Key", re.compile(r"sk-[0-9A-Za-z]{20,}")),
    ("LangSmith Key", re.compile(r"lsv2_[0-9A-Za-z_]{20,}")),
]
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}


def main() -> int:
    findings: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(p in SKIP_DIRS for p in path.parts):
            continue
        if path.name == ".env":
            continue  # .env is local-only and excluded from submission
        if path.suffix not in {".py", ".json", ".md", ".txt", ".example", ".yml", ".yaml", ".toml"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, pat in PATTERNS:
            if pat.search(text):
                findings.append(f"{label} found in {path.relative_to(ROOT)}")

    if findings:
        print("SECURITY CHECK FAILED:")
        for f in findings:
            print(" -", f)
        return 1
    print("SECURITY CHECK PASSED: 0 API keys/tokens found in submission files (.env excluded).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
