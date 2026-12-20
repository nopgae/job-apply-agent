# job-apply-agent

**AI가 쓴 지원서 문장을 "확인된 사실만 적은 원장"과 코드로 대조해, 해 본 적 없는 경험이 섞이면 제출 전에 막는 도구.**
공고 수집·자격요건 대조·사실 검사까지 자동화하고, 제출은 건마다 사람이 승인합니다. Claude Code와 함께 작성했습니다.

```mermaid
flowchart LR
  C["수집 collect/<br/>pace.py로 속도 제한"] --> M["match.py<br/>Claude 구조화 출력"]
  P[("사실 원장<br/>profile.md")] --> M
  M -->|"인용이 원장에 없으면<br/>코드가 missing으로 내림"| D["초안 작성<br/>사람 + AI"]
  D --> K["claims.py<br/>숫자·도구·금지 표현"]
  P --> K
  K -->|"문제 있으면 종료 코드 1"| D
  K --> H{"사람 승인"} --> S["제출"]
```

## 평가 (2026-12-21 실행, 모델 호출 없음)

가상 인물의 원장(`eval/profile.eval.md`)과 유형별 기대 판정을 미리 정해 둔 초안 문장 42개(`eval/cases.tsv`, Claude Code와 함께 작성)로 `claims.py`를 돌린 결과입니다. 전체 표와 틀린 판정은 [`eval/RESULTS.md`](eval/RESULTS.md).

| 유형 | 문장 수 | 고치기 전 | 고친 뒤 |
|---|---|---|---|
| 틀린 숫자 | 7 | 5 잡음 | 5 잡음 |
| 원장에 없는 도구·기술 | 7 | **0 잡음** | **6 잡음** |
| 역할 부풀리기 | 6 | 3 잡음 | 3 잡음 |
| 금지 표현 | 4 | 4 잡음 | 4 잡음 |
| 날짜 | 5 | 3 잡음 | 3 잡음 |
| 맞는 사실·바꿔 말한 사실 (통과해야 함) | 13 | 오탐 0 | 오탐 1 |
| **재현율 / 오탐률** | 42 | **0.52 / 0.00** | **0.72 / 0.08** |

고친 것: 가장 많이 놓친 유형이 "원장에 없는 도구"(7/7 놓침)여서, 초안의 영문 낱말 중 원장에 없는 것을 잡는 검사를 `claims.py`에 더했습니다.
GitHub Actions(`.github/workflows/check.yml`)가 매 push마다 selftest와 이 평가를 돌리고, 재현율 0.70 미만이거나 오탐률 0.10을 넘으면 실패합니다.

`match.py`는 `eval/test_match.py`로 끝까지 검사합니다. PATH에 가짜 `claude`를 두고 "충족"이라고 우기는 답을 돌려주면,
원장에 없는 인용 3건(지어낸 문장, 숫자를 바꾼 문장, 근거 없는 주장)이 missing으로 내려가고 필수 요건 충족 비율이 0.875에서 0.5로 다시 계산됩니다.

## 실패 사례 (지금도 못 잡는 것)

- `PR마다 테스트 200개가 돌게 했습니다.` — 200은 원장의 다른 문장(표본 200개)에 있는 숫자라 통과합니다. 숫자가 *어느 사실의* 숫자인지는 보지 않습니다.
- `쿠버네티스 환경에서 서비스를 운영했습니다.` — 한글로 쓴 도구 이름은 영문 낱말 검사에 걸리지 않습니다.
- `팀 프로젝트에서 백엔드 파트를 리드했습니다.` — 금지 목록에 없는 역할 표현(리드했다, 이끌며, 팀장으로서)은 못 잡습니다.
- `2025년 3월 정보처리기사에 합격했습니다.` — 원장에 있는 연(2025)과 월(3)을 섞은 틀린 날짜는 통과합니다.
- 오탐: `CI에서 테스트 38개가 돌도록 했습니다.` — 바른 문장이지만 원장에 CI라는 낱말이 없어 막힙니다.

## 한계

