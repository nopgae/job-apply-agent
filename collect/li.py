#!/usr/bin/env python3
"""LinkedIn 공개 검색(jobs-guest, 로그인 없음). 하루 상한과 차단 기록을 지킨다.

  python3 collect/li.py "AI Engineer" "LLM" > out.tsv      → id 게시일 회사 제목 지역 키워드
  python3 collect/li.py --detail 4454155718 ... > det.tsv   → id 경력수준 고용형태 본문
  python3 collect/li.py --selftest

- 하루 검색어 6개, 요청 30회까지(날짜별 기록). 넘으면 요청하지 않고 멈춘다.
- HTTP 429(요청 과다)는 그날만 막는다(<날짜>.blocked). 재시도하지 않고, 다음 날 자동으로 다시 연다.
- 999·authwall·로그인 요구는 blocked.txt에 남기고, 사용자가 확인하고 지울 때까지 막는다.
- 검색어당 2쪽(20건), 요청 사이 8초.
"""
from __future__ import annotations

import datetime
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

KW_LIMIT, REQ_LIMIT = 6, 30
STATE = Path.home() / "work/resume/scrapers/linkedin-guard"
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
BASE = "https://www.linkedin.com/jobs-guest/jobs/api/"


class Stop(Exception):
    pass


def refusal(kw: int, req: int, blocked: str | None, new_kw: int = 0, day_blocked: str | None = None) -> str | None:
    """요청하면 안 되는 이유. 괜찮으면 None. new_kw는 이번에 새로 쓸 검색어 수."""
    if blocked is not None:
        return f"차단 기록 있음({blocked.strip()}). 사용자가 확인하고 {STATE}/blocked.txt를 지우기 전에는 요청하지 않음"
    if day_blocked is not None:
        return f"오늘 429 받음({day_blocked.strip()}). 내일 다시 엶"
    if kw + new_kw > KW_LIMIT:
        return f"오늘 검색어 {kw}개 사용, {new_kw}개 추가 시 하루 상한 {KW_LIMIT}개 초과 → 거부"
    if req >= REQ_LIMIT:
        return f"오늘 요청 {req}회 사용. 하루 상한 {REQ_LIMIT}회 → 멈춤"
    return None


def block_signal(status: int, final_url: str, body: str) -> str | None:
    """차단·로그인 요구 신호. 없으면 None."""
    if status in (429, 999):
        return f"HTTP {status}"
    if "authwall" in final_url or "authwall" in body[:5000]:
        return "authwall"
    if re.search(r"linkedin\.com/(uas/)?login|/checkpoint/", final_url):
        return "로그인 요구"
    return None


class Guard:
    def __init__(self, today: str | None = None) -> None:
        STATE.mkdir(parents=True, exist_ok=True)
        self.today = today or datetime.date.today().isoformat()
        self.file, self.block = STATE / f"{self.today}.json", STATE / "blocked.txt"
        self.day_block = STATE / f"{self.today}.blocked"
        self.n = json.loads(self.file.read_text()) if self.file.exists() else {"kw": 0, "req": 0}

    def check(self, new_kw: int = 0) -> None:
        read = lambda f: f.read_text() if f.exists() else None
        why = refusal(self.n["kw"], self.n["req"], read(self.block), new_kw, read(self.day_block))
        if why:
            raise Stop(why)

    def get(self, url: str) -> str:
        self.check()
        self.n["req"] += 1
        self.file.write_text(json.dumps(self.n))  # 요청 전에 센다: 실패한 요청도 1회
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20)
            status, final, body = r.status, r.geturl(), r.read().decode("utf8", "ignore")
        except urllib.error.HTTPError as e:
            status, final, body = e.code, url, ""
        sig = block_signal(status, final, body)
        if sig:
            f = self.day_block if sig == "HTTP 429" else self.block
            f.write_text(f"{self.today} {sig} {url}\n")
            raise Stop(f"LinkedIn 차단 신호: {sig} → 기록하고 멈춤 ({f})")
        if status != 200:
            raise Stop(f"HTTP {status}: {url}")
        time.sleep(8)
        return body


