#!/usr/bin/env python3
"""사이트별 속도 조절. 모든 수집 스크립트는 요청 전에 이 모듈을 거친다.

  python3 collect/pace.py              # 사이트별 오늘 사용량·쉬는 기간
  python3 collect/pace.py --selftest

규칙(~/work/leader/RULES.md '속도 조절', 2026-12-11 사용자):
- 한 사이트에는 한 번에 요청 하나(사이트별 잠금 파일). 요청 사이에는 무작위 간격을 둔다.
- 사이트마다 하루 요청 상한과 검색어 상한이 있다. 수집(검색 목록)은 사이트마다 하루 1번이다.
- 429·403·"비정상 접근"이 오면 그 사이트를 멈추고 재시도하지 않는다.
  - 쉬는 기간은 받은 날과 다음 날이다. 직전 차단이 7일 안이면 3일을 쉰다.
- 999·authwall·로그인 요구·보안문자는 <사이트>.manual 파일을 남긴다. 사용자가 확인하고 지울 때까지 멈춘다.
상태는 ~/work/resume/scrapers/pace/<사이트>.json에 둔다.
"""
from __future__ import annotations

import datetime
import fcntl
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

STATE = Path.home() / "work/resume/scrapers/pace"
# 사이트: (간격 최소초, 최대초, 하루 요청 상한, 하루 검색어 상한). None = 상한 없음
SITES: dict[str, tuple[int, int, int | None, int | None]] = {
    "linkedin": (45, 90, 20, 9),    # 공개 검색(jobs-guest). 검색 단위 = (검색어, 지역) 묶음. 12/15 사용자 결정으로 10·2 → 20·9
    "saramin": (8, 15, 40, None),
    "jobkorea": (8, 15, 40, None),
    "linkareer": (8, 15, 20, None),
    "wanted": (10, 20, None, 8),    # Aside. 검색어 하나 = 한 번 실행
    "jasoseol": (10, 20, 1, None),  # Aside. 하루 1회 실행
    "linkedin_auth": (10, 20, 40, 5),  # 로그인 Aside로 LinkedIn Jobs 읽기(12/17 리더). 공개 검색 "linkedin" 쉼과 따로
}
# 회사 채용 홈페이지처럼 개인 지원 내역이 드러나는 사이트는 git에 올리지 않는 sites.local.json에 둔다.
# 형식: {"사이트": [간격 최소초, 최대초, 하루 요청 상한, 하루 검색어 상한]} — sites.local.example.json 참고
LOCAL = Path(__file__).with_name("sites.local.json")
if LOCAL.exists():
    SITES.update({k: tuple(v) for k, v in json.loads(LOCAL.read_text(encoding="utf-8")).items()})
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
TIMED = re.compile(r"비정상적(인)? ?(접근|요청|이용)|요청이 너무 많|Too Many Requests|접근(이|을)? ?(제한|차단)", re.I)
MANUAL = re.compile(r"captcha|보안문자|로봇이 아닙니다|자동화된 (접근|요청|프로그램)", re.I)


class Stop(Exception):
    pass


def today() -> str:
    return datetime.date.today().isoformat()


def gap(site: str) -> float:
    lo, hi, _, _ = SITES[site]
    return random.uniform(lo, hi)


def rest_until(day: str, prev_blocks: list[str]) -> str:
    """쉬는 마지막 날(이날까지 쉼). 처음이면 받은 날+다음 날, 직전 차단이 7일 안이면 3일."""
    d = datetime.date.fromisoformat(day)
    recent = any(0 < (d - datetime.date.fromisoformat(p)).days <= 7 for p in prev_blocks)
    return (d + datetime.timedelta(days=2 if recent else 1)).isoformat()


def signal(status: int, url: str, body: str) -> tuple[str, str] | None:
    """('timed'|'manual', 이유) 또는 None. 본문은 script·태그를 뺀 글자만 본다(라이브러리 코드 오탐 방지)."""
    if status == 999:
        return "manual", "HTTP 999"
    if re.search(r"authwall|linkedin\.com/(uas/)?login|/checkpoint/", url):
        return "manual", "authwall·로그인 요구"
    if status in (403, 429):
        return "timed", f"HTTP {status}"
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body[:300000], flags=re.S)))
    if m := MANUAL.search(text):
        return "manual", m.group()
    if m := TIMED.search(text):
        return "timed", m.group()
    return None


