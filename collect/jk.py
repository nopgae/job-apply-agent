"""잡코리아 검색 목록. python3 jk.py 키워드… > out.tsv → id 키워드 카드글자. 요청은 pace를 거친다."""
import sys,re,html,urllib.parse
import pace
stopped=False
seen={}
try:
    pace.begin('jobkorea')
    for kw in sys.argv[1:]:
        for pg in (1,2,3):
            u='https://www.jobkorea.co.kr/Search/?'+urllib.parse.urlencode({'stext':kw,'tabType':'recruit','Page_No':pg})
            s=pace.fetch('jobkorea',u,{'User-Agent':'Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36'})
            for c in s.split('data-sentry-component="CardJob"')[1:]:
                m=re.search(r'GI_Read/(\d+)',c)
                if not m or m.group(1) in seen: continue
                txt=[html.unescape(x).strip() for x in re.findall(r'>([^<>]+)<',c)]
                txt=[x for x in txt if x and x not in ('스크랩',)]
                seen[m.group(1)]=(kw,' | '.join(txt)[:300])
except pace.Stop as e:
    print(e,file=sys.stderr); stopped=True
for k,(kw,t) in seen.items(): print(k,kw,t,sep='\t')
sys.exit(2 if stopped else 0)
