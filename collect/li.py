"""LinkedIn 공개 검색(로그인 없음). python3 li.py 키워드… > out.tsv  → id 게시일 회사 제목 지역 키워드
shortcut: 요청 사이 8초 쉬고 429면 60초 뒤 한 번만 재시도, 더 막히면 프록시 대신 간격을 늘릴 것."""
import sys,re,html,time,urllib.request,urllib.parse
H={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'}
def get(u):
    for wait in (0,60):
        time.sleep(wait)
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=20).read().decode('utf8','ignore')
        except Exception as e: err=e
    print('ERR',u[-60:],err,file=sys.stderr); return ''
def g(p,c): m=re.search(p,c,re.S); return html.unescape(m.group(1).strip()) if m else ''
seen=set()
for kw in sys.argv[1:]:
    for start in (0,10,20,30):
        a=get('https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?'+urllib.parse.urlencode({'keywords':kw,'location':'Seoul, South Korea','f_E':'1,2','f_TPR':'r1209600','start':start}))
        cards=re.findall(r'<li>(.*?)</li>',a,re.S)
        if not cards: break
        for c in cards:
            i=g(r'jobs/view/[^?"]*?-(\d+)\?',c)
            if i and i not in seen:
                seen.add(i); print('\t'.join([i,g(r'datetime="([^"]+)"',c),g(r'base-search-card__subtitle.*?>\s*<a[^>]*>(.*?)<',c),g(r'base-search-card__title[^>]*>(.*?)<',c),g(r'job-search-card__location[^>]*>(.*?)<',c),kw]),flush=True)
        time.sleep(8)