def g(p: str, c: str) -> str:
    m = re.search(p, c, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def search(guard: Guard, kws: list[str]) -> None:
    guard.check(new_kw=len(kws))
    seen: set[str] = set()
    for kw in kws:
        guard.n["kw"] += 1
        for start in (0, 10):
            q = urllib.parse.urlencode({"keywords": kw, "location": "Seoul, South Korea", "f_E": "1,2", "f_TPR": "r1209600", "start": start})
            cards = re.findall(r"<li>(.*?)</li>", guard.get(BASE + "seeMoreJobPostings/search?" + q), re.S)
            for c in cards:
                i = g(r'jobs/view/[^?"]*?-(\d+)\?', c)
                if i and i not in seen:
                    seen.add(i)
                    print("\t".join([i, g(r'datetime="([^"]+)"', c), g(r"base-search-card__subtitle.*?>\s*<a[^>]*>(.*?)<", c),
                                     g(r"base-search-card__title[^>]*>(.*?)<", c), g(r"job-search-card__location[^>]*>(.*?)<", c), kw]), flush=True)
            if len(cards) < 10:
                break


def detail(guard: Guard, ids: list[str]) -> None:
    for i in ids:
        a = guard.get(BASE + "jobPosting/" + i)
        crit = dict(re.findall(r'description__job-criteria-subheader">\s*(.*?)\s*<.*?criteria-text[^>]*>\s*(.*?)\s*<', a, re.S))
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", g(r'show-more-less-html__markup[^>]*>(.*?)</div>', a))))
        print("\t".join([i, crit.get("Seniority level", ""), crit.get("Employment type", ""), text]), flush=True)


def selftest() -> None:
    assert refusal(0, 0, None, new_kw=KW_LIMIT) is None
    assert "상한" in refusal(KW_LIMIT - 1, 0, None, new_kw=2)
    assert "상한" in refusal(0, REQ_LIMIT, None)
    assert "차단" in refusal(0, 0, "2026-12-11 authwall")
    assert "내일" in refusal(0, 0, None, day_blocked="2026-12-11 HTTP 429")
    # 429 기록은 그날 파일에만: 다음 날 Guard는 그 파일을 보지 않으므로 열림
    assert refusal(0, 0, None, day_blocked=None) is None
    assert "차단" in refusal(0, 0, "x 999", day_blocked="y 429")  # 영구 차단이 먼저
    global STATE
    import tempfile
    STATE = Path(tempfile.mkdtemp())
    (STATE / "2026-12-11.blocked").write_text("2026-12-11 HTTP 429 x")
    try:
        Guard("2026-12-11").check()
        raise AssertionError("429 받은 날은 막혀야 함")
    except Stop:
        pass
    Guard("2026-12-12").check()  # 다음 날은 열림
    (STATE / "blocked.txt").write_text("2026-12-12 authwall x")
    try:
        Guard("2026-12-13").check()
        raise AssertionError("authwall은 날이 바뀌어도 막혀야 함")
    except Stop:
        pass
    assert block_signal(429, "", "") == "HTTP 429" and block_signal(999, "", "") == "HTTP 999"
    assert block_signal(200, "https://www.linkedin.com/authwall?trk=x", "") == "authwall"
    assert block_signal(200, "https://www.linkedin.com/uas/login?session_redirect=x", "") == "로그인 요구"
    assert block_signal(200, BASE + "jobPosting/1", "<li>job</li>") is None
    print("selftest ok")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--selftest"]:
        selftest()
        sys.exit()
    if not args or args == ["--detail"]:
        sys.exit(__doc__)
    guard = Guard()
    try:
        detail(guard, args[1:]) if args[0] == "--detail" else search(guard, args)
    except Stop as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    finally:
        guard.file.write_text(json.dumps(guard.n))
        print(f"오늘 검색어 {guard.n['kw']}/{KW_LIMIT}, 요청 {guard.n['req']}/{REQ_LIMIT}", file=sys.stderr)