def _path(site: str) -> Path:
    return STATE / f"{site}.json"


def load(site: str, day: str | None = None) -> dict:
    day = day or today()
    st = json.loads(_path(site).read_text()) if _path(site).exists() else {}
    if st.get("day") != day:  # 날이 바뀌면 사용량만 0으로
        st.update(day=day, req=0, units=0, runs=0)
    st.setdefault("blocks", [])
    return st


def save(site: str, st: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    _path(site).write_text(json.dumps(st, ensure_ascii=False))


def refusal(site: str, st: dict, units: int = 0, req: int = 0, run: bool = False) -> str | None:
    """지금 하면 안 되는 이유. 괜찮으면 None."""
    _, _, req_max, unit_max = SITES[site]
    manual = STATE / f"{site}.manual"
    if manual.exists():
        return f"{site}: 사용자 확인 필요({manual.read_text().strip()}). {manual}를 지우기 전에는 멈춤"
    if st.get("rest_until", "") >= st["day"]:
        return f"{site}: {st['rest_until']}까지 쉼(차단 기록 {', '.join(st['blocks'][-3:])})"
    if run and st["runs"] >= 1:
        return f"{site}: 오늘 수집을 이미 1번 함(하루 1번)"
    if unit_max is not None and st["units"] + units > unit_max:
        return f"{site}: 오늘 검색어 {st['units']}개 사용, +{units}개면 하루 상한 {unit_max}개 초과"
    if req_max is not None and st["req"] + req > req_max:
        return f"{site}: 오늘 요청 {st['req']}회 사용, 하루 상한 {req_max}회"
    return None


def begin(site: str, units: int = 0, run: bool = True) -> None:
    """수집 시작: 쉬는 중·상한이면 Stop. 검색어 수와 '오늘 수집 1번'을 기록한다."""
    st = load(site)
    if why := refusal(site, st, units=units, run=run):
        raise Stop(why)
    st["units"] += units
    st["runs"] += 1 if run else 0
    save(site, st)


def block(site: str, kind: str, reason: str, day: str | None = None) -> str:
    """차단 기록. 사람에게 보여 줄 문장을 돌려준다."""
    day = day or today()
    if kind == "manual":
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / f"{site}.manual").write_text(f"{day} {reason}\n")
        return f"{site}: {reason} → 사용자가 확인할 때까지 멈춤 ({STATE / f'{site}.manual'})"
    st = load(site, day)
    st["rest_until"] = rest_until(day, st["blocks"])
    st["blocks"] = (st["blocks"] + [day])[-10:]
    save(site, st)
    return f"{site}: {reason} → {st['rest_until']}까지 쉼"


@contextmanager
def turn(site: str):
    """사이트 잠금을 잡고, 지난 요청 뒤 무작위 간격을 채운 다음, 요청 1회를 센다."""
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"{site}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # 같은 사이트의 다른 실행은 여기서 기다림
        st = load(site)
        if why := refusal(site, st, req=1):
            raise Stop(why)
        time.sleep(max(0.0, st.get("last", 0) + gap(site) - time.time()))
        st["req"] += 1
        save(site, st)  # 요청 전에 센다: 실패한 요청도 1회
        try:
            yield
        finally:
            st = load(site)
            st["last"] = time.time()
            save(site, st)


def fetch(site: str, url: str, headers: dict | None = None, timeout: int = 20) -> str:
    """요청 1회. 차단 신호면 기록하고 Stop. 그 밖의 실패(404·500·연결)는 경고하고 빈 문자열."""
    with turn(site):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=timeout)
            status, final, body = r.status, r.geturl(), r.read().decode("utf8", "ignore")
        except urllib.error.HTTPError as e:
            status, final, body = e.code, url, ""
        except OSError as e:
            print(f"{site}: 연결 실패 {e} {url}", file=sys.stderr)
            return ""
    if sig := signal(status, final, body):
        raise Stop(block(site, *sig))
    if status != 200:
        print(f"{site}: HTTP {status} {url}", file=sys.stderr)
        return ""
    return body


