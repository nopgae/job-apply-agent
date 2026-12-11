"""잡코리아 공고 본문. python3 jkd.py 공고ID… > posting.txt. 한 공고에 요청 2회(제목·본문), 한 번에 하나씩 pace를 거친다."""
import sys,re,html
import pace
for rid in sys.argv[1:]:
    H={'User-Agent':'Mozilla/5.0 Chrome/130','Referer':'https://www.jobkorea.co.kr/Recruit/GI_Read/'+rid}
    try:
        a=pace.fetch('jobkorea','https://www.jobkorea.co.kr/Recruit/GI_Read/'+rid,H)
        s=pace.fetch('jobkorea','https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno='+rid,H)
    except pace.Stop as e: sys.exit(str(e))
    t=re.search(r'<title>(.*?)</title>',a,re.S); t=html.unescape(t.group(1)).strip() if t else ''
    s=re.sub(r'<(script|style)[^>]*>.*?</\1>','',s,flags=re.S)
    x=html.unescape(re.sub(r'<br\s*/?>|</(p|div|li|tr|td|h\d)>','\n',s)); x=re.sub(r'<[^>]+>','',x); x=re.sub(r'[ \t\xa0​]+',' ',x); x=re.sub(r'\n\s*\n+','\n',x)
    print(f'##### {rid} {t} (len {len(x)})'); print(x[:1300],flush=True)
