#!/usr/bin/env python3
"""Aside(로그인된 브라우저)로 여는 사이트 실행기. 속도·상한·차단 기록은 pace.py가 맡는다.

  python3 collect/aside_run.py wanted "AI 엔지니어" >> 오늘/wanted.raw   # 검색어 하나 = 한 번 실행, 하루 8개
  python3 collect/aside_run.py jasoseol > 오늘/jasoseol.raw            # 하루 1회

- 실행 사이에는 사이트 잠금을 잡고 무작위 간격(10~20초)을 둔다.
- 스크립트가 "BLOCKED <이유>"를 내면 pace에 기록하고 멈춘다.
  - 403·429·비정상 접근이면 쉬는 기간을 둔다. 보안문자·자동화 감지는 사용자가 확인할 때까지 멈춘다.
- 원티드는 사용자가 실제로 지원하는 계정이라, 차단되면 지원 창구 하나를 잃는다.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pace

JS = {"wanted": "wanted_aside.js", "jasoseol": "jasoseol_aside.js"}


def main(site: str, kw: str = "") -> int:
    src = (Path(__file__).parent / JS[site]).read_text(encoding="utf-8").replace('"__KW__"', json.dumps(kw, ensure_ascii=False))
    script = pace.STATE / f"{site}_run.js"
    try:
        # 원티드는 검색어마다 따로 실행하므로 '하루 1번 수집' 대신 검색어 상한(8개)으로 막는다
        pace.begin(site, units=1 if site == "wanted" else 0, run=site != "wanted")
        with pace.turn(site):
            script.write_text(src, encoding="utf-8")
            out = subprocess.run(["aside", "repl", "--agent", "claude-code", "--title", f"{site} 수집", "--file", str(script)],
                                 capture_output=True, text=True).stdout
    except pace.Stop as e:
        print(e, file=sys.stderr)
        return 1
    for line in out.splitlines():
        if line.startswith("BLOCKED"):
            kind = "manual" if pace.MANUAL.search(line) else "timed"
            print(pace.block(site, kind, f"{kw} {line}".strip()), file=sys.stderr)
            return 2
    keep = ("KW", "ROW") if site == "wanted" else ("ROW",)
    sys.stdout.write("".join(l + "\n" for l in out.splitlines() if l.startswith(keep)))
    return 0


def selftest() -> None:
    """가짜 aside 출력으로: 429 → 쉬는 기간, 보안문자 → 수동, 정상 → 0."""
    import tempfile
    import types
    pace.STATE, pace.gap = Path(tempfile.mkdtemp()), lambda s: 0
    for out, want in (("BLOCKED HTTP 429", "timed"), ("BLOCKED 보안문자", "manual"), ("ROW\t1\tx", None)):
        for f in pace.STATE.glob("*.json"):
            f.unlink()
        (pace.STATE / "jasoseol.manual").unlink(missing_ok=True)
        subprocess.run = lambda *a, **k: types.SimpleNamespace(stdout=out + "\n")
        code = main("jasoseol")
        got = "manual" if (pace.STATE / "jasoseol.manual").exists() else ("timed" if pace.load("jasoseol").get("rest_until") else None)
        assert (got, code) == (want, 0 if want is None else 2), (out, got, code)
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
        sys.exit()
    if len(a) == 2 and a[0] == "wanted" or a == ["jasoseol"]:
        sys.exit(main(*a))
    sys.exit(__doc__)
