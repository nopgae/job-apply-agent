await openTab("https://jasoseol.com/search"); await sleep(4500);
await page.locator('input[type=checkbox]').first().check(); await sleep(3000);
const ids = () => page.evaluate(() => [...document.querySelectorAll('a')].filter(a=>/recruit\/\d+/.test(a.href)).map(x=>x.href.match(/recruit\/(\d+)/)[1]+'\t'+x.innerText.replace(/\s*\n\s*/g,' | ').slice(0,400)));
console.log("PAGER:", await page.evaluate(() => { const last=[...document.querySelectorAll('a')].filter(a=>/recruit\/\d+/.test(a.href)).pop(); const y=last.getBoundingClientRect().bottom+window.scrollY; return [...document.querySelectorAll('button,a,li,span,div')].filter(e=>e.children.length<=1 && e.offsetParent!==null && (e.getBoundingClientRect().top+window.scrollY)>y && (e.getBoundingClientRect().top+window.scrollY)<y+400 && (e.textContent||'').trim().length<6).map(e=>e.tagName+'.'+String(e.className).slice(0,30)+':'+(e.textContent||'').trim()).slice(0,40).join(' ; '); }));
const all = {};
for (let p=1;p<=8;p++) {
  for (const c of await ids()) all[c.split('\t')[0]] = c;
  const ok = await page.evaluate((n) => { const last=[...document.querySelectorAll('a')].filter(a=>/recruit\/\d+/.test(a.href)).pop(); const y=last.getBoundingClientRect().bottom+window.scrollY; const b=[...document.querySelectorAll('button,a,li')].filter(e=>e.offsetParent!==null && (e.getBoundingClientRect().top+window.scrollY)>y && (e.textContent||'').trim()===String(n))[0]; if(!b) return false; b.click(); return true; }, p+1);
  console.log("page", p, "total", Object.keys(all).length, "next", ok);
  if (!ok) break; await sleep(3000);
}
console.log("====="); console.log(Object.values(all).join("\n"));
