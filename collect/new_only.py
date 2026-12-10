#!/usr/bin/env python3
"""이번 수집에서 처음 보는 공고만 남긴다. 첫 칸(공고 ID)으로 비교한다.

  python3 collect/new_only.py 오늘.tsv 지난1.tsv [지난2.tsv ...] > 신규.tsv

지난 파일이 없거나 비어 있으면 오늘 파일 전체가 신규다.
"""
from __future__ import annotations

import sys
from pathlib import Path


def ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {line.split("\t", 1)[0] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def new_rows(today: list[str], seen: set[str]) -> list[str]:
    out, done = [], set()
    for line in today:
        key = line.split("\t", 1)[0]
        if line.strip() and key not in seen and key not in done:
            done.add(key)  # 같은 공고가 검색어마다 여러 줄로 나와도 한 번만
            out.append(line)
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        assert new_rows(["1\ta", "2\tb", "2\tc", "", "3\td"], {"1"}) == ["2\tb", "3\td"]
        assert ids(Path("/nonexistent.tsv")) == set()
        print("selftest ok")
    elif len(sys.argv) >= 2:
        seen: set[str] = set()
        for p in sys.argv[2:]:
            seen |= ids(Path(p))
        today = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
        print("\n".join(new_rows(today, seen)))
    else:
        sys.exit(__doc__)
