import sys,re,html,urllib.request
for line in open(sys.argv[1]):
    rid,corp=line.rstrip('\n').split('\t')
    u=f'https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx={rid}&rec_seq=0'
    s=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 Chrome/130'})).read().decode('utf8','ignore')
    s=re.sub(r'<(script|style)[^>]*>.*?</\1>','',s,flags=re.S)
    t=html.unescape(re.sub(r'<br\s*/?>|</(p|div|li|tr|td|h\d)>','\n',s)); t=re.sub(r'<[^>]+>','',t); t=re.sub(r'[ \t\xa0]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    imgs=len(re.findall(r'<img',s))
    print(f'##### {rid} {corp} (len {len(t)}, img {imgs})'); print(t[:1400])
