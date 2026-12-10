#!/usr/bin/env python3
"""원티드 검색어 하나를 Aside로 읽는다. 하루 검색어 상한과 차단 기록을 지킨다.

  python3 collect/wanted_run.py "AI 엔지니어" >> 오늘/wanted.raw
  python3 collect/wanted_run.py --selftest

- 하루 8개까지(날짜별 카운트 파일). 넘으면 실행을 거부한다. 실패한 실행도 1개로 센다.
- wanted_aside.js가 "BLOCKED"를 출력하면 차단 기록 파일을 남기고 멈춘다.
  기록 파일이 있으면 사용자가 확인하고 지우기 전까지 다시 열지 않는다.
- 원티드는 사용자가 실제로 지원하는 계정이라, 차단되면 지원 창구 하나를 잃는다.
"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
from pathlib import Path

LIMIT = 8
STATE = Path.home() / "work/resume/scrapers/wanted-guard"
JS = Path(__file__).with_name("wanted_aside.js")


def refusal(used: int, blocked: str | None, limit: int = LIMIT) -> str | None:
    """실행하면 안 되는 이유. 괜찮으면 None."""
    if blocked is not None:
        return f"차단 기록 있음({blocked.strip()}). 사용자가 확인하고 {STATE}/blocked.txt를 지우기 전에는 열지 않음"
    if used >= limit:
        return f"오늘 검색어 {used}개를 이미 돌림. 하루 상한 {limit}개 → 거부"
    return None


def selftest() -> None:
    assert refusal(0, None) is None
    assert refusal(LIMIT - 1, None) is None
    assert "상한" in refusal(LIMIT, None)
    assert "차단" in refusal(0, "2026-12-11 HTTP 429")
    print("selftest ok")


def main(kw: str) -> int:
    today = datetime.date.today().isoformat()
    count_file, block_file = STATE / f"{today}.count", STATE / "blocked.txt"
    used = int(count_file.read_text()) if count_file.exists() else 0
    why = refusal(used, block_file.read_text() if block_file.exists() else None)
    if why:
        print(why, file=sys.stderr)
        return 1
    STATE.mkdir(parents=True, exist_ok=True)
    count_file.write_text(str(used + 1))

    script = STATE / "run.js"
    script.write_text(JS.read_text(encoding="utf-8").replace('"__KW__"', json.dumps(kw, ensure_ascii=False)), encoding="utf-8")
    out = subprocess.run(
        ["aside", "repl", "--agent", "claude-code", "--title", "원티드 수집", "--file", str(script)],
        capture_output=True, text=True,
    ).stdout
    for line in out.splitlines():
        if line.startswith("BLOCKED"):
            block_file.write_text(f"{today} {kw} {line}\n")
            print(f"원티드 차단 신호: {line} → 기록하고 멈춤 ({block_file})", file=sys.stderr)
            return 2
    sys.stdout.write("".join(l + "\n" for l in out.splitlines() if l.startswith(("KW", "ROW"))))
    print(f"오늘 {used + 1}/{LIMIT}개", file=sys.stderr)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) == 2:
        sys.exit(main(sys.argv[1]))
    else:
        sys.exit(__doc__)
