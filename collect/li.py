#!/usr/bin/env python3
"""LinkedIn 공개 검색(jobs-guest, 로그인 없음). 속도·상한·차단 기록은 pace.py가 맡는다.

  python3 collect/li.py "AI Engineer" "LLM" > out.tsv      → id 게시일 회사 제목 지역 키워드
  python3 collect/li.py --detail 4454155718 ... > det.tsv   → id 경력수준 고용형태 본문

- 하루 검색어 2개·요청 10회, 요청 사이 45~90초(pace.SITES["linkedin"]). 검색어당 2쪽(20건).
- 429는 쉬는 기간(받은 날+다음 날, 7일 안 재발이면 3일). 999·authwall·로그인 요구는 사용자가 지울 때까지 멈춤.
"""
from __future__ import annotations

import html
import re
import sys
import urllib.parse

import pace

BASE = "https://www.linkedin.com/jobs-guest/jobs/api/"


def g(p: str, c: str) -> str:
    m = re.search(p, c, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def search(kws: list[str]) -> None:
    pace.begin("linkedin", units=len(kws))
    seen: set[str] = set()
    for kw in kws:
        for start in (0, 10):
            q = urllib.parse.urlencode({"keywords": kw, "location": "Seoul, South Korea", "f_E": "1,2", "f_TPR": "r1209600", "start": start})
            cards = re.findall(r"<li>(.*?)</li>", pace.fetch("linkedin", BASE + "seeMoreJobPostings/search?" + q), re.S)
            for c in cards:
                i = g(r'jobs/view/[^?"]*?-(\d+)\?', c)
                if i and i not in seen:
                    seen.add(i)
                    print("\t".join([i, g(r'datetime="([^"]+)"', c), g(r"base-search-card__subtitle.*?>\s*<a[^>]*>(.*?)<", c),
                                     g(r"base-search-card__title[^>]*>(.*?)<", c), g(r"job-search-card__location[^>]*>(.*?)<", c), kw]), flush=True)
            if len(cards) < 10:
                break


def detail(ids: list[str]) -> None:
    for i in ids:
        a = pace.fetch("linkedin", BASE + "jobPosting/" + i)
        crit = dict(re.findall(r'description__job-criteria-subheader">\s*(.*?)\s*<.*?criteria-text[^>]*>\s*(.*?)\s*<', a, re.S))
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", g(r'show-more-less-html__markup[^>]*>(.*?)</div>', a))))
        print("\t".join([i, crit.get("Seniority level", ""), crit.get("Employment type", ""), text]), flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args == ["--detail"]:
        sys.exit(__doc__)
    try:
        detail(args[1:]) if args[0] == "--detail" else search(args)
    except pace.Stop as e:
        print(e, file=sys.stderr)
        sys.exit(2)