def selftest() -> None:
    global STATE
    import tempfile
    STATE = Path(tempfile.mkdtemp())
    for site, (lo, hi, _, _) in SITES.items():  # 간격 범위
        assert all(lo <= gap(site) <= hi for _ in range(200)), site
    assert SITES["linkedin"][:2] == (45, 90) and SITES["saramin"][:2] == (8, 15) and SITES["wanted"][:2] == (10, 20)
    # 쉬는 기간: 처음 = 받은 날+다음 날, 7일 안 재발 = 3일, 8일 뒤면 다시 처음처럼
    assert rest_until("2026-12-11", []) == "2026-12-12"
    assert rest_until("2026-12-11", ["2026-12-08"]) == "2026-12-13"
    assert rest_until("2026-12-11", ["2026-12-03"]) == "2026-12-12"
    # 상한
    st = load("saramin", "2026-12-11")
    st["req"] = 39
    assert refusal("saramin", st, req=1) is None
    st["req"] = 40
    assert "상한" in refusal("saramin", st, req=1)
    st = load("linkedin", "2026-12-11")
    assert refusal("linkedin", st, units=9) is None and "상한" in refusal("linkedin", st, units=10)
    st["req"] = 19
    assert refusal("linkedin", st, req=1) is None
    st["req"] = 20
    assert "상한" in refusal("linkedin", st, req=1)
    st["req"] = 0
    st["runs"] = 1
    assert "1번" in refusal("linkedin", st, run=True)
    # 차단 → 쉬는 날에는 막히고 그다음 날 열림
    block("jobkorea", "timed", "HTTP 429", day="2026-12-11")
    assert "쉼" in refusal("jobkorea", load("jobkorea", "2026-12-12"))
    assert refusal("jobkorea", load("jobkorea", "2026-12-13")) is None
    block("jobkorea", "timed", "HTTP 403", day="2026-12-14")  # 7일 안 재발 → 3일
    assert load("jobkorea", "2026-12-14")["rest_until"] == "2026-12-16"
    # 수동 차단은 날이 바뀌어도 유지
    block("wanted", "manual", "captcha", day="2026-12-11")
    assert "사용자 확인" in refusal("wanted", load("wanted", "2027-01-01"))
    # 신호 분류: 공고 글자는 통과, 차단 화면은 잡힘
    assert signal(200, "https://x", "<li>업무 자동화 엔지니어 · 지원 자격 제한 없음</li>") is None
    assert signal(200, "https://x", "<script>grecaptcha.render()</script><p>공고</p>") is None
    assert signal(200, "https://x", "<p>비정상적인 접근이 감지되었습니다</p>")[0] == "timed"
    assert signal(200, "https://x", "<p>보안문자를 입력하세요</p>")[0] == "manual"
    assert signal(429, "https://x", "") == ("timed", "HTTP 429") and signal(403, "https://x", "")[0] == "timed"
    assert signal(999, "https://x", "")[0] == "manual"
    assert signal(200, "https://www.linkedin.com/authwall?trk=1", "")[0] == "manual"
    # linkedin_auth: 공개 검색 쉼과 따로 센다
    assert SITES["linkedin_auth"] == (10, 20, 40, 5)
    block("linkedin", "timed", "HTTP 429", day="2026-12-16")
    assert "쉼" in refusal("linkedin", load("linkedin", "2026-12-17"))
    st = load("linkedin_auth", "2026-12-17")
    assert refusal("linkedin_auth", st, req=1) is None
    assert refusal("linkedin_auth", st, units=5) is None and "상한" in refusal("linkedin_auth", st, units=6)
    st["req"] = 40
    assert "상한" in refusal("linkedin_auth", st, req=1)
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        for s in SITES:
            st = load(s)
            print(s, f"요청 {st['req']}/{SITES[s][2]}", f"검색어 {st['units']}/{SITES[s][3]}", f"수집 {st['runs']}",
                  refusal(s, st) or "열림", sep="\t")
