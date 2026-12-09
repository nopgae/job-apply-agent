import sys,re,html,urllib.request,concurrent.futures as cf
def get(rid):
    H={'User-Agent':'Mozilla/5.0 Chrome/130','Referer':'https://www.jobkorea.co.kr/Recruit/GI_Read/'+rid}
    a=urllib.request.urlopen(urllib.request.Request('https://www.jobkorea.co.kr/Recruit/GI_Read/'+rid,headers=H),timeout=20).read().decode('utf8','ignore')
    t=re.search(r'<title>(.*?)</title>',a,re.S).group(1)
    s=urllib.request.urlopen(urllib.request.Request('https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno='+rid,headers=H),timeout=20).read().decode('utf8','ignore')
    s=re.sub(r'<(script|style)[^>]*>.*?</\1>','',s,flags=re.S)
    x=html.unescape(re.sub(r'<br\s*/?>|</(p|div|li|tr|td|h\d)>','\n',s)); x=re.sub(r'<[^>]+>','',x); x=re.sub(r'[ \t\xa0​]+',' ',x); x=re.sub(r'\n\s*\n+','\n',x)
    return rid,html.unescape(t).strip(),x
with cf.ThreadPoolExecutor(6) as ex:
    for rid,t,x in ex.map(get,sys.argv[1:]):
        print(f'##### {rid} {t} (len {len(x)})'); print(x[:int(1300)])
