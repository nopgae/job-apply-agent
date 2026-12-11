"""사람인 공고 본문. python3 det.py pick.tsv(id<TAB>회사) > posting.txt. 요청은 pace를 거친다(상세는 '하루 1번 수집'에 안 셈)."""
import sys,re,html
import pace
for line in open(sys.argv[1]):
    rid,corp=line.rstrip('\n').split('\t')
    u=f'https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx={rid}&rec_seq=0'
    try: s=pace.fetch('saramin',u,{'User-Agent':'Mozilla/5.0 Chrome/130'})
    except pace.Stop as e: sys.exit(str(e))
    s=re.sub(r'<(script|style)[^>]*>.*?</\1>','',s,flags=re.S)
    t=html.unescape(re.sub(r'<br\s*/?>|</(p|div|li|tr|td|h\d)>','\n',s)); t=re.sub(r'<[^>]+>','',t); t=re.sub(r'[ \t\xa0]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    imgs=len(re.findall(r'<img',s))
    print(f'##### {rid} {corp} (len {len(t)}, img {imgs})'); print(t[:1400])
