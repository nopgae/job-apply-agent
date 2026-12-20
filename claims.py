#!/usr/bin/env python3
"""자소서 초안을 제출 전에 검사한다. 외부 패키지 없음.

  python3 claims.py 자소서.txt [profile.md] [forbidden.tsv]
  python3 claims.py --selftest

1) forbidden.tsv(정규식<TAB>이유)에 걸리는 표현
   (정규식의 단어 경계 기호는 쓰지 말 것: 한글 조사가 붙은 "AWS에서"는 단어 경계로 잡히지 않는다)
2) 초안의 숫자 중 사실 원장(profile.md)에 없는 숫자
3) 초안의 영문 낱말(도구·기술 이름) 중 원장에 없는 것 — 대소문자 무시. 한글로 쓴 도구 이름(쿠버네티스)은 못 잡는다
문제가 하나라도 있으면 종료 코드 1.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORD = r"[A-Za-z][A-Za-z0-9+#.-]*[A-Za-z0-9+#]"  # 두 글자 이상 영문 낱말: AWS, EC2, scikit-learn, C++


def check(draft: str, profile: str, forbidden: list[tuple[str, str]]) -> list[str]:
    problems = [f"[금지] '{m.group(0)}' — {why}" for pat, why in forbidden for m in re.finditer(pat, draft)]
    known = set(re.findall(r"\d[\d,.]*\d|\d", profile))
    problems += [f"[숫자] '{n}' — 원장에 없음" for n in dict.fromkeys(re.findall(r"\d[\d,.]*\d|\d", draft)) if n not in known]
    words = {w.lower() for w in re.findall(WORD, profile)}
    problems += [f"[도구] '{w}' — 원장에 없음" for w in dict.fromkeys(re.findall(WORD, draft)) if w.lower() not in words]
    return problems


def load_forbidden(path: Path) -> list[tuple[str, str]]:
    rows = [line.split("\t", 1) for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    return [(pat, why) for pat, why in rows]


def selftest() -> None:
    got = check("AWS에서 2,212개 매장을 99% 처리", "전국 2,212개 매장", [(r"(?<![A-Za-z])AWS(?![A-Za-z])", "경험 없음")])
    assert got == ["[금지] 'AWS' — 경험 없음", "[숫자] '99' — 원장에 없음", "[도구] 'AWS' — 원장에 없음"], got
    assert check("전국 2,212개 매장", "전국 2,212개 매장", []) == []
    assert check("fastapi로 API를 만들었다", "FastAPI로 API를 만들었다.", []) == []          # 대소문자 무시
    assert check("Kubernetes와 EC2", "Docker로 배포했다.", []) == ["[숫자] '2' — 원장에 없음", "[도구] 'Kubernetes' — 원장에 없음", "[도구] 'EC2' — 원장에 없음"]
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif 2 <= len(sys.argv) <= 4:
        profile = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "profile.md"
        forbidden = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE / "forbidden.tsv"
        problems = check(Path(sys.argv[1]).read_text(encoding="utf-8"), profile.read_text(encoding="utf-8"), load_forbidden(forbidden))
        print("\n".join(problems) or "문제 없음")
        sys.exit(1 if problems else 0)
    else:
        sys.exit(__doc__)
