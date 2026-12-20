#!/usr/bin/env python3
"""claims.py를 라벨 붙인 초안 문장(cases.tsv)으로 평가한다. 모델 호출 없음.

  python3 eval/run_eval.py                                   # 유형별 표(마크다운)
  python3 eval/run_eval.py --min-recall 0.8 --max-fp 0.2     # 기준 아래면 종료 코드 1 (CI)

문장 하나를 초안 하나로 보고 claims.check(문장, 원장, 금지 목록)를 돌린다.
- flag 문장: 문제가 하나라도 나오면 '잡음', 아니면 '놓침'
- pass 문장: 문제가 나오면 '오탐'
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import claims  # noqa: E402


def load_cases(path: Path) -> list[tuple[str, str, str]]:
    rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    assert all(len(r) == 3 and r[1] in ("pass", "flag") for r in rows), "cases.tsv 형식: 유형<TAB>pass|flag<TAB>문장"
    return [(t, e, s) for t, e, s in rows]


def evaluate(cases, profile: str, forbidden) -> tuple[dict, list[tuple[str, str, str, list[str]]]]:
    by_type: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "hit": 0})
    wrong = []
    for kind, expect, sentence in cases:
        problems = claims.check(sentence, profile, forbidden)
        flagged = bool(problems)
        by_type[(kind, expect)]["n"] += 1
        by_type[(kind, expect)]["hit"] += flagged
        if flagged != (expect == "flag"):
            wrong.append((kind, expect, sentence, problems))
    return by_type, wrong


def report(by_type, wrong) -> tuple[str, float, float]:
    lines = ["| 유형 | 기대 | 문장 수 | 잡음 | 놓침 | 오탐 |", "|---|---|---|---|---|---|"]
    tot = {"flag_n": 0, "flag_hit": 0, "pass_n": 0, "pass_hit": 0}
    for (kind, expect), v in by_type.items():
        if expect == "flag":
            lines.append(f"| {kind} | 잡아야 함 | {v['n']} | {v['hit']} | {v['n'] - v['hit']} | – |")
        else:
            lines.append(f"| {kind} | 통과해야 함 | {v['n']} | – | – | {v['hit']} |")
        tot[f"{expect}_n"] += v["n"]
        tot[f"{expect}_hit"] += v["hit"]
    recall = tot["flag_hit"] / tot["flag_n"]
    fp = tot["pass_hit"] / tot["pass_n"]
    lines.append(f"| **합계** | | {tot['flag_n'] + tot['pass_n']} | {tot['flag_hit']}/{tot['flag_n']} (재현율 {recall:.2f}) | {tot['flag_n'] - tot['flag_hit']} | {tot['pass_hit']}/{tot['pass_n']} (오탐률 {fp:.2f}) |")
    if wrong:
        lines += ["", "틀린 판정:"]
        lines += [f"- [{'놓침' if e == 'flag' else '오탐'}·{k}] {s}" + (f" → {'; '.join(p)}" if p else "") for k, e, s, p in wrong]
    return "\n".join(lines), recall, fp


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-recall", type=float)
    ap.add_argument("--max-fp", type=float)
    a = ap.parse_args()
    profile = (HERE / "profile.eval.md").read_text(encoding="utf-8")
    forbidden = claims.load_forbidden(HERE / "forbidden.eval.tsv")
    text, recall, fp = report(*evaluate(load_cases(HERE / "cases.tsv"), profile, forbidden))
    print(text)
    bad = (a.min_recall is not None and recall < a.min_recall) or (a.max_fp is not None and fp > a.max_fp)
    if bad:
        print(f"\n기준 미달: 재현율 {recall:.2f} (최소 {a.min_recall}), 오탐률 {fp:.2f} (최대 {a.max_fp})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
