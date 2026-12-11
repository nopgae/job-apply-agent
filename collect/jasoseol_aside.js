// 자소설닷컴 검색 목록(로그인된 Aside 프로필). 직접 실행하지 말고 collect/aside_run.py jasoseol 로 돌린다(하루 1회).
// 차단·보안문자가 보이면 "BLOCKED <이유>"만 내고 끝낸다. 쪽 사이는 10~20초 무작위(사용자 '속도 조절').
// shortcut: aside repl 한 번이 약 2분에 끊겨 5쪽까지만 읽음. 더 필요하면 다음 날 실행.
const BLOCK = /비정상적|접근(이|을)? ?(제한|차단)|요청이 너무 많|Too Many Requests|captcha|보안문자|자동화된 (접근|요청|프로그램)|로봇이 아닙니다/i;
const blockReason = () => page.evaluate((src) => {
  const status = performance.getEntriesByType('navigation')[0]?.responseStatus;
  if (status === 403 || status === 429) return 'HTTP ' + status;
  const body = document.body.cloneNode(true);
  body.querySelectorAll('a[href*="recruit/"]').forEach(a => a.remove());
  const m = body.innerText.match(new RegExp(src, 'i'));
  return m ? m[0] : null;
}, BLOCK.source);
const ids = () => page.evaluate(() => [...document.querySelectorAll('a')].filter(a=>/recruit\/\d+/.test(a.href)).map(x=>x.href.match(/recruit\/(\d+)/)[1]+'\t'+x.innerText.replace(/\s*\n\s*/g,' | ').slice(0,400)));

await openTab("https://jasoseol.com/search"); await sleep(4500);
let why = await blockReason();
const all = {};
if (!why) { await page.locator('input[type=checkbox]').first().check(); await sleep(3000); }
for (let p=1; p<=5 && !why; p++) {
  for (const c of await ids()) all[c.split('\t')[0]] = c;
  const ok = await page.evaluate((n) => { const last=[...document.querySelectorAll('a')].filter(a=>/recruit\/\d+/.test(a.href)).pop(); if(!last) return false; const y=last.getBoundingClientRect().bottom+window.scrollY; const b=[...document.querySelectorAll('button,a,li')].filter(e=>e.offsetParent!==null && (e.getBoundingClientRect().top+window.scrollY)>y && (e.textContent||'').trim()===String(n))[0]; if(!b) return false; b.click(); return true; }, p+1);
  if (!ok) break;
  await sleep(10000 + Math.random()*10000);
  why = await blockReason();
}
if (why) console.log("BLOCKED", why);
else for (const v of Object.values(all)) console.log("ROW\t" + v);
