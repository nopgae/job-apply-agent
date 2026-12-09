import sys,re,html,urllib.request,concurrent.futures as cf
rows=[l.rstrip('\n').split('\t') for l in open(sys.argv[1])]
def get(r):
    try:
        s=urllib.request.urlopen(urllib.request.Request('https://www.jobkorea.co.kr/Recruit/GI_Read/'+r[0],headers={'User-Agent':'Mozilla/5.0 Chrome/130'}),timeout=20).read().decode('utf8','ignore')
        d=re.search(r'name="description" content="([^"]*)"',s); return r,html.unescape(d.group(1)) if d else ''
    except Exception as e: return r,'ERR'
with cf.ThreadPoolExecutor(8) as ex:
    for r,d in ex.map(get,rows):
        print(r[0],d,r[2],sep='\t')