- 규칙 검사입니다. 뜻을 이해하지 않으므로 문장 단위의 사실 확인은 마지막에 사람이 합니다. 위 숫자는 이 도구가 사람 검토 앞에서 걸러 주는 양입니다.
- 평가 세트는 가상 인물 한 명, 문장 42개입니다. 숫자는 고치기 전후의 방향을 보는 용도입니다.
- `match.py`의 모델 판단 자체(요건을 빠짐없이 옮기는지 등)는 평가하지 않았고, 인용 검증 로직만 검사합니다. API 키 경로는 실제 키로 돌려 보지 않았습니다.

## 실행

```bash
python3 eval/run_eval.py                    # 평가 표
python3 eval/test_match.py                  # match.py 끝까지(가짜 claude)
python3 claims.py --selftest && python3 match.py --selftest
```

## 구성

| 파일 | 하는 일 |
|---|---|
| `collect/pace.py` | 모든 수집 요청이 거치는 속도 조절: 사이트별 잠금(한 번에 하나), 무작위 간격, 하루 요청·검색어 상한, 하루 1번 수집, 차단 시 쉬는 기간 (`--selftest`, 인자 없이 실행하면 오늘 사용량) |
| `collect/sr.py` `det.py` | 사람인 검색 결과와 공고 본문 |
| `collect/jk.py` `jkm.py` `jkd.py` | 잡코리아 검색 결과, 마감·경력 조건, 공고 본문 |
| `collect/li.py` | LinkedIn 공개 검색(`--location`으로 지역별, `--pages`)과 공고 본문(`--detail`) |
| `collect/wait_until.py` | 제출 간격 대기: 직전 클릭 epoch + N초까지 숫자 비교로 기다림(`&&`로 제출 명령과 묶음) |
| `collect/lk.py` | 링커리어 최신 공고 |
| `collect/aside_run.py` | Aside로 여는 사이트 실행기: `aside_run.py wanted "검색어"`(원티드 신입·서울 검색어 하나), `aside_run.py jasoseol`. 스크립트가 `BLOCKED`를 내면 pace에 기록하고 멈춤 |
| `collect/jasoseol_aside.js` | 자소설닷컴 검색 목록(5쪽, 쪽 사이 10~20초). 차단·보안문자가 보이면 `BLOCKED` 출력 |
| `collect/wanted_aside.js` | 위 실행기가 Aside에서 돌리는 스크립트. 차단·제한 문구나 HTTP 403/429가 보이면 카드를 읽지 않고 `BLOCKED` 출력 |
| `collect/new_only.py` | 지난 수집과 비교해 처음 보는 공고만 남김 (`new_only.py 오늘.tsv 지난.tsv ...`) |
| `match.py` | 공고 요건을 원장과 대조해 JSON으로 출력 (Claude 구조화 출력, JSON 스키마) |
| `claims.py` | 자소서 초안의 숫자·영문 도구 이름·금지 표현 검사 |
| `collect/form_fill.py` | 지원서를 명세(JSON)대로 Aside로 채우고 칸마다 확인, `--submit`일 때만 제출 |
| `eval/` | 가상 인물 원장, 라벨 붙인 초안 문장, 평가 실행기(`run_eval.py`), match.py 끝까지 검사(`test_match.py`) |

수집 스크립트는 파이썬 표준 라이브러리만 씁니다. 결과는 TSV로 stdout에 나옵니다.

## 사용법

```bash
cp profile.example.md profile.md            # 본인 사실로 채움 (git에 올라가지 않음)
cp forbidden.example.tsv forbidden.tsv

python3 collect/sr.py "AI 엔지니어" "AX" > out/sr.tsv
printf '55719190\t회사명\n' > out/pick.tsv && python3 collect/det.py out/pick.tsv > out/posting.txt

python3 match.py out/posting.txt            # 요건별 met / partial / missing + 근거 인용

python3 claims.py drafts/자소서.txt          # 문제가 있으면 종료 코드 1
```

