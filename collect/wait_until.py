#!/usr/bin/env python3
"""제출 간격 대기: 직전 '제출' 클릭 시각(epoch 초) + N초가 될 때까지 기다린다.

  python3 collect/wait_until.py 1797263085 660 && <제출 명령>   # 직전 클릭 + 11분
  python3 collect/wait_until.py --selftest                      # 3초 실제 대기 + 잘못된 인자 거절

- 숫자로 비교한다(12/15 zsh 문자열 비교 오류로 대기가 건너뛰어진 사고 뒤에 만듦).
- 인자가 틀리면 기다리지 않고 exit 2. 그래서 `&&`로 묶은 제출 명령도 실행되지 않는다.
- 인자 조건: epoch은 정수이고, 지금보다 1일 넘게 과거이거나 1분 넘게 미래면 거절한다. 초는 1–3600 정수.
"""
from __future__ import annotations

import sys
import time


def target(args: list[str], now: float) -> float:
    """인자 → 기다릴 끝 시각(epoch). 틀리면 ValueError."""
    if len(args) != 2 or not all(a.isdigit() for a in args):
        raise ValueError("인자: <직전 클릭 epoch 정수> <초 정수>")
    last, secs = int(args[0]), int(args[1])
    if not now - 86400 <= last <= now + 60:
        raise ValueError(f"직전 클릭 epoch {last}이 지금({int(now)})과 너무 멀다")
    if not 1 <= secs <= 3600:
        raise ValueError("초는 1–3600")
    return last + secs


def wait(end: float) -> None:
    while (left := end - time.time()) > 0:
        time.sleep(min(left, 5))


def main(args: list[str]) -> int:
    try:
        end = target(args, time.time())
    except ValueError as e:
        print(f"거절(대기 안 함): {e}", file=sys.stderr)
        return 2
    print(time.strftime("시작 %H:%M:%S", time.localtime()), time.strftime("→ 끝 %H:%M:%S", time.localtime(end)), file=sys.stderr, flush=True)
    wait(end)
    print(time.strftime("끝남 %H:%M:%S", time.localtime()), file=sys.stderr)
    return 0


def selftest() -> None:
    import contextlib
    import io

    now = time.time()
    for bad in ([], ["1"], ["x", "660"], ["-1", "660"], [str(int(now)), "0"], [str(int(now)), "3601"],
                [str(int(now) - 90000), "660"], [str(int(now) + 3600), "660"], ["1797263085.5", "660"], [str(int(now)), "660", "1"]):
        t0 = time.time()
        with contextlib.redirect_stderr(io.StringIO()):
            assert main(bad) == 2, bad
        assert time.time() - t0 < 0.5, ("거절인데 기다림", bad)
    t0 = time.time()
    start = int(t0) + 1  # 올림: 지금부터 3초 이상 기다리게
    with contextlib.redirect_stderr(io.StringIO()):
        assert main([str(start), "3"]) == 0
    took = time.time() - t0
    assert time.time() >= start + 3 and 3 <= took < 4.5, took
    print(f"selftest ok (거절 10건 즉시, 3초 대기 실제 {took:.1f}초)")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        sys.exit(main(sys.argv[1:]))
