import sys, site; sys.path.append(site.getusersitepackages())
import csv, gzip, os, time, random, re, json, urllib.request, urllib.parse, urllib.error
# usage: python3 -I crawl_screener.py <workdir>
# <workdir>/nse/EQUITY_L.csv and SME_EQUITY_L.csv (from NSE) are required;
# <workdir>/nse/priority_by_mcap.txt and standalone_wishlist.txt are optional.
# Pages are saved to <workdir>/screener/pages/*.html.gz; progress to <workdir>/screener/crawl_log.jsonl (resumable).
S = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
OUT=f'{S}/screener/pages'; os.makedirs(OUT, exist_ok=True)
LOG=f'{S}/screener/crawl_log.jsonl'
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'

def syms():
    out=[]
    with open(f'{S}/nse/EQUITY_L.csv', newline='') as f:
        r=csv.reader(f); next(r)
        rows=[(x[0].strip(), x[2].strip()) for x in r if x]
    out += [(s,'main') for s,ser in rows if ser=='EQ']
    out += [(s,'main') for s,ser in rows if ser!='EQ']
    with open(f'{S}/nse/SME_EQUITY_L.csv', newline='') as f:
        r=csv.reader(f); next(r)
        out += [(x[0].strip(),'sme') for x in r if x and x[0].strip()]
    pf=f'{S}/nse/priority_by_mcap.txt'
    pri=[x.strip() for x in open(pf).read().replace('\n',',').split(',') if x.strip()] if os.path.exists(pf) else []
    board={s_:b for s_,b in out}
    seen=set(); ordered=[]
    for s_ in pri:
        if s_ in board and s_ not in seen: ordered.append((s_,board[s_])); seen.add(s_)
    for s_,b in out:
        if s_ not in seen: ordered.append((s_,b)); seen.add(s_)
    return ordered

DELAY=[9.0]
def fetch(url):
    req=urllib.request.Request(url, headers={'User-Agent':UA,'Accept':'text/html,application/xhtml+xml','Accept-Language':'en-US,en;q=0.9'})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.status, r.read(), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code==404: return 404, b'', url
            if e.code==429 or e.code>=500:
                if e.code==429: DELAY[0]=min(16.0, DELAY[0]+1.0)
                print('backoff', e.code, url, 'delay now', DELAY[0], flush=True)
                time.sleep(240*(attempt+1)); continue
            return e.code, b'', url
        except Exception:
            time.sleep(15*(attempt+1))
    return -1, b'', url

def years_with_profit(html):
    m=re.search(r'id="profit-loss".*?</table>', html, re.S)
    if not m: return 0
    mm=re.search(r'>\s*Net Profit.*?</tr>', m.group(0), re.S)
    if not mm: return 0
    cells=re.findall(r'<td[^>]*>(.*?)</td>', mm.group(0), re.S)
    return sum(1 for c in cells if re.sub(r'<[^>]+>|\s','',c)!='')

def save(name, body):
    with gzip.open(f'{OUT}/{name}.html.gz','wb') as f: f.write(body)

def log(d):
    with open(LOG,'a') as f: f.write(json.dumps(d)+'\n')

def pause(): time.sleep(random.uniform(DELAY[0], DELAY[0]+1.5))


import datetime
def listing_years():
    out={}
    for fn in ('EQUITY_L.csv','SME_EQUITY_L.csv'):
        try:
            with open(f'{S}/nse/{fn}', newline='') as f:
                r=csv.reader(f); hdr=[h.strip().upper() for h in next(r)]
                di=next((i for i,h in enumerate(hdr) if 'LISTING' in h), None)
                for x in r:
                    if not x or di is None or di>=len(x): continue
                    try:
                        d=datetime.datetime.strptime(x[di].strip(), '%d-%b-%Y')
                        out[x[0].strip()]=(datetime.datetime.now()-d).days/365.25
                    except Exception: pass
        except FileNotFoundError: pass
    return out
LY=listing_years()
def has_top(html):
    return re.search(r'Market Cap.{0,200}?<span class="number">\s*[\d,\.]+\s*</span>', html, re.S) is not None
def last_year(html):
    m=re.search(r'id="profit-loss".*?<thead>(.*?)</thead>', html, re.S)
    if not m: return None
    ys=[int(y) for y in re.findall(r'(?:Mar|Dec|Jun|Sep)\s+(20\d\d)', m.group(1))]
    return max(ys) if ys else None
WISH=set(open(f'{S}/nse/standalone_wishlist.txt').read().split()) if os.path.exists(f'{S}/nse/standalone_wishlist.txt') else set()
def need_standalone(sym, st, html, yc):
    if st!=200 or yc==0 or not html: return True
    if not has_top(html): return True
    if sym in WISH: return True
    ly=last_year(html)
    if ly is not None and ly < datetime.datetime.now().year-1: return True   # stale consolidated series
    return yc<9 and LY.get(sym, 0) > yc+1.5

lst=syms()
print('universe', len(lst), flush=True)
done=set()
if os.path.exists(LOG):
    for line in open(LOG):
        try: done.add(json.loads(line)['sym'])
        except: pass
# fix-up pass: companies already crawled whose consolidated page lacks top ratios or history
fix=[]
for sym,board in lst:
    if sym not in done: continue
    cp=f'{OUT}/{sym}.c.html.gz'; sp=f'{OUT}/{sym}.s.html.gz'
    if os.path.exists(sp) or not os.path.exists(cp): continue
    h=gzip.open(cp).read().decode('utf-8','ignore')
    if need_standalone(sym, 200, h, years_with_profit(h)): fix.append(sym)
print('fixups', len(fix), fix[:40], flush=True)
for sym in fix:
    q=urllib.parse.quote(sym, safe='&-')
    st2,body2,final2=fetch(f'https://www.screener.in/company/{q}/'); pause()
    if st2==200 and body2: save(f'{sym}.s', body2)
    log({'sym':sym,'fix':True,'s_status':st2,'s_final':final2,'t':time.strftime('%H:%M:%S')})
for i,(sym,board) in enumerate(lst):
    if sym in done: continue
    q=urllib.parse.quote(sym, safe='&-')
    st,body,final=fetch(f'https://www.screener.in/company/{q}/consolidated/'); pause()
    rec={'sym':sym,'board':board,'c_status':st,'c_final':final}
    yc=0; html=''
    if st==200 and body:
        save(f'{sym}.c', body); html=body.decode('utf-8','ignore'); yc=years_with_profit(html)
    rec['c_years']=yc
    if need_standalone(sym, st, html, yc):
        st2,body2,final2=fetch(f'https://www.screener.in/company/{q}/'); pause()
        rec.update({'s_status':st2,'s_final':final2})
        if st2==200 and body2:
            save(f'{sym}.s', body2); rec['s_years']=years_with_profit(body2.decode('utf-8','ignore'))
    rec['t']=time.strftime('%H:%M:%S')
    log(rec)
    if i%25==0: print(i, sym, rec, 'delay', DELAY[0], flush=True)
print('DONE', flush=True)
