"""Build the Buffett–Munger NSE report (single self-contained HTML) plus CSV/XLSX exports.

Usage: python3 -I build_report.py <scores.jsonl> <out.html> [holdings.csv] [asof-label]
"""
import sys, site; sys.path.append(site.getusersitepackages())
import json, csv, html, os, math, datetime
from collections import Counter

VERDICTS = ['Berkshire Buy', 'Split decision', 'Wonderful business, wait for price', 'Good business, too expensive',
            'Watchlist', 'Cheap but not wonderful', 'Too hard', 'Reject', 'No data']
VCLASS = {v: f'v{i}' for i, v in enumerate(VERDICTS)}
BLAB = ['Understandable', 'Moat evidence', 'Financial strength', 'Predictability', 'Management', 'Price']
MLAB = ['Return on capital', 'Moat / lollapalooza', 'Integrity & incentives', 'Inversion (ruin risk)', 'Runway', 'Fair price']

def esc(x): return html.escape('' if x is None else str(x))

def fmt_cr(x):
    if x is None: return '–'
    if x >= 100000: return f'₹{x / 100000:.2f} L Cr'
    return f'₹{x:,.0f} Cr'

def pct(x, nd=0):
    return '–' if x is None else f'{x * 100:.{nd}f}%'

def num(x, nd=1):
    return '–' if x is None else f'{x:.{nd}f}'

def lens(m, who):
    k = 'buffett_note' if who == 'B' else 'munger_note'
    return m.get(k) or m.get('buffett_lens' if who == 'B' else 'munger_lens') or ''

def bars(vals, labels):
    out = []
    for v, l in zip(vals, labels):
        w = 0 if v is None else max(0, min(10, v)) * 10
        out.append(f'<div class="sb"><span class="sbl">{esc(l)}</span><span class="sbt"><span class="sbf" style="width:{w:.0f}%"></span></span><span class="sbv">{num(v)}</span></div>')
    return ''.join(out)

def card(m, rank=None):
    b = [m.get(f'B{i}') for i in range(1, 7)]; mm = [m.get(f'M{i}') for i in range(1, 7)]
    extra = ''
    if m.get('moat_source'): extra += f'<p><b>Moat source.</b> {esc(m["moat_source"])}</p>'
    if m.get('risks'): extra += f'<p><b>How you could lose money.</b> {esc(m["risks"])}</p>'
    if m.get('bespoke'): extra += f'<p class="bespoke">{esc(m["bespoke"])}</p>'
    caps = ''
    if m.get('b_caps') or m.get('m_caps'):
        caps = '<p class="caps">Hard caps: ' + esc('; '.join(sorted(set((m.get('b_caps') or []) + (m.get('m_caps') or []))))) + '</p>'
    return f'''
<article class="card" id="c-{esc(m['symbol'])}">
  <header><div><h3>{esc(m['symbol'])} <span class="nm">{esc(m.get('name'))}</span></h3>
  <div class="meta">{esc(m.get('archetype'))} · {esc(m.get('industry'))} · mcap {fmt_cr(m.get('mcap'))} · ₹{num(m.get('price'), 0)} · P/E {num(m.get('pe'), 0)}</div></div>
  <span class="badge {VCLASS.get(m['verdict'], 'v8')}">{esc(m['verdict'])}</span></header>
  <div class="scores">
    <div class="who"><div class="big">{num(m.get('B'))}<small>/10</small></div><div class="wl">Buffett</div>{bars(b, BLAB)}</div>
    <div class="who"><div class="big">{num(m.get('M'))}<small>/10</small></div><div class="wl">Munger</div>{bars(mm, MLAB)}</div>
  </div>
  <p><b>Quality.</b> {esc(m.get('quality_note'))}</p>
  <p><b>Moat.</b> {esc(m.get('moat_note'))}</p>
  <p><b>Price.</b> {esc(m.get('price_note'))}</p>
  {extra}
  <p class="lens"><b>Buffett lens:</b> {esc(lens(m, 'B'))}</p>
  <p class="lens"><b>Munger lens:</b> {esc(lens(m, 'M'))}</p>
  {caps}
</article>'''

