// 원티드: Aside(로그인된 프로필)로 검색어 하나의 결과 카드를 읽는다 (신입 years=0, 서울).
// 직접 실행하지 말고 collect/aside_run.py wanted "검색어" 로 돌린다(하루 검색어 상한·간격·차단 기록은 pace.py가 지킴).
// 차단·제한 신호가 보이면 카드를 읽지 않고 "BLOCKED <이유>"만 출력하고 끝낸다.
const kw = "__KW__";
// '자동'·'제한' 한 단어만으로는 '업무 자동화' 같은 공고 제목에 걸리므로 차단 화면 문구로 좁힘. 공고 카드 글자는 빼고 검사.
const BLOCK = /비정상적|접근(이|을)? ?(제한|차단)|이용(이|을)? ?제한|요청이 너무 많|Too Many Requests|captcha|자동화된 (접근|요청|프로그램)|로봇이 아닙니다/i;
const blockReason = () => page.evaluate((src) => {
  const status = performance.getEntriesByType('navigation')[0]?.responseStatus;
  if (status === 403 || status === 429) return 'HTTP ' + status;
  const body = document.body.cloneNode(true);
  body.querySelectorAll('a[href*="/wd/"]').forEach(a => a.remove());
  const m = body.innerText.match(new RegExp(src, 'i'));
  return m ? m[0] : null;
}, BLOCK.source);

await openTab("https://www.wanted.co.kr/search?query="+encodeURIComponent(kw)+"&tab=position&years=0&locations=seoul.all"); await sleep(4500);
let why = await blockReason();
// 사람이 훑어보는 속도로 6번만 내림. 내릴 때마다 차단 신호를 다시 봄
for (let i=0; i<6 && !why; i++){ await page.mouse.move(700,500); await page.mouse.wheel(0,5000); await sleep(2500); why = await blockReason(); }
if (why) {
  console.log("BLOCKED", why);
} else {
  const cards = await page.evaluate(() => [...document.querySelectorAll('a[href*="/wd/"]')].map(a=>a.getAttribute('href').match(/\/wd\/(\d+)/)[1]+'\t'+a.innerText.replace(/\s*\n\s*/g,' | ').slice(0,200)));
  console.log("KW", kw, cards.length);
  for (const c of cards) console.log("ROW\t"+kw+"\t"+c);
}