`match.py`는 API 키 없이 돕니다. 로그인된 Claude Code(`claude -p --json-schema`)를 불러 각자의 구독 계정으로 실행합니다.
`ANTHROPIC_API_KEY`가 설정돼 있으면 대신 Claude API(파이썬 SDK, `pip install -r requirements.txt`)로 호출합니다.
API 경로는 아직 실제 키로 실행해 보지 않았습니다.

`match.py` 출력 예시(형식):

```json
{
  "requirements": [
    {"text": "MCP 기반 외부 도구 연동 경험", "kind": "required", "status": "met",
     "evidence": "검색 스크립트를 MCP 서버로 감싸 Claude Code에 연결했다."},
    {"text": "LangGraph 활용 경험", "kind": "preferred", "status": "missing", "evidence": ""}
  ],
  "blockers": [],
  "summary": "…",
  "required_fit": 1.0
}
```

## 검사

```bash
python3 match.py --selftest     # 인용 검증 로직 (API 호출 없음)
python3 claims.py --selftest
python3 collect/pace.py --selftest         # 간격 범위·하루 상한·쉬는 기간 계산·차단 신호 분류
python3 collect/aside_run.py --selftest    # Aside 실행기: BLOCKED 출력 → 쉬는 기간/수동 기록
```

## 지키는 선

- 제출·발송은 사람이 건별로 승인합니다. 로그인과 비밀번호 입력도 사람이 합니다.
- 접속을 막은 사이트는 우회하지 않습니다.
- 모든 수집 요청은 `collect/pace.py`를 거칩니다. 상태는 `~/work/resume/scrapers/pace/`에 둡니다.

  | 사이트 | 요청 사이 간격 | 하루 상한 |
  |---|---|---|
  | LinkedIn 공개 검색 | 45~90초 | 요청 20회·검색 단위(검색어×지역) 9개 |
  | 사람인·잡코리아 | 8~15초 | 각 40회 |
  | 링커리어 | 8~15초 | 20회 |
  | 원티드(Aside) | 10~20초 | 검색어 8개 |
  | 자소설(Aside) | 10~20초 | 1회 |

  - 한 사이트에는 한 번에 요청 하나만 보냅니다. 검색 목록 수집은 사이트마다 하루 1번입니다(원티드는 검색어 상한으로 대신함).
  - 429·403·"비정상 접근"이 오면 재시도하지 않고 그 사이트를 멈춥니다. 받은 날과 다음 날을 쉬고, 7일 안에 또 받으면 3일을 쉽니다.
  - 999·authwall·로그인 요구·보안문자가 오면 `<사이트>.manual` 파일을 남기고, 사람이 확인하고 지울 때까지 멈춥니다.
- 개인 자료(원장, 금지 표현, 수집 결과, 초안)는 `.gitignore`로 저장소에 올리지 않습니다.

## Aside에서 돌릴 때

- `aside repl` 한 번이 약 2분을 넘기면 `Could not connect to Aside at http://127.0.0.1:21420`로 끊깁니다. 브라우저 연결 문제가 아니므로, 짧은 스크립트(`console.log`)는 그 직후에도 잘 돕니다. 긴 작업은 검색어·공고 단위로 나눠 여러 번 실행합니다.
- 원티드 지원 창에서 파일을 올리면 '파일 유형 선택'(포트폴리오·이력서·자격증·추천서·기타) 창이 뜹니다. 유형을 고르고 '완료'를 눌러야 목록에 들어가고, 목록은 새로고침해야 보입니다.
- 원티드 '지원하기' 버튼만 눌러도 `applications` POST가 한 번 나갑니다(작성 중 상태). 실제 제출 여부는 지원 현황(`/status/applications/applied`)에서 확인합니다.

## 아직 없는 것

- 회사 채용 홈페이지 키는 개인 지원 내역이 드러나므로 `collect/sites.local.json`(git에 안 올림)에 둡니다.
- 수집 결과를 사이트 간에 합쳐 중복을 지우는 단계가 없습니다.
- 수집 스크립트는 각 사이트의 화면 구조가 바뀌면 고쳐야 합니다.