def scatter_svg(rows):
    W, H, L, Rr, T, Bm = 640, 460, 52, 16, 16, 44
    def X(v): return L + (W - L - Rr) * v / 10
    def Y(v): return T + (H - T - Bm) * (1 - v / 10)
    grp = lambda m: 'g1' if m['verdict'] in ('Berkshire Buy', 'Split decision') else ('g2' if m['verdict'] in ('Wonderful business, wait for price', 'Good business, too expensive') else 'g0')
    parts = [f'<svg viewBox="0 0 {W} {H}" class="viz" role="img" aria-label="Buffett score versus Munger score for every scored stock">']
    parts.append(f'<rect x="{X(7):.1f}" y="{Y(10):.1f}" width="{X(10) - X(7):.1f}" height="{Y(7) - Y(10):.1f}" class="zone"/>')
    parts.append(f'<text x="{X(7) + 6:.1f}" y="{Y(10) + 16:.1f}" class="zl">Both ≥ 7: candidates (price tests still apply)</text>')
    for t in range(0, 11, 2):
        parts.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T}" y2="{H - Bm}" class="grid"/><text x="{X(t):.1f}" y="{H - Bm + 18}" class="tick" text-anchor="middle">{t}</text>')
        parts.append(f'<line x1="{L}" x2="{W - Rr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="grid"/><text x="{L - 8}" y="{Y(t) + 4:.1f}" class="tick" text-anchor="end">{t}</text>')
    parts.append(f'<text x="{(L + W - Rr) / 2:.0f}" y="{H - 6}" class="axt" text-anchor="middle">Buffett score</text>')
    parts.append(f'<text transform="translate(14 {(T + H - Bm) / 2:.0f}) rotate(-90)" class="axt" text-anchor="middle">Munger score</text>')
    order = sorted(rows, key=lambda m: {'g0': 0, 'g2': 1, 'g1': 2}[grp(m)])
    for m in order:
        if m.get('B') is None: continue
        parts.append(f'<circle cx="{X(m["B"]):.1f}" cy="{Y(m["M"]):.1f}" r="4" class="pt {grp(m)}" data-s="{esc(m["symbol"])}" data-t="{esc(m["symbol"])} · {esc(m.get("name"))}&#10;{esc(m["verdict"])}&#10;Buffett {m["B"]} · Munger {m["M"]}"/>')
    lab = [m for m in rows if m.get('verdict') == 'Berkshire Buy'][:6]
    for m in lab:
        parts.append(f'<text x="{X(m["B"]) + 7:.1f}" y="{Y(m["M"]) - 6:.1f}" class="dl">{esc(m["symbol"])}</text>')
    parts.append('</svg>')
    return ''.join(parts)

def verdict_bars(cnt, total):
    W, rowh, L = 640, 30, 250
    vs = [v for v in VERDICTS if cnt.get(v)]
    H = rowh * len(vs) + 10
    mx = max(cnt.values())
    parts = [f'<svg viewBox="0 0 {W} {H}" class="viz" role="img" aria-label="Number of stocks by verdict">']
    for i, v in enumerate(vs):
        y = 5 + i * rowh; w = (W - L - 70) * cnt[v] / mx
        parts.append(f'<text x="{L - 10}" y="{y + 19}" class="tick" text-anchor="end">{esc(v)}</text>')
        parts.append(f'<path d="M{L},{y + 6} h{max(w - 4, 0.5):.1f} a4,4 0 0 1 4,4 v10 a4,4 0 0 1 -4,4 h-{max(w - 4, 0.5):.1f} z" class="bar"><title>{esc(v)}: {cnt[v]}</title></path>')
        parts.append(f'<text x="{L + w + 8:.1f}" y="{y + 19}" class="val">{cnt[v]:,} <tspan class="muted">({100 * cnt[v] / total:.1f}%)</tspan></text>')
    parts.append('</svg>')
    return ''.join(parts)

def table_rows(rows, cols):
    out = []
    for m in rows:
        out.append('<tr>' + ''.join(f'<td class="{c[2]}">{c[1](m)}</td>' for c in cols) + '</tr>')
    return ''.join(out)

