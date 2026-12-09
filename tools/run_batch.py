"""Run one Buffett-Munger batch over the next N not-yet-analysed stocks.

Usage:
  python3 -I tools/run_batch.py <workdir> <done_symbols.txt> [N=50] [batch_no]

- Universe: queue/universe_1k_1L.csv (NSE main + SME stocks, mcap Rs 1,000-1,00,000 cr on 2026-12-08),
  processed in rank order (largest first).
- done_symbols.txt: one symbol per line, already analysed in earlier batches (built from Google Drive).
- Writes into <workdir>:
    batch_symbols.txt           the N symbols picked
    nse/EQUITY_L.csv, nse/SME_EQUITY_L.csv   batch-only lists for the crawler
    screener/pages/*.html.gz    downloaded Screener pages (untrusted data)
    parsed.jsonl, scores.jsonl, scores.csv
    report.html                 full searchable HTML report for the batch
    summary.csv                 compact table for Google Drive (also the "done" manifest)
"""
import sys, os, csv, json, subprocess, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK = os.path.join(REPO, '.claude', 'skills', 'buffett-munger-analyst')
W = os.path.abspath(sys.argv[1])
done_path = sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 50
BATCH = sys.argv[4] if len(sys.argv) > 4 else ''

done = set()
if os.path.exists(done_path):
    done = {l.strip().upper() for l in open(done_path) if l.strip()}

uni = list(csv.DictReader(open(os.path.join(REPO, 'queue', 'universe_1k_1L.csv'))))
# Lenders (banks, NBFCs, HFCs, MFIs, development lenders, card issuers - main income is interest on loans) and
# alcoholic-beverage makers are excluded by the user: status == 'excluded' in the queue (reason in exclude_reason).
# Other financial companies (insurers, AMCs, brokers, exchanges, holding cos) stay in scope.
eligible = [r for r in uni if r.get('status') != 'excluded']
pending = [r for r in eligible if r['symbol'].upper() not in done]
pick = pending[:N]
print(f'universe {len(uni)} | excluded {len(uni) - len(eligible)} | done {len(done)} | pending {len(pending)} | picking {len(pick)}', flush=True)
if not pick:
    print('ALL_DONE'); sys.exit(0)

os.makedirs(f'{W}/nse', exist_ok=True)
with open(f'{W}/batch_symbols.txt', 'w') as f:
    f.write('\n'.join(r['symbol'] for r in pick) + '\n')

# batch-only listing files for the crawler (main board rows keep the real listing date)
eq_rows = list(csv.reader(open(os.path.join(REPO, 'nse', 'EQUITY_L.csv'), newline='')))
hdr, eq = eq_rows[0], {x[0].strip(): x for x in eq_rows[1:] if x}
main_syms = [r['symbol'] for r in pick if r['series'] != 'SME']
sme_syms = [r['symbol'] for r in pick if r['series'] == 'SME']
with open(f'{W}/nse/EQUITY_L.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(hdr)
    for s in main_syms:
        if s in eq: w.writerow(eq[s])
with open(f'{W}/nse/SME_EQUITY_L.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(hdr)
    for r in pick:
        if r['series'] == 'SME': w.writerow([r['symbol'], r['name'], 'SM', '', '', '', '', ''])
with open(f'{W}/universe.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['symbol', 'board', 'company', 'series'])
    for r in pick:
        w.writerow([r['symbol'], 'sme' if r['series'] == 'SME' else 'main', r['name'], r['series']])

def preflight():
    """Fail fast if Screener can't be reached (e.g. sandbox network allowlist)."""
    import urllib.request, time
    req = urllib.request.Request('https://www.screener.in/company/RELIANCE/',
                                 headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'})
    err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status == 200:
                    print('preflight: screener.in reachable', flush=True); return
                err = f'HTTP {r.status}'
        except Exception as e:
            err = f'{type(e).__name__}: {e}'
        time.sleep(10)
    print(f'SCREENER_UNREACHABLE: {err}', flush=True)
    sys.exit(2)

preflight()

def run(args):
    print('>>', ' '.join(args), flush=True)
    subprocess.run(['python3', '-I'] + args, check=True)

run([f'{SK}/scripts/crawl_screener.py', W])
run([f'{SK}/scripts/parse_screener.py', f'{W}/screener/pages', f'{W}/parsed.jsonl'])
run([f'{SK}/scripts/score.py', f'{W}/parsed.jsonl', f'{W}/scores', f'{SK}/data/overrides.json', f'{W}/universe.csv'])
asof = datetime.date.today().strftime('%d %b %Y')
run([f'{SK}/scripts/build_report.py', f'{W}/scores.jsonl', f'{W}/report.html', '-', asof])
run([os.path.join(REPO, 'tools', 'extract_events.py'), W])

# compact summary (keeps order of the batch)
by = {}
for line in open(f'{W}/scores.jsonl'):
    m = json.loads(line); by[m['symbol']] = m
cols = ['symbol', 'name', 'industry', 'mcap', 'price', 'pe', 'verdict', 'B', 'M', 'BQ', 'MQ',
        'roce_med', 'roce_min', 'roe_med', 'cash_conv', 'de', 'loss_years', 'hist_years',
        'iv_ps', 'mos', 'g_implied', 'g_hist', 'archetype']
def fmt(v):
    if isinstance(v, float): return f'{v:.4g}' if abs(v) < 1 else f'{v:.2f}'.rstrip('0').rstrip('.')
    return '' if v is None else v
with open(f'{W}/summary.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['batch', 'rank'] + cols)
    for r in pick:
        m = by.get(r['symbol'], {'symbol': r['symbol'], 'name': r['name'], 'verdict': 'No data'})
        m.setdefault('industry', r['industry']); m.setdefault('mcap', r['mcap_cr_2026-12-08'])
        w.writerow([BATCH, r['rank']] + [fmt(m.get(c)) for c in cols])
cnt = {}
for r in pick:
    v = by.get(r['symbol'], {}).get('verdict', 'No data'); cnt[v] = cnt.get(v, 0) + 1
print('VERDICTS', json.dumps(cnt), flush=True)
print('OK', W, flush=True)
