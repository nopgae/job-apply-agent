"""링커리어 채용 목록(로그인 없음). python3 lk.py [페이지수=20] > out.tsv → id 마감 회사 제목 형태 지역. 요청은 pace를 거친다(하루 20회).
shortcut: 최신순 목록을 앞에서부터 읽기만 함(검색어 없음), 직무 필터가 필요하면 목록 URL의 필터 파라미터를 붙일 것."""
import sys,re,json,datetime
import pace
stopped=False
seen=set()
try:
    pace.begin('linkareer')
    for p in range(1,(int(sys.argv[1]) if len(sys.argv)>1 else 20)+1):
        s=pace.fetch('linkareer',f'https://linkareer.com/list/recruit?page={p}',{'User-Agent':'Mozilla/5.0 Chrome/130'})
        m=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',s,re.S)
        if not m: break
        ap=json.loads(m.group(1))['props']['pageProps'].get('__APOLLO_STATE__',{})
        new=[v for k,v in ap.items() if k.startswith('Activity:') and v['id'] not in seen]
        if not new: break
        for v in new:
            seen.add(v['id']); c=v.get('recruitCloseAt')
            print('\t'.join([v['id'],datetime.datetime.fromtimestamp(c/1000).strftime('%Y-%m-%d') if c else '',v.get('organizationName') or '',v.get('title') or '',','.join(v.get('jobTypes') or []),','.join(r.get('name','') for r in v.get('regions') or [])]),flush=True)
except pace.Stop as e:
    print(e,file=sys.stderr); stopped=True
sys.exit(2 if stopped else 0)
