"""Parse saved Screener.in company pages (gzipped HTML) into one JSON record per company.

Usage: python3 -I parse_screener.py <pages_dir> <out_jsonl>
Each page is <SYMBOL>.c.html.gz (consolidated) and/or <SYMBOL>.s.html.gz (standalone).
The view with the longer profit history is kept (consolidated wins ties).
"""
import sys, site; sys.path.append(site.getusersitepackages())
import gzip, json, os, re
from bs4 import BeautifulSoup

def num(x):
    if x is None: return None
    x = x.replace(',', '').replace('₹', '').replace('Cr.', '').replace('%', '').strip()
    if x in ('', '-', '--'): return None
    try: return float(x)
    except ValueError: return None

def table(s, sec_id):
    el = s.find(id=sec_id)
    t = el.find('table', class_='data-table') if el else None
    if not t: return None
    hdr = [th.get_text(strip=True) for th in t.find('thead').find_all('th')][1:]
    rows = {}
    for tr in t.find('tbody').find_all('tr'):
        tds = tr.find_all('td')
        if not tds: continue
        name = re.sub(r'\s*\+\s*$', '', tds[0].get_text(' ', strip=True)).strip()
        rows[name] = [num(td.get_text(' ', strip=True)) for td in tds[1:]]
    return {'cols': hdr, 'rows': rows}

def ranges(s):
    out = {}
    pl = s.find(id='profit-loss')
    if not pl: return out
    for rt in pl.find_all('table', class_='ranges-table'):
        th = rt.find('th'); title = th.get_text(strip=True) if th else ''
        d = {}
        for tr in rt.find_all('tr'):
            tds = tr.find_all('td')
            if len(tds) == 2:
                d[tds[0].get_text(strip=True).rstrip(':')] = num(tds[1].get_text(strip=True))
        out[title] = d
    return out

def parse(path):
    h = gzip.open(path).read().decode('utf-8', 'ignore')
    s = BeautifulSoup(h, 'html.parser')
    rec = {}
    h1 = s.find('h1'); rec['name'] = h1.get_text(' ', strip=True) if h1 else None
    top = {}
    tr = s.find(id='top-ratios')
    if tr:
        for li in tr.find_all('li'):
            n = li.find(class_='name'); v = li.find(class_='value')
            if not n or not v: continue
            key = n.get_text(strip=True); val = v.get_text(' ', strip=True)
            if key == 'High / Low':
                parts = [num(p) for p in val.replace('₹', '').split('/')]
                top['High'] = parts[0] if parts else None; top['Low'] = parts[1] if len(parts) > 1 else None
            else:
                top[key] = num(val)
    rec['top'] = top
    for sec in ['quarters', 'profit-loss', 'balance-sheet', 'cash-flow', 'ratios', 'shareholding']:
        rec[sec] = table(s, sec)
    rec['ranges'] = ranges(s)
    mk = [(a['href'], a.get_text(strip=True)) for a in s.find_all('a', href=re.compile(r'^/market/IN'))]
    rec['market'] = mk[:4]
    rec['pros'] = [li.get_text(' ', strip=True) for li in s.select('.pros li')]
    rec['cons'] = [li.get_text(' ', strip=True) for li in s.select('.cons li')]
    ab = s.select_one('.company-profile .about p') or s.select_one('.about p')
    rec['about'] = ab.get_text(' ', strip=True)[:600] if ab else None
    links = [a['href'] for a in s.select('.company-links a[href]')]
    rec['bse'] = next((re.sub(r'\D', '', l) for l in links if 'bseindia' in l), None)
    return rec

def nyears(rec):
    pl = rec.get('profit-loss')
    if not pl: return 0
    npr = pl['rows'].get('Net Profit') or []
    return sum(1 for c, v in zip(pl['cols'], npr) if v is not None and c != 'TTM')

def main(pages_dir, out_path):
    by = {}
    for f in os.listdir(pages_dir):
        m = re.match(r'(.+)\.(c|s)\.html\.gz$', f)
        if m: by.setdefault(m.group(1), {})[m.group(2)] = os.path.join(pages_dir, f)
    n = 0
    with open(out_path, 'w') as out:
        for sym, views in sorted(by.items()):
            recs = {}
            for v in ('c', 's'):
                if v not in views: continue
                try: r = parse(views[v])
                except Exception as e:
                    print('ERR', sym, v, e); continue
                r['view'] = 'consolidated' if v == 'c' else 'standalone'
                r['years'] = nyears(r)
                recs[v] = r
            if not recs: continue
            c, s_ = recs.get('c'), recs.get('s')
            # keep the view with the longer profit history (consolidated wins ties)
            best = c if (c and (not s_ or c['years'] >= s_['years'])) else s_
            other = s_ if best is c else c
            # an all-standalone 'consolidated' page has no market data: borrow it from the other view
            if other:
                if not (best['top'] or {}).get('Market Cap') and (other['top'] or {}).get('Market Cap'):
                    best['top'] = other['top']
                for k in ('market', 'pros', 'cons', 'about', 'bse'):
                    if not best.get(k) and other.get(k): best[k] = other[k]
                alt = {k: other[k] for k in ('view', 'years', 'top', 'profit-loss', 'balance-sheet', 'cash-flow', 'ratios', 'ranges')}
                best['alt'] = alt
            best['symbol'] = sym
            out.write(json.dumps(best) + '\n'); n += 1
    print('parsed', n, 'companies ->', out_path)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
