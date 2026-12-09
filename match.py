#!/usr/bin/env python3
"""공고 본문과 내 사실 원장(profile.md)을 Claude로 대조한다.

ANTHROPIC_API_KEY가 있으면 Claude API(SDK)로, 없으면 로그인된 Claude Code(`claude -p`)로 실행한다.

  python3 match.py 공고.txt [profile.md]      # 결과 JSON을 stdout으로
  python3 match.py --selftest                 # API 호출 없이 근거 검증 로직만 확인

모델이 "충족"이라고 한 항목은 근거 문장을 원장에서 그대로 인용해야 하고,
인용이 원장에 실제로 없으면 코드에서 "missing"으로 내린다 (지어낸 경험 차단).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

MODEL = "claude-opus-5-5"

SCHEMA = {
    "type": "object",
    "properties": {
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "kind": {"type": "string", "enum": ["required", "preferred"]},
                    "status": {"type": "string", "enum": ["met", "partial", "missing"]},
                    "evidence": {"type": "string"},
                },
                "required": ["text", "kind", "status", "evidence"],
                "additionalProperties": False,
            },
        },
        "blockers": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": ["requirements", "blockers", "summary"],
    "additionalProperties": False,
}

SYSTEM = """채용 공고의 자격요건·우대사항을 지원자의 사실 원장과 하나씩 대조한다.
- 공고에 적힌 요건을 빠짐없이 requirements에 옮긴다.
- status가 met 또는 partial이면 evidence에 원장의 문장을 글자 그대로 한 구절 인용한다. 요약하거나 고쳐 쓰지 않는다.
- 원장에 근거가 없으면 status는 missing, evidence는 빈 문자열이다. 추측으로 채우지 않는다.
- blockers에는 지원 자체를 막는 조건(경력 연수, 학위, 근무지 등)만 적는다.
- summary는 한국어 두 문장 이내."""


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def verify(result: dict, profile: str) -> dict:
    """인용이 원장에 없으면 missing으로 내리고, 요건 충족 비율을 계산한다."""
    flat = norm(profile)
    for r in result["requirements"]:
        if r["status"] != "missing" and (not r["evidence"] or norm(r["evidence"]) not in flat):
            r["status"], r["evidence"], r["downgraded"] = "missing", "", True
    req = [r for r in result["requirements"] if r["kind"] == "required"]
    score = {"met": 1.0, "partial": 0.5, "missing": 0.0}
    result["required_fit"] = round(sum(score[r["status"]] for r in req) / len(req), 2) if req else None
    return result


def match(posting: str, profile: str) -> dict:
    prompt = f"<profile>\n{profile}\n</profile>\n\n<posting>\n{posting}\n</posting>"
    if not os.environ.get("ANTHROPIC_API_KEY"):
        # API 키 없이 각자의 Claude Code 구독 로그인으로 실행
        run = subprocess.run(["claude", "-p", "--output-format", "json", "--system-prompt", SYSTEM,
                              "--json-schema", json.dumps(SCHEMA)], input=prompt, capture_output=True, text=True)
        out = json.loads(run.stdout) if run.returncode == 0 else {}
        if out.get("is_error", True) or "structured_output" not in out:
            raise SystemExit(f"claude -p 실패: {(run.stderr or run.stdout)[:300]}")
        return verify(out["structured_output"], profile)

    import anthropic  # 여기서 불러와 --selftest는 패키지 없이도 돈다

    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY 또는 `ant auth login`
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # 분류기가 거절하면 서버가 다른 모델로 다시 실행
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason != "end_turn":
        raise SystemExit(f"응답이 끝까지 오지 않음: stop_reason={response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    return verify(json.loads(text), profile)


def selftest() -> None:
    profile = "공공 API의 차량 공매 결과를 MySQL에 모았다.\nMCP 서버를 만들어 Claude Code에 연결했다."
    out = verify({"requirements": [
        {"text": "DB 경험", "kind": "required", "status": "met", "evidence": "차량 공매 결과를  MySQL에 모았다"},
        {"text": "Kubernetes", "kind": "required", "status": "met", "evidence": "쿠버네티스 클러스터를 운영했다"},
        {"text": "MCP", "kind": "preferred", "status": "partial", "evidence": ""},
    ], "blockers": [], "summary": ""}, profile)
    r = out["requirements"]
    assert r[0]["status"] == "met"            # 공백만 다른 인용은 통과
    assert r[1]["status"] == "missing" and r[1]["downgraded"]  # 원장에 없는 인용은 내림
    assert r[2]["status"] == "missing"        # 인용 없는 충족 주장도 내림
    assert out["required_fit"] == 0.5
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) in (2, 3):
        profile_path = Path(sys.argv[2] if len(sys.argv) == 3 else Path(__file__).parent / "profile.md")
        print(json.dumps(match(Path(sys.argv[1]).read_text(encoding="utf-8"), profile_path.read_text(encoding="utf-8")),
                         ensure_ascii=False, indent=2))
    else:
        sys.exit(__doc__)
