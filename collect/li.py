#!/usr/bin/env python3
"""LinkedIn 공개 검색(jobs-guest, 로그인 없음). 속도·상한·차단 기록은 pace.py가 맡는다.

  python3 collect/li.py "Associate" "New Grad" > out.tsv
  python3 collect/li.py --pages 1 "Junior" --location "United States" "AI Engineer visa sponsorship" > out.tsv
  python3 collect/li.py --detail 4454155718 ... > det.tsv   → id 경력수준 고용형태 본문
  python3 collect/li.py --selftest                          → 네트워크 없이 인자·URL 확인

- 검색 출력: id 게시일 회사 제목 공고지역 검색어 검색지역.
- `--location "<지역>"`은 그 뒤에 오는 검색어에 붙는다. 처음 기본값은 "Seoul, South Korea"다.
  (검색어, 지역) 묶음 하나가 검색 단위 1이다.
- `--pages N`(1–2, 기본 1)은 묶음마다 읽을 쪽 수다. 한 쪽은 10건, 요청 1회다.
- 하루 검색 단위 9·요청 20, 요청 사이 45~90초(pace.SITES["linkedin"]).
- 인자가 없거나, 모르는 '-' 옵션이거나, '-'로 시작하는 검색어면 요청 0으로 거절한다(12/15 '-h' 사고).
- 429는 쉬는 기간(받은 날+다음 날, 7일 안 재발이면 3일). 999·authwall·로그인 요구는 사용자가 지울 때까지 멈춘다.
"""
from __future__ import annotations

import html
import re
import sys
import urllib.parse

import pace

BASE = "https://www.linkedin.com/jobs-guest/jobs/api/"
DEFAULT_LOCATION = "Seoul, South Korea"