def main():
    src, out_html = sys.argv[1], sys.argv[2]
    hold_path = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None
    asof = sys.argv[4] if len(sys.argv) > 4 else datetime.date.today().strftime('%d %b %Y')
    rows = [json.loads(l) for l in open(src)]
    for m in rows:
        m.setdefault('verdict', 'No data')
    scored = [m for m in rows if m['verdict'] != 'No data']
    holdings = []
    if hold_path:
        for r in csv.DictReader(open(hold_path)):
            holdings.append(r['Symbol'].strip())
    hs = set(holdings)
    cnt = Counter(m['verdict'] for m in rows)
    total = len(rows)
    key = lambda m: -((m.get('B') or 0) + (m.get('M') or 0))
    buys = sorted([m for m in scored if m['verdict'] == 'Berkshire Buy'], key=key)
    split = sorted([m for m in scored if m['verdict'] == 'Split decision'], key=key)
    wonderful = sorted([m for m in scored if m['verdict'] == 'Wonderful business, wait for price'], key=lambda m: -((m.get('BQ') or 0) + (m.get('MQ') or 0)))
    hold_rows = sorted([m for m in rows if m['symbol'] in hs], key=key)

    def buyprice(m):
        if not m.get('iv_ps'): return '–'
        need = m.get('b_need', 0.15)
        return f'₹{m["iv_ps"] * (1 - need):,.0f}'
    wcols = [
        ('Stock', lambda m: f'<a href="#c-{esc(m["symbol"])}" onclick="openRow(\'{esc(m["symbol"])}\');return false"><b>{esc(m["symbol"])}</b></a><br><span class="muted">{esc(m.get("name"))}</span>', ''),
        ('Buffett', lambda m: num(m.get('B')), 'n'), ('Munger', lambda m: num(m.get('M')), 'n'),
        ('Quality B/M', lambda m: f'{num(m.get("BQ"))} / {num(m.get("MQ"))}', 'n'),
        ('Price', lambda m: f'₹{m["price"]:,.0f}' if m.get('price') else '–', 'n'),
        ('Value / share', lambda m: f'₹{m["iv_ps"]:,.0f}' if m.get('iv_ps') else '–', 'n'),
        ("Buffett's price", buyprice, 'n'),
        ('P/E', lambda m: num(m.get('pe'), 0), 'n'),
        ('Price implies', lambda m: (pct(m.get('g_implied')) + ' growth' if m.get('g_implied') is not None else (pct(m.get('roe_implied')) + ' ROE' if m.get('roe_implied') is not None else esc(m.get('g_implied_flag') or '–'))), ''),
        ('Delivered', lambda m: pct(m.get('g_hist')), 'n'),
    ]
    wtable = '<table class="tbl"><thead><tr>' + ''.join(f'<th class="{c[2]}">{c[0]}</th>' for c in wcols) + '</tr></thead><tbody>' + table_rows(wonderful, wcols) + '</tbody></table>'

    # compact data for the interactive table
    def r(x, nd=1): return None if x is None else round(x, nd)
    data = []
    for m in rows:
        data.append({'s': m['symbol'], 'n': m.get('name'), 'bd': m.get('board'), 'v': m['verdict'], 'B': m.get('B'), 'M': m.get('M'),
                     'BQ': m.get('BQ'), 'MQ': m.get('MQ'), 'b': [m.get(f'B{i}') for i in range(1, 7)], 'm': [m.get(f'M{i}') for i in range(1, 7)],
                     'ar': m.get('archetype'), 'ind': m.get('industry'), 'mc': r(m.get('mcap'), 0), 'px': r(m.get('price'), 1), 'pe': r(m.get('pe'), 1),
                     'rc': r(m.get('roce_med')), 're': r(m.get('roe_med')), 'de': m.get('de'), 'mos': r(m.get('mos'), 3), 'iv': r(m.get('iv_ps'), 0),
                     'q': m.get('quality_note'), 'mo': m.get('moat_note'), 'p': m.get('price_note'), 'bl': lens(m, 'B'), 'ml': lens(m, 'M'),
                     'h': m['symbol'] in hs, 'hy': m.get('hist_years')})
    js_data = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

    n_sc = len(scored)
    kpis = [('Stocks listed', f'{total:,}'), ('Scored', f'{n_sc:,}'), ('Berkshire Buy', cnt.get('Berkshire Buy', 0)),
            ('Split decision', cnt.get('Split decision', 0)), ('Wonderful, wait', cnt.get('Wonderful business, wait for price', 0)),
            ('Rejected / too hard', cnt.get('Reject', 0) + cnt.get('Too hard', 0))]
    kpi_html = ''.join(f'<div class="kpi"><div class="kv">{v}</div><div class="kl">{esc(k)}</div></div>' for k, v in kpis)
    buys_html = ''.join(card(m) for m in buys) or '<p class="empty">No stock passes both filters at today\'s prices.</p>'
    split_html = ''.join(card(m) for m in split) or '<p class="empty">None.</p>'
    hold_html = ''.join(card(m) for m in hold_rows) if hold_rows else '<p class="empty">No holdings file supplied.</p>'
    missing_h = [h for h in holdings if h not in {m['symbol'] for m in rows}]
    if missing_h: hold_html += f'<p class="muted">Not found in the NSE list: {esc(", ".join(missing_h))}</p>'

    page = TEMPLATE
    repl = {
        '%%ASOF%%': esc(asof), '%%KPIS%%': kpi_html, '%%VBARS%%': verdict_bars(cnt, total), '%%SCATTER%%': scatter_svg(scored),
        '%%BUYS%%': buys_html, '%%NBUY%%': str(len(buys)), '%%SPLIT%%': split_html, '%%NSPLIT%%': str(len(split)),
        '%%WTABLE%%': wtable, '%%NW%%': str(len(wonderful)), '%%HOLD%%': hold_html, '%%NH%%': str(len(hold_rows)),
        '%%DATA%%': js_data, '%%VOPTS%%': ''.join(f'<option>{esc(v)}</option>' for v in VERDICTS if cnt.get(v)),
        '%%NSCORED%%': f'{n_sc:,}', '%%NTOTAL%%': f'{total:,}',
    }
    for k, v in repl.items(): page = page.replace(k, str(v))
    open(out_html, 'w').write(page)

    # exports
    base = os.path.splitext(out_html)[0]
    cols = ['symbol', 'name', 'board', 'verdict', 'B', 'M', 'BQ', 'MQ', 'B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6',
            'archetype', 'industry', 'mcap', 'price', 'pe', 'roce_med', 'roce_min', 'roe_med', 'roa_med', 'de', 'cash_conv', 'loss_years', 'hist_years',
            'iv_ps', 'mos', 'g_implied', 'g_hist', 'quality_note', 'moat_note', 'price_note', 'buffett_lens', 'munger_lens', 'b_caps', 'm_caps']
    with open(base + '.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(cols)
        for m in sorted(rows, key=key):
            w.writerow(['; '.join(m.get(c) or []) if c in ('b_caps', 'm_caps') else (lens(m, 'B') if c == 'buffett_lens' else lens(m, 'M') if c == 'munger_lens' else m.get(c)) for c in cols])
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = 'Scores'
        ws.append(cols)
        for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F3A5F'); c.alignment = Alignment(wrap_text=True, vertical='top')
        for m in sorted(rows, key=key):
            ws.append(['; '.join(m.get(c) or []) if c in ('b_caps', 'm_caps') else (lens(m, 'B') if c == 'buffett_lens' else lens(m, 'M') if c == 'munger_lens' else m.get(c)) for c in cols])
        widths = {'symbol': 13, 'name': 30, 'verdict': 26, 'archetype': 26, 'industry': 26, 'quality_note': 60, 'moat_note': 60, 'price_note': 60, 'buffett_lens': 50, 'munger_lens': 50}
        for i, c in enumerate(cols, 1): ws.column_dimensions[get_column_letter(i)].width = widths.get(c, 9)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                h = cols[c.column - 1]
                if h in ('mos', 'g_implied', 'g_hist'): c.number_format = '0%'
                elif h in ('mcap', 'iv_ps', 'price'): c.number_format = '#,##0'
                elif h in ('cash_conv', 'de'): c.number_format = '0.00'
        ws.freeze_panes = 'C2'; ws.auto_filter.ref = ws.dimensions
        wb.save(base + '.xlsx')
    except Exception as e:
        print('xlsx skipped:', e)
    print('wrote', out_html, len(rows), 'rows;', dict(cnt))

TEMPLATE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Would Buffett & Munger buy it? NSE India scorecard</title>
<style>
:root{color-scheme:light;--page:#f9f9f9;--surface:#ffffff;--ink:#191919;--ink2:#666666;--grid:#e7e7e7;--axis:#c2c2c2;--ring:rgba(11,11,11,.10);
--s1:#257de0;--s2:#f47230;--s0:#b9b9b9;--zone:rgba(37,125,224,.07);--bar:#257de0;
--v0:#dff3e2;--v1:#dcebfb;--v2:#fdf0d5;--v3:#fbe7da;--v4:#ece9fb;--v5:#ededed;--v6:#efe7f6;--v7:#fbe0e0;--v8:#f1f1f1}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;--page:#0b0b0b;--surface:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--ring:rgba(255,255,255,.10);
--s1:#338ced;--s2:#e76624;--s0:#5a5a5a;--zone:rgba(51,140,237,.10);--bar:#338ced;
--v0:#16341b;--v1:#14283f;--v2:#3a2e12;--v3:#3d2416;--v4:#251f45;--v5:#2a2a2a;--v6:#2e2338;--v7:#421c1c;--v8:#262626}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 20px 80px}h1{font-size:30px;line-height:1.2;margin:0 0 6px}h2{font-size:22px;margin:42px 0 10px;padding-top:8px;border-top:1px solid var(--grid)}
h3{font-size:17px;margin:0}.sub{color:var(--ink2);margin:0 0 18px}.muted{color:var(--ink2)}nav{position:sticky;top:0;z-index:5;background:var(--page);padding:10px 0;border-bottom:1px solid var(--grid);display:flex;gap:14px;flex-wrap:wrap;font-size:14px}
nav a{color:var(--ink2);text-decoration:none}nav a:hover{color:var(--ink)}a{color:var(--s1)}
.disc{background:var(--surface);border:1px solid var(--ring);border-left:4px solid var(--s2);padding:12px 16px;border-radius:8px;font-size:14px;margin:16px 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0}.kpi{background:var(--surface);border:1px solid var(--ring);border-radius:10px;padding:14px 16px}
.kv{font-size:28px;font-weight:650}.kl{color:var(--ink2);font-size:13px}
.panel{background:var(--surface);border:1px solid var(--ring);border-radius:10px;padding:16px;margin:12px 0}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:860px){.two{grid-template-columns:1fr}}
.viz{width:100%;height:auto;font-size:12px}.viz .grid{stroke:var(--grid);stroke-width:1}.viz .tick{fill:var(--ink2);font-size:12px;font-variant-numeric:tabular-nums}.viz .axt{fill:var(--ink2);font-size:12px}
.viz .zone{fill:var(--zone)}.viz .zl{fill:var(--ink2);font-size:11px}.viz .pt{stroke:var(--surface);stroke-width:2;cursor:pointer}.viz .g0{fill:var(--s0);opacity:.55}.viz .g1{fill:var(--s1)}.viz .g2{fill:var(--s2)}
.viz .pt:hover{stroke:var(--ink)}.viz .dl{fill:var(--ink);font-size:11px;font-weight:600}.viz .bar{fill:var(--bar)}.viz .val{fill:var(--ink);font-size:12px;font-variant-numeric:tabular-nums}.viz .muted{fill:var(--ink2)}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--ink2);margin-top:6px}.legend i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:-1px}
#tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--ring);box-shadow:0 4px 18px rgba(0,0,0,.12);border-radius:8px;padding:8px 10px;font-size:12px;white-space:pre-line;display:none;z-index:20;max-width:300px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:14px}@media(max-width:620px){.cards{grid-template-columns:1fr}}
.card{background:var(--surface);border:1px solid var(--ring);border-radius:12px;padding:16px 18px}.card header{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;margin-bottom:8px}
.card .nm{font-weight:400;color:var(--ink2);font-size:14px}.meta{color:var(--ink2);font-size:12.5px;margin-top:2px}.card p{margin:6px 0;font-size:14px}
.badge{font-size:12px;font-weight:600;padding:3px 9px;border-radius:999px;white-space:nowrap;border:1px solid var(--ring)}
.v0{background:var(--v0)}.v1{background:var(--v1)}.v2{background:var(--v2)}.v3{background:var(--v3)}.v4{background:var(--v4)}.v5{background:var(--v5)}.v6{background:var(--v6)}.v7{background:var(--v7)}.v8{background:var(--v8)}
.scores{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:6px 0 10px}.who .big{font-size:26px;font-weight:650}.who small{font-size:13px;color:var(--ink2);font-weight:400}.wl{font-size:12px;color:var(--ink2);margin:-4px 0 6px}
.sb{display:grid;grid-template-columns:128px 1fr 30px;align-items:center;gap:6px;font-size:12px;margin:2px 0}.sbl{color:var(--ink2)}.sbt{height:6px;background:var(--grid);border-radius:4px;overflow:hidden}.sbf{display:block;height:100%;background:var(--s1);border-radius:4px}.sbv{text-align:right;font-variant-numeric:tabular-nums}
.lens{background:var(--page);border-radius:8px;padding:6px 10px}.bespoke{border-left:3px solid var(--s1);padding-left:10px}.caps{font-size:12.5px;color:var(--ink2)}
.tbl{width:100%;border-collapse:collapse;font-size:13.5px;background:var(--surface)}.tbl th,.tbl td{padding:7px 8px;border-bottom:1px solid var(--grid);text-align:left;vertical-align:top}.tbl th{font-size:12px;color:var(--ink2);font-weight:600;position:sticky;top:44px;background:var(--surface);cursor:pointer;white-space:nowrap}
.tbl td.n,.tbl th.n{text-align:right;font-variant-numeric:tabular-nums}.tbl tr.det td{background:var(--page)}.wrap{overflow-x:auto;border:1px solid var(--ring);border-radius:10px}
.ctrl{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:10px 0}.ctrl input[type=search]{flex:1;min-width:220px;padding:8px 10px;border:1px solid var(--axis);border-radius:8px;background:var(--surface);color:var(--ink);font-size:14px}
.ctrl select,.ctrl button{padding:7px 9px;border:1px solid var(--axis);border-radius:8px;background:var(--surface);color:var(--ink);font-size:13.5px}.ctrl button{cursor:pointer}
.pg{display:flex;gap:10px;align-items:center;justify-content:flex-end;margin:8px 0;color:var(--ink2);font-size:13px}
.empty{color:var(--ink2);font-style:italic}ul.tight{margin:6px 0 6px 18px;padding:0}ul.tight li{margin:3px 0}
.det .grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:760px){.det .grid2{grid-template-columns:1fr}}
</style></head><body><main>
<h1>Would Buffett &amp; Munger buy it?</h1>
<p class="sub">Every NSE-listed stock judged against Warren Buffett's and Charlie Munger's written philosophy. Both men must approve. Data as of %%ASOF%%.</p>
<nav><a href="#summary">Summary</a><a href="#minds">The two filters</a><a href="#buys">Berkshire Buys (%%NBUY%%)</a><a href="#split">Split decisions (%%NSPLIT%%)</a><a href="#wonderful">Wonderful, wait (%%NW%%)</a><a href="#holdings">Your holdings (%%NH%%)</a><a href="#all">All stocks</a><a href="#method">Method</a></nav>
<div class="disc"><b>Not investment advice.</b> This applies a documented framework, built from the Berkshire Hathaway letters (1977–2025) and Munger's talks, to public financial data. It describes what that framework concludes. It is not a recommendation to buy or sell anything, and I am not a licensed adviser. Numbers come from Screener.in pages fetched on the date above and may contain errors. Check them before acting.</div>

