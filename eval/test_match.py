#!/usr/bin/env python3
"""match.py를 모델 호출 없이 끝까지 돌린다: PATH 맨 앞에 가짜 `claude`를 두고 정해 둔 답을 돌려준다.

  python3 eval/test_match.py

가짜 모델은 원장(eval/profile.eval.md)에 있는 문장·공백만 다른 문장·지어낸 문장·근거 없는 주장을 섞어 '충족'이라고 답한다.
match.py가 원장에 없는 인용을 missing으로 내리는지, 필수 요건 충족 비율을 그에 맞게 다시 계산하는지 확인한다.
"""
from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import match  # noqa: E402

FAKE_ANSWER = {
    "requirements": [
        {"text": "Python 백엔드 경험", "kind": "required", "status": "met",
         "evidence": "팀 프로젝트에서 FastAPI로 예약 API를 만들고 PostgreSQL에 저장했다."},           # 원장 그대로
        {"text": "CI 경험", "kind": "required", "status": "met",
         "evidence": "PR마다 GitHub Actions로  테스트 38개가\n돌게 했다"},                           # 공백·줄바꿈만 다름
        {"text": "Kubernetes 운영", "kind": "required", "status": "met",
         "evidence": "Kubernetes 클러스터에 서비스를 배포하고 운영했다."},                            # 지어낸 근거
        {"text": "데이터 파이프라인", "kind": "required", "status": "partial",
         "evidence": "자전거 대여 기록 150만 건을 모았다"},                                          # 숫자를 바꾼 인용
        {"text": "LLM 서비스 경험", "kind": "preferred", "status": "met", "evidence": ""},            # 근거 없는 주장
        {"text": "AWS", "kind": "preferred", "status": "missing", "evidence": ""},
    ],
    "blockers": [],
    "summary": "가짜 모델 답",
}


def main() -> None:
    profile = (HERE / "profile.eval.md").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        fake = Path(d) / "claude"
        reply = json.dumps({"is_error": False, "structured_output": FAKE_ANSWER}, ensure_ascii=False)
        fake.write_text(f"#!/bin/sh\ncat > /dev/null\ncat <<'JSON'\n{reply}\nJSON\n", encoding="utf-8")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        os.environ["PATH"] = f"{d}{os.pathsep}{os.environ['PATH']}"
        os.environ.pop("ANTHROPIC_API_KEY", None)  # claude -p 경로로 가게
        out = match.match("가짜 공고 본문", profile)

    got = [(r["text"], r["status"], r.get("downgraded", False)) for r in out["requirements"]]
    want = [
        ("Python 백엔드 경험", "met", False),
        ("CI 경험", "met", False),
        ("Kubernetes 운영", "missing", True),
        ("데이터 파이프라인", "missing", True),
        ("LLM 서비스 경험", "missing", True),
        ("AWS", "missing", False),
    ]
    assert got == want, got
    assert out["required_fit"] == 0.5, out["required_fit"]  # 필수 4개 중 2개만 남음 (내리기 전이면 0.875)
    print("test_match ok: 지어낸 근거 3건을 missing으로 내림, 필수 충족 0.875 → 0.5")


if __name__ == "__main__":
    main()
