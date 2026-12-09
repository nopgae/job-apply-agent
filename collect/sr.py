import sys,re,html,urllib.request,urllib.parse
seen={}
for kw in sys.argv[1:]:
    for loc in ['101000','108000']:
        u='https://www.saramin.co.kr/zf_user/search/recruit?'+urllib.parse.urlencode({'searchword':kw,'exp_cd':'1','loc_mcd':loc,'recruitSort':'reg_dt','recruitPageCount':'50'})
        s=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 Chrome/130'})).read().decode('utf8','ignore')
        for b in s.split('item_recruit')[1:]:
            m=re.search(r'rec_idx=(\d+)',b); 
            if not m or m.group(1) in seen: continue
            t=re.search(r'title="([^"]+)"',b); c=re.search(r'corp_name">\s*<a[^>]*>\s*([^<]+)',b)
            cond=re.findall(r'<span>([^<]*)</span>',b.split('job_condition')[1][:800]) if 'job_condition' in b else []
            dl=re.search(r'class="date">([^<]+)',b)
            seen[m.group(1)]=(kw,html.unescape(c.group(1).strip()) if c else '',html.unescape(t.group(1)) if t else '',' | '.join(x.strip() for x in cond if x.strip()),dl.group(1) if dl else '')
for k,v in seen.items(): print(k,*v,sep='\t')