<section id="summary"><h2>Summary</h2>
<div class="kpis">%%KPIS%%</div>
<div class="two">
<div class="panel"><b>Verdicts across the NSE</b><p class="muted" style="margin:2px 0 8px;font-size:13px">%%NSCORED%% of %%NTOTAL%% listings scored. The rest had no usable financial page.</p>%%VBARS%%</div>
<div class="panel"><b>Buffett score vs Munger score</b><p class="muted" style="margin:2px 0 8px;font-size:13px">Each dot is a stock. Hover for the name. Approval also needs the price tests and no hard caps.</p>%%SCATTER%%
<div class="legend"><span><i style="background:var(--s1)"></i>Approved by both or one</span><span><i style="background:var(--s2)"></i>Quality business, price fails</span><span><i style="background:var(--s0)"></i>Other</span></div></div>
</div></section>

<section id="minds"><h2>The two filters, as Buffett and Munger wrote them</h2>
<div class="two">
<div class="panel"><b>Buffett: four filters and a price</b>
<ul class="tight">
<li><b>A business I can understand.</b> Stay inside the circle of competence, and know where its edge is (1977, 1996).</li>
<li><b>Favourable long-term economics.</b> A durable moat shows up as high returns on capital with little debt (1986, 2007). He sorts businesses into great (See's), good and gruesome (airlines).</li>
<li><b>Able and honest managers</b> who think like owners. Test: each rupee retained should create at least a rupee of market value (1983–84). Buybacks only below value. No EBITDA games.</li>
<li><b>A sensible price.</b> Value is the discounted cash a business will hand out over its life (2000). Prefer a wonderful company at a fair price to a fair company at a wonderful price (1989). Mr. Market is there to serve you, not guide you (1987).</li>
<li><b>Avoid leverage and turnarounds.</b> Never risk what you need for what you merely want. Turnarounds seldom turn (1979, 1980).</li>
</ul></div>
<div class="panel"><b>Munger: invert, check incentives, demand quality</b>
<ul class="tight">
<li><b>A stock's long-run return converges on the business's return on capital.</b> Earn 6% on capital for 40 years and you end up near 6%, even if you bought cheap.</li>
<li><b>Invert.</b> Ask first how this investment could ruin you: debt, fraud, disruption, regulation.</li>
<li><b>Incentives drive behaviour.</b> Any doubt about the people is disqualifying. Promoter pledges and serial dilution count as doubts.</li>
<li><b>Lollapalooza moats</b> come from several advantages reinforcing each other (brand, scale, network, habit).</li>
<li><b>Opportunity cost is the yardstick.</b> If it can't beat an index fund at about 12%, pass. The rest goes in the too-hard pile, and you sit on your hands until a fat pitch comes.</li>
</ul></div></div>
<p class="muted" style="font-size:13.5px">How the scores work: Buffett = understandable (10%) + moat evidence (25%) + financial strength (15%) + predictability (15%) + management (15%) + price (20%). Munger = return on capital (30%) + moat/lollapalooza (15%) + integrity &amp; incentives (20%) + inversion/ruin risk (15%) + runway (10%) + fair price (10%). Hard caps apply for losses, leverage, promoter pledges, short records, sub-par returns and integrity doubts. <b>Berkshire Buy</b> means both approve. Buffett approves at a score of 7+ with a margin of safety (≥0% for wonderful businesses, ≥15% for good ones). Munger approves at 7+, with quality 7.5+ and a price no more than 10% above conservative value.</p>
</section>

<section id="buys"><h2>Berkshire Buys: both filters pass (%%NBUY%%)</h2><div class="cards">%%BUYS%%</div></section>
<section id="split"><h2>Split decisions: one approves, the other doesn't (%%NSPLIT%%)</h2><p class="muted">These fail your rule that both must agree. They are shown because the disagreement itself is informative.</p><div class="cards">%%SPLIT%%</div></section>
<section id="wonderful"><h2>Wonderful businesses, waiting for a fat pitch (%%NW%%)</h2>
<p class="muted">Both men would like to own these, but not at today's price. "Buffett's price" is the conservative value per share, less a 15% margin of safety for businesses below the top tier. "Price implies" is the 10-year growth (or ROE, for lenders) needed to earn a 12% return from today's price.</p>
<div class="wrap">%%WTABLE%%</div></section>
<section id="holdings"><h2>Your holdings, judged by the same rules (%%NH%%)</h2><p class="muted">Same scoring, same caps, no special treatment.</p><div class="cards">%%HOLD%%</div></section>

<section id="all"><h2>All NSE stocks</h2>
<div class="ctrl"><input type="search" id="q" placeholder="Search symbol, company or industry…"><select id="fv"><option value="">All verdicts</option>%%VOPTS%%</select>
<select id="fb"><option value="">Main + SME</option><option value="main">Main board</option><option value="sme">SME</option></select><label><input type="checkbox" id="fh"> My holdings</label>
<button id="dl">Download CSV of view</button></div>
<div class="wrap"><table class="tbl" id="T"><thead><tr><th data-k="s">Stock</th><th data-k="v">Verdict</th><th data-k="B" class="n">Buffett</th><th data-k="M" class="n">Munger</th><th data-k="mc" class="n">Mcap ₹Cr</th><th data-k="pe" class="n">P/E</th><th data-k="rc" class="n">ROCE med</th><th data-k="re" class="n">ROE med</th><th data-k="de" class="n">D/E</th><th data-k="mos" class="n">MoS</th><th data-k="ar">Archetype</th></tr></thead><tbody></tbody></table></div>
<div class="pg"><span id="info"></span><button id="pv">‹ Prev</button><button id="nx">Next ›</button></div>
</section>

<section id="method"><h2>Method, data and caveats</h2>
<div class="panel">
<ul class="tight">
<li><b>Sources of the personality:</b> all 49 Berkshire Hathaway shareholder letters (1977–2025) and the November 2025 note, read in full. Munger's <i>Psychology of Human Misjudgment</i> (1995), the 1994 USC <i>Worldly Wisdom</i> talk, the 1986 Harvard School speech and his 2014 essay on the Berkshire system. Each was distilled into year-tagged rules in the skill's reference files.</li>
<li><b>Financial data:</b> Screener.in company pages (12 years of annual P&amp;L, balance sheet, cash flow, ratios, quarterly shareholding), consolidated where available. The universe is NSE's equity and SME lists.</li>
<li><b>Valuation:</b> owner-earnings DCF with a 12% hurdle (10-year G-sec at 7.3% plus an equity premium; roughly the Nifty's long-run return). Growth is set at 80% of history, capped at 8–15% by return on capital. Reinvestment is tied to the return on new capital, so growth only adds value when returns exceed 12%. Commodities and cyclicals get mid-cycle earnings and no moat premium after year 10. Lenders use an excess-return (ROE vs 12%) model.</li>
<li><b>What the numbers cannot see:</b> moat changes that are underway (new competitors, regulation, AI disruption), management character and group-level risks. Company-specific judgements are recorded as overrides and noted on each card.</li>
<li><b>Known blind spots:</b> insurers (embedded value isn't in the data, so they're capped pending manual review). Demerged or newly listed companies (short records). Consolidated groups with lending arms (leverage looks inflated). Holding companies (look-through value is not computed, so they go to the too-hard pile).</li>
<li><b>Scale:</b> Berkshire's real size would restrict it to mega-caps. Here the philosophy is applied as Buffett would with modest capital.</li>
</ul></div></section>
</main><div id="tip"></div>
<script>
const D=%%DATA%%;
const tip=document.getElementById('tip');
document.querySelectorAll('.pt').forEach(c=>{c.addEventListener('mousemove',e=>{tip.style.display='block';tip.textContent=c.dataset.t;tip.style.left=(e.clientX+14)+'px';tip.style.top=(e.clientY+14)+'px'});c.addEventListener('mouseleave',()=>tip.style.display='none');c.addEventListener('click',()=>openRow(c.dataset.s))});
let rows=D.slice(),sortK='B',sortDir=-1,page=0,open=null;const PS=100;
const f1=x=>x==null?'–':(+x).toFixed(1), f0=x=>x==null?'–':Math.round(x).toLocaleString('en-IN'), pc=x=>x==null?'–':(x<=-9?'≤-100%':Math.round(x*100)+'%');
const vcls={};[...document.querySelectorAll('#fv option')].slice(1).forEach(o=>{});
const VORD=['Berkshire Buy','Split decision','Wonderful business, wait for price','Good business, too expensive','Watchlist','Cheap but not wonderful','Too hard','Reject','No data'];
function badge(v){return `<span class="badge v${VORD.indexOf(v)}">${v}</span>`}
function apply(){const q=document.getElementById('q').value.trim().toLowerCase(),fv=document.getElementById('fv').value,fb=document.getElementById('fb').value,fh=document.getElementById('fh').checked;
rows=D.filter(d=>(!q||(d.s+' '+(d.n||'')+' '+(d.ind||'')+' '+(d.ar||'')).toLowerCase().includes(q))&&(!fv||d.v===fv)&&(!fb||d.bd===fb)&&(!fh||d.h));
rows.sort((a,b)=>{let x=a[sortK],y=b[sortK];if(sortK==='v'){x=VORD.indexOf(x);y=VORD.indexOf(y)}if(x==null)return 1;if(y==null)return -1;return (x>y?1:x<y?-1:0)*sortDir});page=0;render()}
function esc(s){return (s==null?'':String(s)).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function render(){const tb=document.querySelector('#T tbody');const sl=rows.slice(page*PS,page*PS+PS);let h='';
for(const d of sl){h+=`<tr data-s="${esc(d.s)}" style="cursor:pointer"><td><b>${esc(d.s)}</b>${d.h?' ★':''}<br><span class="muted">${esc(d.n)}</span></td><td>${badge(d.v)}</td><td class="n">${f1(d.B)}</td><td class="n">${f1(d.M)}</td><td class="n">${f0(d.mc)}</td><td class="n">${f1(d.pe)}</td><td class="n">${d.rc==null?'–':d.rc+'%'}</td><td class="n">${d.re==null?'–':d.re+'%'}</td><td class="n">${d.de==null?'–':d.de}</td><td class="n">${pc(d.mos)}</td><td>${esc(d.ar)}</td></tr>`;
if(open===d.s){const bl=['Understandable','Moat evidence','Financial strength','Predictability','Management','Price'],ml=['Return on capital','Moat / lollapalooza','Integrity & incentives','Inversion','Runway','Fair price'];
const sb=(v,l)=>l.map((x,i)=>`${x} <b>${f1(v[i])}</b>`).join(' · ');
h+=`<tr class="det"><td colspan="11"><div class="grid2"><div><p><b>Quality.</b> ${esc(d.q)}</p><p><b>Moat.</b> ${esc(d.mo)}</p><p><b>Price.</b> ${esc(d.p)}</p></div><div><p><b>Buffett lens:</b> ${esc(d.bl)}</p><p><b>Munger lens:</b> ${esc(d.ml)}</p><p class="muted" style="font-size:12.5px">Buffett: ${d.b?sb(d.b,bl):'–'}<br>Munger: ${d.m?sb(d.m,ml):'–'}<br>Industry: ${esc(d.ind)} · history ${d.hy||'–'} yrs · value/share ${d.iv?'₹'+f0(d.iv):'–'} · price ${d.px?'₹'+d.px:'–'}</p></div></div></td></tr>`}}
tb.innerHTML=h||'<tr><td colspan="11" class="empty">No matches.</td></tr>';
document.getElementById('info').textContent=`${rows.length.toLocaleString()} stocks · page ${page+1} of ${Math.max(1,Math.ceil(rows.length/PS))}`;
tb.querySelectorAll('tr[data-s]').forEach(tr=>tr.onclick=()=>{open=open===tr.dataset.s?null:tr.dataset.s;render()})}
function openRow(s){document.getElementById('q').value=s;document.getElementById('fv').value='';document.getElementById('fb').value='';document.getElementById('fh').checked=false;apply();open=s;render();document.getElementById('all').scrollIntoView({behavior:'smooth'})}
document.querySelectorAll('#T th').forEach(th=>th.onclick=()=>{const k=th.dataset.k;if(sortK===k)sortDir*=-1;else{sortK=k;sortDir=(k==='s'||k==='v'||k==='ar'||k==='de'||k==='pe')?1:-1}apply()});
['q','fv','fb','fh'].forEach(id=>document.getElementById(id).addEventListener('input',apply));
document.getElementById('pv').onclick=()=>{if(page>0){page--;render()}};document.getElementById('nx').onclick=()=>{if((page+1)*PS<rows.length){page++;render()}};
document.getElementById('dl').onclick=()=>{const cols=['s','n','v','B','M','mc','pe','rc','re','de','mos','ar','q','mo','p','bl','ml'];const csv=[cols.join(',')].concat(rows.map(d=>cols.map(k=>{const v=d[k]==null?'':String(d[k]);return '"'+v.replace(/"/g,'""')+'"'}).join(','))).join('\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='buffett_munger_view.csv';a.click()};
apply();
</script></body></html>'''

if __name__ == '__main__':
    main()
