import sys,re,html,urllib.request,urllib.parse
seen={}
for kw in sys.argv[1:]:
  for pg in (1,2,3):
    u='https://www.jobkorea.co.kr/Search/?'+urllib.parse.urlencode({'stext':kw,'tabType':'recruit','Page_No':pg})
    s=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36'})).read().decode('utf8','ignore')
    for c in s.split('data-sentry-component="CardJob"')[1:]:
        m=re.search(r'GI_Read/(\d+)',c)
        if not m or m.group(1) in seen: continue
        txt=[html.unescape(x).strip() for x in re.findall(r'>([^<>]+)<',c)]
        txt=[x for x in txt if x and x not in ('스크랩',)]
        seen[m.group(1)]=(kw,' | '.join(txt)[:300])
for k,(kw,t) in seen.items(): print(k,kw,t,sep='\t')
