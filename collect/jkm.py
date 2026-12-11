"""잡코리아 공고의 마감·경력 조건(설명 메타). python3 jkm.py jk.tsv > jkm.tsv. 한 번에 하나씩, pace를 거친다."""
import sys,re,html
import pace
for r in [l.rstrip('\n').split('\t') for l in open(sys.argv[1])]:
    try: s=pace.fetch('jobkorea','https://www.jobkorea.co.kr/Recruit/GI_Read/'+r[0],{'User-Agent':'Mozilla/5.0 Chrome/130'})
    except pace.Stop as e: sys.exit(str(e))
    d=re.search(r'name="description" content="([^"]*)"',s)
    print(r[0],html.unescape(d.group(1)) if d else 'ERR',r[2],sep='\t',flush=True)