def g(p: str, c: str) -> str:
    m = re.search(p, c, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def parse(args: list[str]) -> tuple[list[tuple[str, str]], int]:
    """검색 인자 → ([(검색어, 지역)], 쪽 수). 잘못되면 ValueError(요청 전에)."""
    pairs: list[tuple[str, str]] = []
    loc, pages, i = DEFAULT_LOCATION, 1, 0
    while i < len(args):
        a = args[i]
        if a in ("--location", "--pages"):
            if i + 1 >= len(args) or not args[i + 1].strip() or args[i + 1].startswith("-"):
                raise ValueError(f"{a} 뒤에 값이 없음")
            if a == "--location":
                loc = args[i + 1].strip()
            elif not args[i + 1].isdigit() or not 1 <= int(args[i + 1]) <= 2:
                raise ValueError("--pages는 1 또는 2")
            else:
                pages = int(args[i + 1])
            i += 2
            continue
        if a.startswith("-"):
            raise ValueError(f"모르는 옵션이거나 '-'로 시작하는 검색어: {a!r}")
        if not a.strip():
            raise ValueError("빈 검색어")
        pairs.append((a.strip(), loc))
        i += 1
    if not pairs:
        raise ValueError("검색어 없음")
    return pairs, pages


def search_url(kw: str, loc: str, start: int) -> str:
    q = urllib.parse.urlencode({"keywords": kw, "location": loc, "f_E": "1,2", "f_TPR": "r1209600", "start": start})
    return BASE + "seeMoreJobPostings/search?" + q


def search(pairs: list[tuple[str, str]], pages: int) -> None:
    pace.begin("linkedin", units=len(pairs))
    seen: set[str] = set()
    for kw, loc in pairs:
        for start in range(0, 10 * pages, 10):
            cards = re.findall(r"<li>(.*?)</li>", pace.fetch("linkedin", search_url(kw, loc, start)), re.S)
            for c in cards:
                i = g(r'jobs/view/[^?"]*?-(\d+)\?', c)
                if i and i not in seen:
                    seen.add(i)
                    print("\t".join([i, g(r'datetime="([^"]+)"', c), g(r"base-search-card__subtitle.*?>\s*<a[^>]*>(.*?)<", c),
                                     g(r"base-search-card__title[^>]*>(.*?)<", c), g(r"job-search-card__location[^>]*>(.*?)<", c), kw, loc]), flush=True)
            if len(cards) < 10:
                break


def detail(ids: list[str]) -> None:
    for i in ids:
        a = pace.fetch("linkedin", BASE + "jobPosting/" + i)
        crit = dict(re.findall(r'description__job-criteria-subheader">\s*(.*?)\s*<.*?criteria-text[^>]*>\s*(.*?)\s*<', a, re.S))
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", g(r'show-more-less-html__markup[^>]*>(.*?)</div>', a))))
        print("\t".join([i, crit.get("Seniority level", ""), crit.get("Employment type", ""), text]), flush=True)


def main(args: list[str]) -> int:
    """요청은 인자 검사를 모두 통과한 뒤에만 한다."""
    try:
        if args[:1] == ["--detail"]:
            ids = args[1:]
            if not ids or not all(x.isdigit() for x in ids):
                raise ValueError("--detail 뒤에는 숫자 공고 ID만")
            detail(ids)
        else:
            search(*parse(args))
    except ValueError as e:
        print(f"거절(요청 0): {e}\n\n{__doc__}", file=sys.stderr)
        return 1
    except pace.Stop as e:
        print(e, file=sys.stderr)
        return 2
    return 0


def selftest() -> None:
    """가짜 pace로: 인자 해석, 거절 시 요청 0, URL·검색 단위·요청 수."""
    import contextlib
    import io

    calls: list[str] = []
    begun: list[int] = []
    card = '<li><a href="https://www.linkedin.com/jobs/view/x-{n}?r=1"></a></li>'
    pace.fetch = lambda site, url, *a, **k: (calls.append(url), "".join(card.format(n=len(calls) * 100 + j) for j in range(10)))[1]
    pace.begin = lambda site, units=0, run=True: begun.append(units)

    for bad in ([], ["-h"], ["--help"], ["AI", "-x"], ["--location"], ["--location", "-h", "AI"], ["--pages", "3", "AI"],
                ["--location", "Japan"], ["--detail"], ["--detail", "-h"], ["  "]):
        with contextlib.redirect_stderr(io.StringIO()):
            assert main(bad) == 1, bad
    assert calls == [] and begun == [], "거절인데 요청이 나감"

    pairs, pages = parse(["Associate", "New Grad", "--location", "United States", "AI Engineer visa sponsorship", "--pages", "2",
                          "--location", "United Kingdom", "Junior Machine Learning"])
    assert pairs == [("Associate", DEFAULT_LOCATION), ("New Grad", DEFAULT_LOCATION), ("AI Engineer visa sponsorship", "United States"),
                     ("Junior Machine Learning", "United Kingdom")] and pages == 2
    u = urllib.parse.parse_qs(urllib.parse.urlsplit(search_url("AI Engineer visa sponsorship", "United States", 10)).query)
    assert u == {"keywords": ["AI Engineer visa sponsorship"], "location": ["United States"], "f_E": ["1,2"], "f_TPR": ["r1209600"], "start": ["10"]}

    with contextlib.redirect_stdout(io.StringIO()) as out:
        assert main(["A", "B", "--location", "United States", "C"]) == 0  # 기본 1쪽
    assert begun == [3] and len(calls) == 3 and "location=Seoul" in calls[0] and "location=United+States" in calls[2]
    rows = out.getvalue().splitlines()
    assert len(rows) == 30 and rows[0].split("\t")[6] == DEFAULT_LOCATION and rows[-1].split("\t")[6] == "United States"
    calls.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        assert main(["--pages", "2", "A"]) == 0
    assert len(calls) == 2 and calls[1].endswith("start=10")
    print("selftest ok (가짜 fetch, 실제 네트워크 요청 0회)")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        sys.exit(main(sys.argv[1:]))
