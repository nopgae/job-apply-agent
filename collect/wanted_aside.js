// 원티드: Aside(로그인된 프로필)로 검색어 하나의 결과 카드를 읽는다 (신입 years=0, 서울).
// aside repl 한 번이 약 2분을 넘기면 "Could not connect to Aside"로 끊기므로 검색어마다 따로 실행한다:
//   for kw in "AI 엔지니어" LLM ...; do sed "s/__KW__/$kw/" wanted_aside.js > /tmp/w.js; aside repl --agent claude-code --title "원티드 수집" --file /tmp/w.js; done
const kw = "__KW__";
await openTab("https://www.wanted.co.kr/search?query="+encodeURIComponent(kw)+"&tab=position&years=0&locations=seoul.all"); await sleep(4500);
for (let i=0;i<6;i++){ await page.mouse.move(700,500); await page.mouse.wheel(0,5000); await sleep(1000); }
const cards = await page.evaluate(() => [...document.querySelectorAll('a[href*="/wd/"]')].map(a=>a.getAttribute('href').match(/\/wd\/(\d+)/)[1]+'\t'+a.innerText.replace(/\s*\n\s*/g,' | ').slice(0,200)));
console.log("KW", kw, cards.length);
for (const c of cards) console.log("ROW\t"+kw+"\t"+c);
