# job-apply-agent

신입 구직에서 반복되는 일(공고 수집, 자격요건 대조, 자소서 사실 검사)을 자동화한 도구 모음입니다.
**지원서 제출은 자동화하지 않습니다.** 제출과 메시지 발송은 건마다 사람이 승인한 뒤에만 합니다.

```
수집(collect/)  →  대조(match.py, Claude)  →  초안 작성(사람 + AI)  →  사실 검사(claims.py)  →  사람 승인  →  제출
```

## 왜 만들었나

AI로 자소서를 쓰면 해 본 적 없는 경험이 그럴듯하게 섞여 들어갑니다.
그래서 "확인된 사실만 적은 원장" 하나를 두고, 모델의 판단과 초안을 코드로 다시 검사하게 했습니다.

- `match.py`는 모델이 "요건 충족"이라고 답해도, 근거로 인용한 문장이 원장에 실제로 없으면 코드에서 "미충족"으로 내립니다.
- `claims.py`는 초안에 원장에 없는 숫자나 금지 표현이 있으면 종료 코드 1로 막습니다.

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
| `claims.py` | 자소서 초안의 숫자·금지 표현 검사 |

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

- 사이트별 지원서 입력 자동화 스크립트(브라우저 자동화)는 계정 정보와 섞여 있어 아직 옮기지 않았습니다.
- 수집 결과를 사이트 간에 합쳐 중복을 지우는 단계가 없습니다.
- 수집 스크립트는 각 사이트의 화면 구조가 바뀌면 고쳐야 합니다.
