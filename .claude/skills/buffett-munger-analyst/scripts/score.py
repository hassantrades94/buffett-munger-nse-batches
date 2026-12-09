"""Score parsed Screener companies with the Buffett and Munger rubric (references/scoring-rubric.md).

Usage: python3 -I score.py <parsed.jsonl> <out_prefix> [overrides.json] [universe.csv]
Writes <out_prefix>.jsonl (full records) and <out_prefix>.csv (flat table).
universe.csv (optional): symbol,board,company,series — adds 'No data' rows for unscored listings.
"""
import sys, site; sys.path.append(site.getusersitepackages())
import json, math, re, statistics, csv

GSEC, R, G2 = 0.073, 0.12, 0.06

# ---------------------------------------------------------------- archetypes
# key: (label, understand, moat_prior, runway_prior, fragility, cyclical)
ARCH = {
 'tobacco':   ('Tobacco franchise', 9, 9, 4, 1.5, False),
 'staples':   ('Branded consumer staples', 9, 8, 7, 0.0, False),
 'liquor':    ('Branded alcobev', 8, 7, 7, 1.0, False),
 'agri':      ('Agri commodity / processing', 5, 3, 5, 1.5, True),
 'paints':    ('Paints / coatings brand', 9, 7, 7, 0.5, False),
 'jewellery': ('Jewellery & watches retail', 8, 5, 7, 1.0, False),
 'footwear':  ('Footwear brand', 7, 5, 7, 0.5, False),
 'apparel':   ('Apparel / garments', 5, 3, 5, 1.5, False),
 'retail':    ('Organised retail', 7, 5, 8, 1.0, False),
 'solar':     ('Solar module / cell maker (commodity, policy-driven)', 5, 2, 6, 3.0, True),
 'ems':       ('Electronics contract manufacturing (EMS)', 6, 3, 7, 1.5, False),
 'ecom':      ('Internet / e-commerce platform', 4, 4, 8, 2.0, False),
 'qsr':       ('Restaurants / QSR', 7, 4, 8, 1.0, False),
 'hotels':    ('Hotels & leisure', 6, 4, 7, 1.5, False),
 'travel':    ('Travel services', 5, 4, 7, 1.5, False),
 'durables':  ('Consumer durables / building products', 7, 4, 7, 1.0, False),
 'autos':     ('Automobile OEM', 7, 6, 6, 1.5, False),
 'autoanc':   ('Auto components', 6, 4, 6, 1.5, False),
 'pvtbank':   ('Private bank', 7, 6, 8, 1.0, False),
 'psubank':   ('Public sector bank', 6, 3, 6, 2.0, False),
 'sfb':       ('Small finance / other bank', 5, 3, 7, 2.0, False),
 'nbfc':      ('NBFC lender', 6, 4, 8, 2.0, False),
 'hfc':       ('Housing finance', 6, 4, 7, 2.0, False),
 'mfi':       ('Microfinance', 4, 2, 6, 3.0, False),
 'psufi':     ('Govt financial institution', 5, 3, 6, 2.0, False),
 'insurer':   ('Insurance', 7, 6, 8, 1.0, False),
 'insdist':   ('Insurance distribution / fintech', 5, 4, 8, 1.5, False),
 'amc':       ('Asset manager', 8, 7, 9, 1.0, False),
 'toll':      ('Market infrastructure toll bridge', 8, 8, 9, 1.0, False),
 'broker':    ('Broking / capital-market services', 6, 4, 7, 2.0, False),
 'holding':   ('Holding / investment company', 3, 3, 5, 1.0, False),
 'fintech':   ('Fintech', 4, 4, 8, 2.0, False),
 'itsvc':     ('IT services', 5, 5, 5, 2.0, False),
 'swprod':    ('Software products', 5, 5, 7, 1.5, False),
 'bpo':       ('BPO / KPO', 5, 3, 4, 2.5, False),
 'hardware':  ('IT hardware / electronics', 4, 3, 6, 2.0, False),
 'ems':       ('Electronics manufacturing (EMS)', 5, 3, 8, 1.5, False),
 'pharma':    ('Pharmaceuticals', 5, 4, 6, 1.5, False),
 'biotech':   ('Biotech', 3, 4, 6, 2.5, False),
 'hospital':  ('Hospitals', 6, 6, 8, 0.5, False),
 'diag':      ('Diagnostics / healthcare services', 6, 5, 7, 1.0, False),
 'medeq':     ('Medical devices & supplies', 5, 4, 7, 1.0, False),
 'cro':       ('CRDMO / research services', 5, 5, 7, 1.5, False),
 'cement':    ('Cement', 7, 5, 6, 1.0, True),
 'buildmat':  ('Building materials', 6, 4, 6, 1.0, False),
 'metals':    ('Metals & mining (commodity)', 4, 2, 4, 2.5, True),
 'oil':       ('Oil, refining & petrochem (commodity)', 4, 2, 4, 2.5, True),
 'gas':       ('Gas distribution / transmission', 6, 6, 6, 1.5, False),
 'lubes':     ('Lubricants brand', 7, 6, 3, 1.5, False),
 'utility':   ('Power utility (regulated)', 6, 4, 6, 1.0, False),
 'transmission': ('Power transmission (regulated monopoly)', 6, 6, 6, 0.5, False),
 'powertrade': ('Power trading / exchange', 6, 5, 6, 1.5, False),
 'telco':     ('Telecom operator', 6, 5, 6, 1.5, False),
 'towers':    ('Telecom infrastructure', 6, 5, 5, 2.0, False),
 'telequip':  ('Telecom equipment', 4, 3, 6, 2.0, False),
 'defense':   ('Defence & aerospace', 6, 6, 8, 1.0, False),
 'capgoods':  ('Capital goods / engineering', 6, 4, 7, 1.0, False),
 'epc':       ('EPC / construction contractor', 4, 2, 6, 2.5, False),
 'realty':    ('Real estate developer', 4, 3, 6, 2.0, True),
 'airline':   ('Airline', 3, 2, 7, 3.0, True),
 'airport':   ('Airports', 6, 7, 7, 1.0, False),
 'shipping':  ('Shipping (commodity)', 4, 2, 4, 2.5, True),
 'port':      ('Ports', 6, 6, 7, 1.0, False),
 'logistics': ('Logistics', 6, 4, 7, 1.0, False),
 'media':     ('Media & entertainment', 5, 3, 4, 2.0, False),
 'education': ('Education', 4, 3, 6, 2.0, False),
 'specchem':  ('Specialty chemicals', 5, 4, 6, 1.5, False),
 'commchem':  ('Commodity chemicals', 4, 2, 4, 2.0, True),
 'fert':      ('Fertilisers (subsidy-driven)', 4, 2, 4, 2.0, False),
 'agchem':    ('Agrochemicals', 5, 4, 5, 1.5, False),
 'gases':     ('Industrial gases', 7, 6, 6, 0.5, False),
 'textile':   ('Textiles (commodity)', 4, 2, 4, 2.0, True),
 'paper':     ('Paper & packaging', 4, 2, 4, 2.0, True),
 'packaging': ('Packaging', 5, 3, 5, 1.5, False),
 'trading':   ('Trading / distribution', 3, 2, 4, 2.0, False),
 'diversified': ('Diversified conglomerate', 3, 3, 5, 1.5, False),
 'services':  ('Business services', 5, 4, 6, 1.5, False),
 'waste':     ('Water / waste management', 5, 4, 7, 1.5, False),
 'leather':   ('Leather products', 4, 3, 4, 1.5, False),
}
# regexes are tried in order against the basic industry, then the industry name
ARCH_RX = [
 (r'Cigarette|Tobacco', 'tobacco'),
 (r'Breweries|Distilleries|Alcohol', 'liquor'),
 (r'Diversified FMCG|Personal Care|Household Products|Packaged Foods|Other Food Products|Dairy|Other Beverages|Soft Drink|Tea & Coffee|Biscuit|Confection|Food Products', 'staples'),
 (r'Edible Oil|Sugar|Meat|Seafood|Agricultural|Animal Feed|Seeds|Rice|Plantation', 'agri'),
 (r'^Paints', 'paints'),
 (r'Jewellery|Gems', 'jewellery'),
 (r'Footwear', 'footwear'),
 (r'Garments|Apparel', 'apparel'),
 (r'E-Retail|E-Commerce|Internet & Catalogue|Internet', 'ecom'),
 (r'Speciality Retail|Specialty Retail|Diversified Retail|Pharmacy Retail|Retail', 'retail'),
 (r'Restaurant', 'qsr'),
 (r'Hotel|Resort|Amusement|Recreation|Leisure', 'hotels'),
 (r'Tour|Travel', 'travel'),
 (r'Household Appliances|Consumer Electronics|Furniture|Houseware|Plastic Products - Consumer|Sanitary|Ceramic|Glass - Consumer|Stationary|Consumer Durables', 'durables'),
 (r'Passenger Cars|2/3 Wheelers|Tractor|Commercial Vehicles', 'autos'),
 (r'Auto Components|Tyres|Auto Dealer|Auto Ancillar', 'autoanc'),
 (r'Private Sector Bank', 'pvtbank'),
 (r'Public Sector Bank', 'psubank'),
 (r'Other Bank|Small Finance', 'sfb'),
 (r'Housing Finance', 'hfc'),
 (r'Microfinance', 'mfi'),
 (r'Financial Institution', 'psufi'),
 (r'Insurance Distributor', 'insdist'),
 (r'Life Insurance|General Insurance|Insurance', 'insurer'),
 (r'Asset Management', 'amc'),
 (r'Exchange and Data|Depositor|Clearing|Ratings', 'toll'),
 (r'Stockbroking|Financial Products Distributor|Capital Market|Investment Banking|Wealth', 'broker'),
 (r'Holding Compan|Investment Compan', 'holding'),
 (r'Fintech|Financial Technology', 'fintech'),
 (r'Non Banking Financial|NBFC|Other Financial Services|Finance', 'nbfc'),
 (r'Business Process Outsourcing|BPO|KPO', 'bpo'),
 (r'Software Products', 'swprod'),
 (r'Computers - Software|IT Enabled|Software & Consulting|IT - Software', 'itsvc'),
 (r'Computers Hardware|Hardware', 'hardware'),
 (r'Electronic Components|Electronics Manufacturing', 'ems'),
 (r'Biotechnology', 'biotech'),
 (r'Hospital', 'hospital'),
 (r'Healthcare Service|Diagnostic', 'diag'),
 (r'Medical Equipment|Medical Supplies', 'medeq'),
 (r'Healthcare Research|Analytics', 'cro'),
 (r'Pharmaceutical|Drug', 'pharma'),
 (r'Cement', 'cement'),
 (r'Plywood|Laminates|Granite|Marble|Construction Materials|Building', 'buildmat'),
 (r'Iron & Steel|Steel|Aluminium|Copper|Zinc|Ferro|Pig Iron|Sponge Iron|Industrial Minerals|Diversified Metals|Precious Metals|^Coal|Mining|Metals', 'metals'),
 (r'Lubricant', 'lubes'),
 (r'LPG|CNG|PNG|LNG|Gas Transmission|Gas Distribution|Trading - Gas', 'gas'),
 (r'Refineries|Oil Exploration|Oil Equipment|Petrochemical|Offshore|Petroleum', 'oil'),
 (r'Power - Transmission|Transmission', 'transmission'),
 (r'Power Trading', 'powertrade'),
 (r'Power Generation|Integrated Power|Power Distribution|Power', 'utility'),
 (r'Telecom - Cellular|Fixed line', 'telco'),
 (r'Telecom - Infrastructure', 'towers'),
 (r'Telecom', 'telequip'),
 (r'Aerospace|Defen[cs]e', 'defense'),
 (r'Civil Construction|Road Assets|Dredging|Construction$|Engineering & Construction', 'epc'),
 (r'Residential|Commercial Projects|Real Estate|Realty', 'realty'),
 (r'^Airline|Airline', 'airline'),
 (r'Airport', 'airport'),
 (r'Shipping', 'shipping'),
 (r'Port & Port|^Port', 'port'),
 (r'Logistic|Road Transport|Transport Related|Courier|Warehous', 'logistics'),
 (r'Broadcasting|Film|Digital Entertainment|Print Media|Advertising|Media|Entertainment|Publishing', 'media'),
 (r'Education', 'education'),
 (r'Industrial Gases', 'gases'),
 (r'Fertili[sz]er', 'fert'),
 (r'Pesticide|Agrochemical', 'agchem'),
 (r'Commodity Chemicals|Carbon Black|Dyes|Pigments|Alkali|Petrochemicals', 'commchem'),
 (r'Specialty Chemicals|Chemicals|Explosive', 'specchem'),
 (r'Textile|Jute|Spinning|Yarn|Fabric|Cotton', 'textile'),
 (r'Paper', 'paper'),
 (r'Packaging', 'packaging'),
 (r'Trading|Distributor', 'trading'),
 (r'Waste|Water', 'waste'),
 (r'Leather', 'leather'),
 (r'Diversified Commercial|Consulting|Commercial Services|Business Support', 'services'),
 (r'^Diversified$|Conglomerate', 'diversified'),
 (r'Heavy Electrical|Electrical|Cables|Electrodes|Refractor|Compressors|Pumps|Engines|Abrasives|Bearings|Castings|Forgings|Industrial|Machinery|Railway|Ship Building|Construction Vehicles|Engineered|Plastic Products|Glass|Rubber|Tools|Equipment', 'capgoods'),
]
MACRO_DEFAULT = {'IN01': 'specchem', 'IN02': 'durables', 'IN03': 'oil', 'IN04': 'staples', 'IN05': 'nbfc',
                 'IN06': 'pharma', 'IN07': 'capgoods', 'IN08': 'itsvc', 'IN09': 'services', 'IN10': 'telco',
                 'IN11': 'utility', 'IN12': 'diversified'}

PSU = set("""SBIN PNB BANKBARODA CANBK UNIONBANK BANKINDIA INDIANB IOB UCOBANK CENTRALBK MAHABANK PSB IDBI J&KBANK
LICI GICRE NIACL PFC RECLTD IRFC IREDA HUDCO IFCI ONGC OIL IOC BPCL HINDPETRO GAIL MRPL CHENNPETRO PETRONET
GSPL GUJGASLTD IGL MGL NTPC NTPCGREEN POWERGRID NHPC SJVN NLCINDIA GIPCL COALINDIA NMDC NSLNISP SAIL NATIONALUM
HINDCOPPER MOIL KIOCL GMDCLTD HAL BEL BHEL BEML BDL MAZDOCK COCHINSHIP GRSE MIDHANI IRCTC IRCON RVNL RAILTEL
CONCOR RITES NBCC ENGINERSIN NFL RCF FACT MADRASFERT GSFC GNFC SCI SCILAL MMTC STCINDIA ITDC BALMLAWRIE
ANDREWYU HMT MSTCLTD ITI MTNL LICHSGFIN SBICARD SBILIFE SBIFUNDS CANFINHOME GUJALKALI TNPL IRCON NHPC""".split())

# ---------------------------------------------------------------- helpers
def lin(x, x0, x1):
    if x is None: return None
    t = (x - x0) / (x1 - x0)
    return max(0.0, min(10.0, 10.0 * t))

def wavg(pairs, missing=4.0):
    tot = sum(w for _, w in pairs)
    return sum((missing if s is None else s) * w for s, w in pairs) / tot

def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None

def clamp(x, a, b): return max(a, min(b, x))

def cagr(a, b, n):
    if a is None or b is None or a <= 0 or b <= 0 or n <= 0: return None
    return (b / a) ** (1.0 / n) - 1

def r1(x, nd=1):
    return None if x is None else round(x, nd)

class T:
    """A Screener table addressed by column label."""
    def __init__(self, tbl):
        self.ok = bool(tbl)
        self.cols = [re.sub(r'\s+', ' ', c).replace(' (S)', '').strip() for c in tbl['cols']] if tbl else []
        self.rows = tbl['rows'] if tbl else {}
    def row(self, *names):
        for n in names:
            if n in self.rows: return self.rows[n]
        for k in self.rows:
            for n in names:
                if k.startswith(n): return self.rows[k]
        return None
    def get(self, names, col):
        r = self.row(*names) if isinstance(names, tuple) else self.row(names)
        if r is None or col not in self.cols: return None
        i = self.cols.index(col)
        return r[i] if i < len(r) else None

# ---------------------------------------------------------------- metrics
def classify(rec):
    mk = rec.get('market') or []
    ind = mk[-1][1] if mk else ''
    ind1 = mk[0][1] if mk else ''
    code = None
    if mk:
        m = re.search(r'/market/(IN\d\d)', mk[0][0]); code = m.group(1) if m else None
    key = None
    for rx, k in ARCH_RX:
        if re.search(rx, ind, re.I): key = k; break
    if key is None:
        for rx, k in ARCH_RX:
            if re.search(rx, ind1, re.I): key = k; break
    if key is None: key = MACRO_DEFAULT.get(code, 'services')
    return key, ind, ind1, code

# 2026: generative AI is deflating labour-arbitrage services; growth caps reflect the current run-rate, not the last decade
AI_EXPOSED = {'itsvc': 0.07, 'bpo': 0.05}
CASHLESS = {'broker', 'fintech', 'toll', 'insdist', 'holding', 'amc', 'nbfc', 'hfc', 'mfi', 'psufi', 'insurer', 'pvtbank', 'psubank', 'sfb'}

def compute(rec, ov):
    if ov.get('view') == 'standalone' and (rec.get('alt') or {}).get('view') == 'standalone':
        rec = dict(rec); alt = rec['alt']
        for k in ('profit-loss', 'balance-sheet', 'cash-flow', 'ratios', 'ranges'): rec[k] = alt[k]
        rec['view'] = 'standalone'
    pl, bs, cf, ra, sh = (T(rec.get(k)) for k in ('profit-loss', 'balance-sheet', 'cash-flow', 'ratios', 'shareholding'))
    top = rec.get('top') or {}
    m = {'symbol': rec['symbol'], 'name': rec.get('name'), 'view': rec.get('view')}
    key, ind, ind1, code = classify(rec)
    if ov.get('arch'): key = ov['arch']
    a = ARCH[key]
    m.update(industry=ind, sector=ind1, macro=code, arch_key=key, archetype=ov.get('label', a[0]))
    m['integrity_doubt'] = ov.get('integrity_doubt')
    m['incentive_conflict'] = ov.get('incentive_conflict')
    understand, moat_p, runway_p, frag, cyc = a[1], a[2], a[3], a[4], a[5]
    for k_ov, k_loc in (('understand', 'understand'), ('moat', 'moat_p'), ('runway', 'runway_p'), ('fragility', 'frag')):
        if k_ov in ov:
            if k_loc == 'understand': understand = ov[k_ov]
            elif k_loc == 'moat_p': moat_p = ov[k_ov]
            elif k_loc == 'runway_p': runway_p = ov[k_ov]
            else: frag = ov[k_ov]
    fin = pl.row('Financing Profit') is not None
    dep = bs.row('Deposits') is not None
    if key == 'insurer': ftype = 'insurer'
    elif fin and dep: ftype = 'bank'
    elif fin: ftype = 'nbfc'
    elif key == 'holding': ftype = 'holding'
    else: ftype = 'operating'
    m['ftype'] = ftype
    m['psu'] = rec['symbol'] in PSU or ov.get('psu', False)

    years = [c for c in pl.cols if c != 'TTM']
    np_all = [pl.get('Net Profit', c) for c in years]
    years = [c for c, v in zip(years, np_all) if v is not None]
    m['hist_years'] = len(years)
    W = years[-10:]; W5 = years[-5:]
    g = lambda tbl, names, cols: [tbl.get(names, c) for c in cols]
    NP = g(pl, 'Net Profit', W)
    EPS = g(pl, 'EPS in Rs', W)
    SALES = g(pl, ('Sales', 'Revenue'), W)
    OPM = g(pl, ('OPM %', 'Financing Margin %'), W)
    INT = g(pl, 'Interest', W)
    PBT = g(pl, 'Profit before tax', W)
    OI = g(pl, 'Other Income', W)
    PAY = g(pl, 'Dividend Payout %', W)
    TAX = g(pl, 'Tax %', W)
    ttm = pl.get('Net Profit', 'TTM') if 'TTM' in pl.cols else (NP[-1] if NP else None)
    m['np_ttm'] = ttm
    m['np_fy'] = NP[-1] if NP else None
    EQ = [None if bs.get('Equity Capital', c) is None else (bs.get('Equity Capital', c) or 0) + (bs.get('Reserves', c) or 0) for c in W]
    BOR = g(bs, ('Borrowings', 'Borrowing'), W)
    TA = g(bs, ('Total Assets', 'Total Liabilities'), W)
    CFO = g(cf, 'Cash from Operating Activity', W)
    FCF = g(cf, 'Free Cash Flow', W)
    ROCE = g(ra, 'ROCE %', W)
    ROEr = g(ra, 'ROE %', W)
    last_bs = bs.cols[-1] if bs.cols else None
    eq_last = None
    if last_bs:
        ec = bs.get('Equity Capital', last_bs); rs = bs.get('Reserves', last_bs)
        eq_last = None if ec is None else ec + (rs or 0)
    bor_last = bs.get(('Borrowings', 'Borrowing'), last_bs) if last_bs else None
    dep_last = bs.get('Deposits', last_bs) if last_bs else None
    ta_last = bs.get(('Total Assets', 'Total Liabilities'), last_bs) if last_bs else None
    m['equity'] = eq_last

    # market data
    mcap = top.get('Market Cap'); px = top.get('Current Price')
    m.update(mcap=mcap, price=px, pe=top.get('Stock P/E'), bv=top.get('Book Value'), dy=top.get('Dividend Yield'),
             high=top.get('High'), low=top.get('Low'), roce_now=top.get('ROCE'), roe_now=top.get('ROE'))
    m['pb'] = r1(px / top['Book Value'], 2) if px and top.get('Book Value') and top['Book Value'] > 0 else None

    # ranges
    rg = rec.get('ranges') or {}
    def rgv(title, k):
        d = rg.get(title) or {}
        v = d.get(k)
        return None if v is None else v / 100.0
    m['sales10'], m['sales5'], m['sales3'] = rgv('Compounded Sales Growth', '10 Years'), rgv('Compounded Sales Growth', '5 Years'), rgv('Compounded Sales Growth', '3 Years')
    m['profit10'], m['profit5'], m['profit3'] = rgv('Compounded Profit Growth', '10 Years'), rgv('Compounded Profit Growth', '5 Years'), rgv('Compounded Profit Growth', '3 Years')
    m['price10'], m['price5'], m['price3'], m['price1'] = (rgv('Stock Price CAGR', k) for k in ('10 Years', '5 Years', '3 Years', '1 Year'))

    # returns
    m['roce_med'] = med(ROCE); m['roce_min'] = min([x for x in ROCE if x is not None], default=None)
    rc = [x for x in ROCE if x is not None]
    m['roce_cv'] = (statistics.pstdev(rc) / abs(mean(rc))) if len(rc) >= 4 and mean(rc) else None
    m['roce_trend'] = (mean(rc[-3:]) / mean(rc[:3])) if len(rc) >= 6 and mean(rc[:3]) and mean(rc[:3]) > 0 else None
    roe_calc = []
    for i in range(1, len(W)):
        if NP[i] is not None and EQ[i] and EQ[i - 1] and EQ[i] > 0 and EQ[i - 1] > 0:
            roe_calc.append(100 * NP[i] / ((EQ[i] + EQ[i - 1]) / 2))
    roe_s = [x for x in ROEr if x is not None] or roe_calc
    m['roe_med'] = med(roe_s); m['roe_min'] = min(roe_s, default=None)
    m['roe_cv'] = (statistics.pstdev(roe_s) / abs(mean(roe_s))) if len(roe_s) >= 4 and mean(roe_s) else None
    m['roe5'] = med(roe_s[-5:]) if roe_s else None
    roa = []
    for i in range(1, len(W)):
        if NP[i] is not None and TA[i] and TA[i - 1]:
            roa.append(100 * NP[i] / ((TA[i] + TA[i - 1]) / 2))
    m['roa_med'] = med(roa)
    m['lev'] = r1(ta_last / eq_last, 1) if ta_last and eq_last and eq_last > 0 else None
    m['dep_share'] = (dep_last / (dep_last + (bor_last or 0))) if dep_last else (0.0 if ftype in ('nbfc',) else None)

    # incremental ROCE
    EBIT = [(p + (i or 0)) if p is not None else None for p, i in zip(PBT, INT)]
    CE = [(e + (b or 0)) if e is not None else None for e, b in zip(EQ, BOR)]
    m['inc_roce'] = None
    if len(W) >= 6:
        e0, e1 = mean(EBIT[:2]), mean(EBIT[-2:]); c0, c1 = mean(CE[:2]), mean(CE[-2:])
        if None not in (e0, e1, c0, c1):
            dE, dC = e1 - e0, c1 - c0
            if dC > 0.02 * max(c1, 1): m['inc_roce'] = clamp(100 * dE / dC, -50, 80)
            elif dE > 0: m['inc_roce'] = 80.0

    # cash quality
    pairs = [(c, n - 0.75 * max(o or 0, 0)) for c, n, o in zip(CFO, NP, OI) if c is not None and n is not None]
    sn = sum(n for _, n in pairs)
    m['cash_conv'] = (sum(c for c, _ in pairs) / sn) if len(pairs) >= 5 and sn > 0 else None
    pf = [(f, n) for f, n in zip(FCF, NP) if f is not None and n is not None]
    sn2 = sum(n for _, n in pf)
    m['fcf_conv'] = (sum(f for f, _ in pf) / sn2) if len(pf) >= 5 and sn2 > 0 else None
    fv = [f for f in FCF if f is not None]
    m['fcf_pos_frac'] = (sum(1 for f in fv if f > 0) / len(fv)) if len(fv) >= 5 else None

    # leverage & coverage
    if eq_last is not None and eq_last <= 0: m['de'] = 9.9          # negative net worth
    elif eq_last: m['de'] = r1((bor_last or 0) / eq_last, 2)
    else: m['de'] = None
    if 'de' in ov: m['de'] = ov['de']
    if 'de_note' in ov: m['de_note'] = ov['de_note']
    i3 = [(p, i) for p, i in zip(PBT[-3:], INT[-3:]) if p is not None and i is not None]
    si = sum(i for _, i in i3); se = sum(p + i for p, i in i3)
    m['ic'] = 99.0 if i3 and si <= 0.005 * max(abs(se), 1) else (r1(se / si, 1) if si else None)
    de_first = (BOR[0] / EQ[0]) if BOR and BOR[0] is not None and EQ[0] and EQ[0] > 0 else None
    m['de_first'] = r1(de_first, 2)

    # predictability
    m['loss_years'] = sum(1 for x in NP if x is not None and x < 0)
    m['ttm_loss'] = ttm is not None and ttm < 0
    ups = [1 if (b is not None and a_ is not None and b > a_) else 0 for a_, b in zip(SALES[:-1], SALES[1:]) if a_ is not None and b is not None]
    m['sales_up_frac'] = (sum(ups) / len(ups)) if len(ups) >= 4 else None
    dd = 0.0; peak = None
    for x in NP:
        if x is None: continue
        if peak is not None and peak > 0: dd = max(dd, min(1.5, (peak - x) / peak))
        peak = x if peak is None else max(peak, x)
    m['np_dd'] = dd if len([x for x in NP if x is not None]) >= 4 else None
    ev = [(i, e) for i, e in enumerate(EPS) if e is not None]
    m['eps_cagr'] = cagr(ev[0][1], ev[-1][1], ev[-1][0] - ev[0][0]) if len(ev) >= 5 else None
    om = [x for x in OPM if x is not None]
    m['opm_med'] = med(om); m['opm_std'] = statistics.pstdev(om) if len(om) >= 4 else None
    m['opm_trend'] = (mean(om[-3:]) - mean(om[:3])) if len(om) >= 6 else None

    # dilution from split-adjusted share counts
    shs = [(i, n / e) for i, (n, e) in enumerate(zip(NP, EPS)) if n and e and n > 0 and e > 0]
    m['dil'] = None
    if len(shs) >= 4:
        s0 = med([s for _, s in shs[:2]]); s1 = med([s for _, s in shs[-2:]])
        n = (shs[-1][0] + shs[-2][0]) / 2 - (shs[0][0] + shs[1][0]) / 2
        if n > 0 and s0 > 0: m['dil'] = (s1 / s0) ** (1 / n) - 1

    # Buffett's $1 test, per share: price gain vs retained EPS
    m['dollar_test'] = None
    for N, pc in ((10, m['price10']), (5, m['price5'])):
        if pc is None or len(W) < N or not px: continue
        ret = 0.0; ok = True
        for e, p in zip(EPS[-N:], PAY[-N:]):
            if e is None: ok = False; break
            ret += e if e < 0 else e * (1 - (p or 0) / 100)
        if ok and ret > 0:
            m['dollar_test'] = (px * (1 - (1 + pc) ** -N)) / ret; m['dollar_n'] = N
        break

    # other income share, payout
    o3 = [(o, p) for o, p in zip(OI[-3:], PBT[-3:]) if o is not None and p is not None]
    sp = sum(p for _, p in o3)
    m['oi_share'] = (sum(o for o, _ in o3) / sp) if o3 and sp > 0 else None
    m['payout_med'] = med(PAY[-5:])
    m['tax_med'] = med(TAX[-5:])

    # shareholding & flags
    prom = sh.row('Promoters')
    m['promoter'] = prom[-1] if prom else None
    m['promoter_delta'] = (prom[-1] - prom[0]) if prom and prom[0] is not None and prom[-1] is not None else None
    cons = ' | '.join(rec.get('cons') or []); pros = ' | '.join(rec.get('pros') or [])
    pm = re.search(r'pledged\s+([\d.]+)%', cons + ' ' + pros, re.I)
    m['pledge'] = float(pm.group(1)) if pm else 0.0
    flags = []
    m['cash_ok'] = key not in CASHLESS and ftype == 'operating' and not ov.get('ignore_cash')
    if ftype == 'operating' or ftype == 'holding':
        if m['cash_ok'] and m['cash_conv'] is not None and m['cash_conv'] < 0.7: flags.append('weak cash conversion')
        if re.search(r'capitali[sz]ing the interest', cons, re.I): flags.append('capitalising interest')
        if re.search(r'Debtor days have increased', cons, re.I): flags.append('debtor days rising')
        if m['oi_share'] is not None and m['oi_share'] > 0.3: flags.append('other income >30% of PBT')
        cm = re.search(r'Contingent liabilities of Rs\.([\d,]+)', cons)
        if cm and eq_last and eq_last > 0:
            cl = float(cm.group(1).replace(',', ''))
            if cl > 0.5 * eq_last: flags.append('contingent liabilities >50% of net worth')
    if re.search(r'Tax rate seems low', cons, re.I) and ftype != 'insurer': flags.append('low tax rate')
    m['flags'] = flags
    m['cons'] = rec.get('cons') or []; m['pros'] = rec.get('pros') or []
    m['about'] = rec.get('about')
    m['understand'] = understand; m['moat_prior'] = moat_p; m['runway_prior'] = runway_p
    m['fragility'] = frag; m['cyclical'] = ov.get('cyclical', cyc)
    # terminal growth: commodities and cyclicals get no moat premium after year 10
    m['g2'] = ov.get('g2', 0.03 if m['cyclical'] else G2)
    if key in AI_EXPOSED: m['g2'] = ov.get('g2', 0.04)
    m['g1_cap'] = ov.get('g1_cap', AI_EXPOSED.get(key))
    m['no_moat_terminal'] = ov.get('no_moat_terminal', m['cyclical'])
    m['insurer_reviewed'] = ov.get('insurer_reviewed', False)
    m['established'] = ov.get('established', False)
    m['skip_de_cap'] = ov.get('skip_de_cap', False)
    return m, (NP, EPS, PAY, W)

# ---------------------------------------------------------------- valuation
def dcf(E0, g1, ronic, ronic_t, g2=G2, r=R):
    pv = 0.0; E = E0
    for t in range(1, 11):
        E *= (1 + g1)
        pv += E * (1 - g1 / ronic) / (1 + r) ** t
    E11 = E * (1 + g2)
    tv = E11 * (1 - g2 / ronic_t) / (r - g2)
    return pv + tv / (1 + r) ** 10

def excess_return(bv0, roe, payout, persist, r=R):
    gb = clamp(roe * (1 - payout), 0.0, 0.18)
    bv = bv0; v = bv0
    for t in range(1, 11):
        v += (roe - r) * bv / (1 + r) ** t
        bv *= (1 + gb)
    v += persist * (roe - r) * bv * (1 + G2) / (r - G2) / (1 + r) ** 10
    return v

def scan(f, target, lo, hi, step):
    """Smallest x in [lo, hi] with f(x) >= target, or None."""
    x = lo
    while x <= hi + 1e-9:
        if f(x) >= target: return x
        x += step
    return None

def value(m, NP):
    m.update(E0=None, iv=None, iv_ps=None, mos=None, mos_10=None, g1=None, g_hist=None, g_implied=None,
             g_implied_flag=None, roe_s=None, roe_implied=None, ey=None, ronic=None, val_conf='normal')
    mcap = m['mcap']
    if not mcap: return
    hist = [x for x in (m['sales10'], m['sales5'], m['sales3'], m['profit10'], m['profit5'], m['profit3']) if x is not None]
    m['g_hist'] = med(hist) if hist else (m['eps_cagr'] if m['eps_cagr'] is not None else None)
    if m['ftype'] in ('bank', 'nbfc'):
        bv0 = m['equity']
        if not bv0 or bv0 <= 0 or m['roe5'] is None: return
        r10 = m['roe_med'] if m['roe_med'] is not None else m['roe5']
        roe_s = clamp(min(m['roe5'], r10 + 3) / 100, 0.05, 0.25)
        payout = clamp((m['payout_med'] or 20) / 100, 0, 0.9)
        persist = 0.5 if (m['roa_med'] or 0) >= 1.5 and m['loss_years'] == 0 else 0.0
        iv = excess_return(bv0, roe_s, payout, persist)
        m.update(roe_s=roe_s, iv=iv, E0=m['np_ttm'])
        m['mos_10'] = 1 - mcap / excess_return(bv0, roe_s, payout, persist, r=0.10)
        m['roe_implied'] = scan(lambda x: excess_return(bv0, x, payout, persist), mcap, 0.0, 0.45, 0.0025)
        if m['roe_implied'] is None: m['g_implied_flag'] = 'above 45% ROE'
        m['ey'] = (m['np_ttm'] / mcap) if m['np_ttm'] else None
    else:
        base = m['np_ttm']
        recent = [x for x in NP[-5:] if x is not None]
        if m['cyclical'] and len(recent) >= 3: base = mean(recent)
        if base is None or base <= 0: return
        if m['ftype'] == 'insurer':
            k, ronic = 1.0, 0.20
            m['val_conf'] = 'low (insurer: embedded value not in data)'
        else:
            cc = m['cash_conv']
            k = clamp(cc, 0.5, 1.0) if (cc is not None and m['cash_ok']) else (0.8 if m['cash_ok'] else 1.0)
            rm = m['roce_med'] if m['roce_med'] is not None else (m['roe_med'] or 10)
            ronic = rm * 0.75 / 100
            fc, gh = m['fcf_conv'], m['g_hist']
            if fc is not None and gh is not None and 0 < fc < 0.97 and gh > 0:
                ronic = (ronic + min(gh / (1 - fc), 0.60)) / 2     # growth delivered per unit reinvested
            ronic = clamp(ronic, 0.08, 0.60)
        if m['ftype'] == 'holding': m['val_conf'] = 'low (holding company: look-through value not computed)'
        E0 = base * k
        rmed = m['roce_med'] if m['ftype'] != 'insurer' else m['roe_med']
        cap = 0.15 if (rmed or 0) >= 20 else (0.12 if (rmed or 0) >= 12 else 0.08)
        if m.get('g1_cap'): cap = min(cap, m['g1_cap'])
        g1 = clamp(0.8 * (m['g_hist'] if m['g_hist'] is not None else 0.03), 0.02, cap)
        g1 = min(g1, 0.9 * ronic)          # cannot reinvest more than it earns
        moat_ok = (m['roce_min'] or 0) >= 15 and m['loss_years'] == 0 and (m['roce_med'] or 0) >= 18
        if m['ftype'] == 'insurer': moat_ok = (m['roe_min'] or 0) >= 12 and m['loss_years'] == 0
        if m['no_moat_terminal']: moat_ok = False
        ronic_t = ronic if moat_ok else R
        g2 = m['g2']
        iv = dcf(E0, g1, ronic, ronic_t, g2)
        m.update(E0=E0, g1=g1, iv=iv, ronic=ronic, moat_terminal=moat_ok)
        m['mos_10'] = 1 - mcap / dcf(E0, g1, ronic, ronic_t if moat_ok else 0.10, g2, r=0.10)
        m['ey'] = E0 / mcap
        if ronic > R:
            gmax = min(0.45, 0.9 * ronic)
            m['g_implied'] = scan(lambda x: dcf(E0, x, ronic, ronic_t, g2), mcap, -0.05, gmax, 0.0025)
            if m['g_implied'] is None:
                m['g_implied_flag'] = 'above 45%' if gmax >= 0.45 else f'even {gmax * 100:.0f}% a year for 10 years would not justify the price (at a {ronic * 100:.0f}% return on new capital)'
        else:
            m['g_implied_flag'] = 'growth adds no value (ROIC below 12%)'
    if m['iv'] and m['iv'] > 0:
        m['mos'] = 1 - mcap / m['iv']
        if m['price'] and mcap: m['iv_ps'] = m['iv'] / (mcap / m['price'])
    elif m['iv'] is not None:
        m['mos'] = -9.99

# ---------------------------------------------------------------- scores
def score(m):
    fin = m['ftype'] in ('bank', 'nbfc'); ins = m['ftype'] == 'insurer'
    hy = m['hist_years']
    B1 = clamp(m['understand'] - (3 if hy < 5 else (1 if hy < 8 else 0)), 0, 10)
    s_cv = lin(m['roce_cv'], 0.6, 0.15) if not (fin or ins) else lin(m['roe_cv'], 0.6, 0.15)
    s_opm = lin(m['opm_std'], 8, 1.5) if not (fin or ins) else None
    if s_opm is not None and m['opm_med'] is not None and m['opm_med'] < 8: s_opm = min(s_opm, 5.0)   # thin, steady margins = cost-plus, not pricing power
    s_sales = lin(m['sales_up_frac'], 0.5, 0.9)
    if fin:
        ds = lin(m['dep_share'], 0.6, 0.95) if m['ftype'] == 'bank' else 2.0
        B2 = wavg([(lin(m['roa_med'], 0.5, 2.0), .35), (lin(m['roe_med'], 8, 18), .25), (lin(m['roe_min'], 0, 14), .2), (s_cv, .1), (ds, .1)])
    elif ins:
        B2 = wavg([(lin(m['roe_med'], 8, 18), .5), (lin(m['roe_min'], 0, 14), .25), (s_cv, .25)])
    else:
        B2 = wavg([(lin(m['roce_med'], 8, 30), .4), (lin(m['roce_min'], 5, 22), .2), (s_cv, .15), (s_opm, .15), (lin(m['roce_trend'], 0.6, 1.1), .1)])
    if fin or ins:
        levs = lin(m['lev'], 16, 8) if m['ftype'] == 'bank' else (lin(m['lev'], 8, 3) if fin else 6.0)
        B3 = wavg([(levs, .4), ({0: 10.0, 1: 5.0}.get(m['loss_years'], 0.0), .3), (lin(m['dil'], 0.05, 0.0), .3)])
    else:
        B3 = wavg([(lin(m['de'], 1.2, 0.1), .3), (lin(m['ic'], 2, 15), .25), (lin(m['cash_conv'], 0.5, 1.0), .25), (lin(m['fcf_pos_frac'], 0.3, 0.9), .2)])
    n10 = max(1, min(10, hy))
    profit_frac = 10 * (1 - m['loss_years'] / n10)
    eg = m['eps_cagr'] if m['eps_cagr'] is not None else m['profit10'] if m['profit10'] is not None else m['profit5']
    B4 = wavg([(lin(profit_frac, 7, 10), .3), (s_sales, .2), (lin(eg, 0.0, 0.15), .25), (lin(m['np_dd'], 0.6, 0.1), .25)])
    if m['ttm_loss']: B4 *= 0.5
    flags = m['flags']
    roe_ref = m['roe_med'] if m['roe_med'] is not None else 0
    pay = m['payout_med'] if m['payout_med'] is not None else 0
    payout_s = 3.0 if (roe_ref < 12 and pay < 20) else (8.0 if roe_ref >= 20 else 6.0)
    prom_s = lin(m['promoter_delta'], -8, 0) if m['promoter_delta'] is not None else 7.0
    B5 = wavg([(lin(m['dollar_test'], 0.5, 2.0) if m['dollar_test'] is not None else 5.0, .25), (lin(m['dil'], 0.04, 0.0), .2),
               (lin(m['pledge'], 20, 0), .2), (prom_s, .1), (max(0.0, 10 - 2 * len(flags)), .15), (payout_s, .1)])
    if m['psu']: B5 = min(B5, 5.0)
    if m.get('integrity_doubt'): B5 = min(B5, 2.0)
    if m.get('incentive_conflict'): B5 = min(B5, 4.0)
    if m['iv'] is None or m['mos'] is None:
        B6 = 0.0
    else:
        eyr = (m['ey'] / GSEC) if m['ey'] is not None else None
        if fin:
            gap = (m['roe_implied'] - m['roe_s']) if m['roe_implied'] is not None else 0.10
            gs = lin(gap, 0.06, -0.02)
        else:
            if m['g_implied'] is not None:
                gs = lin(m['g_implied'] - (m['g_hist'] or 0), 0.10, -0.03)
            else:
                gs = 0.0 if m['g_implied_flag'] == 'above 45%' else 2.0
        B6 = wavg([(lin(m['mos'], -0.3, 0.35), .6), (lin(eyr, 0.25, 1.2), .25), (gs, .15)])
    B = .10 * B1 + .25 * B2 + .15 * B3 + .15 * B4 + .15 * B5 + .20 * B6
    BQ = (.10 * B1 + .25 * B2 + .15 * B3 + .15 * B4 + .15 * B5) / .80

    # Munger
    if fin:
        M1 = 0.5 * lin(m['roe_med'] or 0, 10, 20) + 0.25 * lin(m['roa_med'] or 0, 0.6, 2.2) + 0.25 * lin(m['roe_min'] if m['roe_min'] is not None else 0, 0, 15)
    elif ins:
        M1 = 0.6 * lin(m['roe_med'] or 0, 10, 20) + 0.4 * lin(m['roe_min'] if m['roe_min'] is not None else 0, 0, 15)
    else:
        M1 = wavg([(lin(m['roce_med'], 10, 35), .5), (lin(m['roce_min'], 6, 25), .25), (lin(m['inc_roce'], 8, 35), .25)], missing=3.0)
    ev = [x for x in ((s_cv, s_opm, s_sales) if not (fin or ins) else (s_cv, s_sales, lin(m['dep_share'], 0.6, 0.95) if m['ftype'] == 'bank' else 2.0)) if x is not None]
    M2 = 0.4 * m['moat_prior'] + 0.6 * (mean(ev) if ev else 4.0)
    M3 = 10.0
    M3 -= min(6.0, m['pledge'] / 5)
    if m['promoter_delta'] is not None and m['promoter_delta'] < -5: M3 -= 2
    if m['dil'] is not None and m['dil'] > 0.03: M3 -= 2
    if m['cash_ok'] and m['cash_conv'] is not None and m['cash_conv'] < 0.6: M3 -= 3
    M3 -= 1.5 * len([f for f in flags if f != 'weak cash conversion'])
    if m['psu']: M3 -= 3
    if m.get('incentive_conflict'): M3 = min(M3, 5.0)
    M3 = max(0.0, M3)
    M4 = 10.0
    if fin or ins:
        if m['ftype'] == 'bank' and (m['lev'] or 0) > 14: M4 -= 2
        if m['ftype'] == 'nbfc' and (m['lev'] or 0) > 7: M4 -= 2
        if m['loss_years'] >= 1: M4 -= 2
        if m['loss_years'] >= 2: M4 -= 2
    else:
        de = 0 if m.get('skip_de_cap') else (m['de'] or 0)
        if de > 2: M4 -= 5
        elif de > 1: M4 -= 3
        if m['ic'] is not None and m['ic'] < 3: M4 -= 3
        if m['loss_years'] >= 2: M4 -= 2
        if m['np_dd'] is not None and m['np_dd'] > 0.5: M4 -= 2
        if (m['fcf_pos_frac'] is not None and m['fcf_pos_frac'] < 0.4 and m['de_first'] is not None and (m['de'] or 0) > m['de_first'] + 0.3 and not m.get('skip_de_cap')): M4 -= 2
    if m['pledge'] > 25: M4 -= 2
    M4 -= m['fragility']
    M4 = max(0.0, M4)
    sg = m['sales5'] if m['sales5'] is not None else m['sales3']
    M5 = 0.4 * m['runway_prior'] + 0.6 * (lin(sg, 0.05, 0.20) if sg is not None else 3.0)
    if (m['inc_roce'] or 0) >= 25 and (1 - (m['payout_med'] or 0) / 100) >= 0.5: M5 = min(10.0, M5 + 1)
    if m['iv'] is None or m['mos'] is None:
        M6 = 0.0
    else:
        eyr = (m['ey'] / GSEC) if m['ey'] is not None else 0
        M6 = 0.85 * lin(m['mos'], -0.5, 0.15) + 0.15 * lin(eyr, 0.2, 1.0)
    M = .30 * M1 + .15 * M2 + .20 * M3 + .15 * M4 + .10 * M5 + .10 * M6
    MQ = (.30 * M1 + .15 * M2 + .20 * M3 + .15 * M4 + .10 * M5) / .90

    # caps
    bc, mc = [], []
    def cap(lst, val, why): lst.append((val, why))
    if m['ttm_loss'] or m['loss_years'] >= 3:
        cap(bc, 3, 'losses in the record'); cap(mc, 3, 'losses in the record')
    if hy < 7 and not m.get('established'): cap(bc, 4.5, f'only {hy} years of history')
    if hy < 5 and not m.get('established'): cap(mc, 4, f'only {hy} years of history')
    if m['ftype'] in ('operating', 'holding') and (m['de'] or 0) > 1.5 and not m.get('skip_de_cap'):
        cap(bc, 4, f"D/E {m['de']:.1f}"); cap(mc, 3, f"D/E {m['de']:.1f}")
    if m['ftype'] == 'bank' and (m['lev'] or 0) > 16: cap(mc, 3, f"bank leverage {m['lev']}x")
    if m['ftype'] == 'nbfc' and (m['lev'] or 0) > 8: cap(mc, 3, f"NBFC leverage {m['lev']}x")
    if m['pledge'] > 25: cap(bc, 3, f"promoter pledge {m['pledge']:.0f}%")
    rq = m['roe_med'] if (fin or ins) else m['roce_med']
    if rq is not None and rq < 10: cap(bc, 4.5, f"{'ROE' if (fin or ins) else 'ROCE'} median {rq:.0f}% < cost of capital")
    if rq is None: cap(bc, 4, 'no return-on-capital record')
    if B1 <= 3: cap(bc, 4, 'outside circle of competence'); cap(mc, 4, 'too-hard pile')
    if m['pledge'] > 10 or (m['cash_ok'] and m['cash_conv'] is not None and m['cash_conv'] < 0.5) or M3 <= 3:
        cap(mc, 4, 'integrity / incentive red flag')
    if m.get('integrity_doubt'):
        cap(bc, 4.5, 'management trust doubt'); cap(mc, 4, 'integrity / incentive red flag')
    if m.get('incentive_conflict'): cap(mc, 6.5, 'incentive conflict (controlling shareholder)')
    if ins and not m['insurer_reviewed']:
        cap(bc, 6.5, 'insurer valuation needs embedded value (manual review)')
        cap(mc, 6.5, 'insurer valuation needs embedded value (manual review)')
    bcap = min([c for c, _ in bc], default=10); mcap_ = min([c for c, _ in mc], default=10)
    B, BQ = min(B, bcap), min(BQ, bcap); M, MQ = min(M, mcap_), min(MQ, mcap_)
    mos = m['mos'] if m['mos'] is not None else -9.99
    # Buffett: a wonderful business at a fair price, a merely good one only with a real margin of safety
    b_need = 0.0 if BQ >= 8.0 else 0.15
    b_ok = B >= 7.0 and BQ >= 7.0 and mos >= b_need and not bc
    # Munger: quality first; will pay up to ~10% above a conservative value for a great business
    m_ok = M >= 7.0 and MQ >= 7.5 and mos >= -0.10 and not mc
    hard_fail = any(w.startswith(('losses', 'D/E', 'promoter pledge', 'integrity', 'NBFC leverage', 'bank leverage', 'management trust')) for w in [x for _, x in bc + mc])
    # 'wonderful' also needs high returns on capital, not just consistency
    if fin: great_ret = (m['roe_med'] or 0) >= 16 and (m['roa_med'] or 0) >= 1.5
    elif ins: great_ret = True
    else: great_ret = (m['roce_med'] or 0) >= 20
    if b_ok and m_ok: verdict = 'Berkshire Buy'
    elif b_ok or m_ok: verdict = 'Split decision'
    elif B1 <= 3 or m['ftype'] == 'holding' or (hy < 5 and not m.get('established')): verdict = 'Too hard'
    elif hard_fail: verdict = 'Reject'
    elif BQ >= 7.5 and MQ >= 7.5 and great_ret: verdict = 'Wonderful business, wait for price'
    elif BQ >= 6.5 and MQ >= 6.5: verdict = 'Good business, too expensive' if mos < 0.15 else 'Watchlist'
    elif mos >= 0.25: verdict = 'Cheap but not wonderful'
    else: verdict = 'Reject'
    m['b_need'] = b_need
    m.update({k: round(v, 1) for k, v in dict(B1=B1, B2=B2, B3=B3, B4=B4, B5=B5, B6=B6, B=B, BQ=BQ,
                                               M1=M1, M2=M2, M3=M3, M4=M4, M5=M5, M6=M6, M=M, MQ=MQ).items()})
    m.update(b_caps=[w for _, w in bc], m_caps=[w for _, w in mc], b_ok=b_ok, m_ok=m_ok, verdict=verdict)

# ---------------------------------------------------------------- commentary
def pct(x, nd=0):
    return '–' if x is None else f"{100 * x:.{nd}f}%"

def comment(m):
    fin = m['ftype'] in ('bank', 'nbfc'); ins = m['ftype'] == 'insurer'
    n = min(10, m['hist_years'])
    if fin:
        roe, roa = m['roe_med'], m['roa_med']
        q = f"ROE {roe:.0f}% / ROA {roa:.1f}% ({n}-yr medians), leverage {m['lev']}x" if roe is not None and roa is not None else 'Thin record'
        if m['dep_share'] and m['ftype'] == 'bank': q += f", {100 * m['dep_share']:.0f}% deposit-funded"
        if m['loss_years']: q += f"; {m['loss_years']} loss year(s) in the last {n}"
        if roe is not None:
            q = ('Strong franchise: ' if roe >= 16 and (roa or 0) >= 1.5 and not m['loss_years'] else
                 'Adequate lender: ' if roe >= 12 else 'Sub-par lender: ') + q
    elif ins:
        q = f"Insurer: ROE {m['roe_med']:.0f}% median" if m['roe_med'] is not None else 'Insurer: thin record'
    else:
        rm, rn = m['roce_med'], m['roce_min']
        if rm is None: q = 'No usable return-on-capital record'
        else:
            lead = ('Exceptional economics' if rm >= 25 and (rn or 0) >= 15 else 'Good economics' if rm >= 15 else
                    'Mediocre economics' if rm >= 10 else 'Poor economics')
            q = f"{lead}: ROCE {rm:.0f}% median, low {rn:.0f}% ({n} yrs)"
            if rm < 12: q += ', below a 12% cost of capital'
        cc, fc = m['cash_conv'], m['fcf_conv']
        if cc is not None and cc > 2.5: q += '; operating cash flow far exceeds thin reported profits (depreciation-heavy)'
        else:
            if cc is not None: q += f"; CFO/NP {cc:.2f}"
            if fc is not None: q += f", FCF/NP {fc:.2f}"
        de = m['de']
        if de is not None: q += '; debt-free' if de < 0.1 else f'; D/E {de:.2f}'
        if m.get('de_note'): q += f" ({m['de_note']})"
        if m['loss_years']: q += f"; {m['loss_years']} loss year(s)"
    m['quality_note'] = q

    mo = m['archetype']
    if not (fin or ins) and m['opm_std'] is not None and m['opm_med'] is not None:
        if m['opm_std'] > 15: mo += '; margins erratic (loss-making years in the record)'
        elif m['opm_std'] <= 2.5 and m['opm_med'] < 8: mo += f"; margins thin but steady ({m['opm_med']:.0f}% ±{m['opm_std']:.1f}pp): cost-plus economics, not pricing power"
        elif m['opm_std'] <= 2.5: mo += f"; margins steady ({m['opm_med']:.0f}% ±{m['opm_std']:.1f}pp), which signals pricing power"
        elif m['opm_std'] >= 6: mo += f"; margins swing ±{m['opm_std']:.0f}pp around {m['opm_med']:.0f}%, so it has no pricing power"
        else: mo += f"; margins {m['opm_med']:.0f}% ±{m['opm_std']:.1f}pp"
    if m['sales_up_frac'] is not None: mo += f"; sales rose in {round(m['sales_up_frac'] * 100)}% of years"
    if m['psu']: mo += '; government-controlled (incentive risk)'
    if m.get('arch_key') in AI_EXPOSED: mo += f"; generative AI threatens the billable-headcount model, so the valuation caps growth at {AI_EXPOSED[m['arch_key']] * 100:.0f}%"
    if m['pledge'] > 0: mo += f"; promoters pledged {m['pledge']:.0f}%"
    if m['flags']: mo += '; flags: ' + ', '.join(m['flags'])
    if m.get('integrity_doubt'): mo += '; integrity doubt: ' + m['integrity_doubt']
    if m.get('incentive_conflict'): mo += '; incentive conflict: ' + m['incentive_conflict']
    m['moat_note'] = mo

    if m['iv'] is None:
        p = 'No market data' if not m['mcap'] else 'Cannot value: no positive normalised earnings'
    elif m['ey'] is not None and m['ey'] < 0.006:
        p = f"P/E {m['pe']:.0f}: earnings are close to zero, so there is no earnings-based value. The price rests entirely on a recovery story" if m['pe'] else 'Earnings close to zero, so there is no earnings-based value'
    else:
        p = f"P/E {m['pe']:.0f}" if m['pe'] else 'P/E n/a'
        if m['ey'] is not None: p += f", owner-earnings yield {pct(m['ey'], 1)} vs G-sec 7.3%"
        if m['iv_ps'] and m['price']:
            mult = m['price'] / m['iv_ps']
            tail = f"MoS {pct(m['mos'])}" if mult <= 2 else f"price {mult:.1f}× value"
            p += f"; IV ≈ ₹{m['iv_ps']:,.0f} vs ₹{m['price']:,.0f} ({tail})"
        elif m['mos'] is not None and m['mos'] <= -9: p += '; value ≤ 0 at a 12% hurdle'
        if fin:
            if m['roe_implied'] is not None: p += f"; price implies {pct(m['roe_implied'])} ROE for a decade vs {pct(m['roe_s'])} sustainable"
            elif m['g_implied_flag']: p += f"; price implies ROE {m['g_implied_flag']}"
        elif m['g_implied'] is not None and m['g_hist'] is not None:
            p += f"; price implies {pct(m['g_implied'])} growth for 10 yrs vs {pct(m['g_hist'])} delivered"
        elif m['g_implied_flag']:
            p += f"; implied growth: {m['g_implied_flag']}"
        if m.get('mos_10') is not None and m['mos'] is not None and m['mos'] < 0 <= m['mos_10']:
            p += '; passes only at a 10% hurdle'
        if m['val_conf'] != 'normal': p += f" [valuation confidence {m['val_conf']}]"
    m['price_note'] = p

    # persona lenses (paraphrased judgements, not quotations)
    v = m['verdict']; bc = m['b_caps']; mc = m['m_caps']
    if m['b_ok']: b = "Passes all four filters at today's price. That's rare, and it's when to act."
    elif bc: b = 'Not interested: ' + '; '.join(bc) + '.'
    elif m['BQ'] >= 8.0 and (m['mos'] or -9) < 0: b = 'Wonderful business at the wrong price. Wait for Mr. Market to sulk.'
    elif m['BQ'] >= 7.0 and (m['mos'] or -9) < m.get('b_need', 0.15): b = 'Good, not great, so it needs a real margin of safety, and there is none.'
    elif m['B2'] < 4: b = 'No durable moat in the numbers. Returns are too low or too erratic.'
    elif (m['mos'] or -9) >= 0.25: b = 'Cheap, but a fair business at a wonderful price is not how I invest any more.'
    else: b = "Some merit, but not enough of everything, so it's a pass."
    if m['m_ok']: mu = 'A great business at a fair price, worth one of the twenty punches.'
    elif any('integrity' in c or 'incentive' in c for c in mc): mu = 'Incentive or integrity doubts. Out, no matter the upside.'
    elif any('D/E' in c or 'leverage' in c for c in mc): mu = 'Too much leverage. Smart people go broke this way. Out.'
    elif any('too-hard' in c for c in mc): mu = 'Goes in the too-hard pile.'
    elif any('losses' in c for c in mc): mu = 'A loss-making record. Turnarounds seldom turn.'
    elif any('history' in c for c in mc): mu = 'Too short a record to judge the people or the economics.'
    elif any('insurer' in c for c in mc): mu = 'Need to see the float economics and reserving before deciding.'
    elif m['MQ'] >= 7.5 and (m['mos'] or -9) < -0.10: mu = 'Great business, but the price already assumes years of perfection.'
    elif m['M1'] < 4: mu = 'Ordinary returns on capital mean ordinary results for owners over time.'
    elif m['M4'] < 5: mu = "Invert it: there are too many ways this can go badly wrong."
    else: mu = 'Not compelling against the index-fund alternative.'
    m['buffett_lens'] = b; m['munger_lens'] = mu

# ---------------------------------------------------------------- main
COLS = ['symbol', 'name', 'board', 'verdict', 'B', 'M', 'BQ', 'MQ', 'B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6',
        'b_ok', 'm_ok', 'b_caps', 'm_caps', 'archetype', 'industry', 'sector', 'ftype', 'psu', 'mcap', 'price', 'pe', 'pb', 'dy',
        'roce_med', 'roce_min', 'inc_roce', 'roe_med', 'roa_med', 'lev', 'cash_conv', 'fcf_conv', 'de', 'ic', 'loss_years', 'hist_years',
        'sales10', 'sales5', 'profit10', 'profit5', 'eps_cagr', 'opm_med', 'opm_std', 'np_dd', 'dil', 'dollar_test', 'pledge', 'promoter',
        'promoter_delta', 'flags', 'iv', 'iv_ps', 'mos', 'mos_10', 'g1', 'g_hist', 'g_implied', 'g_implied_flag', 'roe_s', 'roe_implied', 'ey',
        'quality_note', 'moat_note', 'price_note', 'buffett_lens', 'munger_lens', 'view']

def main():
    src, out = sys.argv[1], sys.argv[2]
    ovs = json.load(open(sys.argv[3])) if len(sys.argv) > 3 and sys.argv[3] != '-' else {}
    uni = {}
    if len(sys.argv) > 4:
        for row in csv.DictReader(open(sys.argv[4])): uni[row['symbol']] = row
    res = []
    for line in open(src):
        rec = json.loads(line)
        ov = ovs.get(rec['symbol'], {})
        try:
            m, (NP, EPS, PAY, W) = compute(rec, ov)
            value(m, NP); score(m); comment(m)
        except Exception as e:
            print('ERR', rec['symbol'], repr(e)); continue
        for k in ('bespoke', 'moat_source', 'risks', 'buffett_note', 'munger_note'):
            if k in ov: m[k] = ov[k]
        m['board'] = uni.get(rec['symbol'], {}).get('board', '')
        if not m.get('name') and rec['symbol'] in uni: m['name'] = uni[rec['symbol']].get('company')
        res.append(m)
    seen = {m['symbol'] for m in res}
    for s, row in uni.items():
        if s not in seen:
            res.append({'symbol': s, 'name': row.get('company'), 'board': row.get('board'), 'verdict': 'No data',
                        'quality_note': 'Screener page not available', 'moat_note': '', 'price_note': ''})
    with open(out + '.jsonl', 'w') as f:
        for m in res: f.write(json.dumps(m, default=str) + '\n')
    with open(out + '.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(COLS)
        for m in res:
            w.writerow(['; '.join(v) if isinstance(v, list) else (round(v, 4) if isinstance(v, float) else v)
                        for v in (m.get(c) for c in COLS)])
    from collections import Counter
    print('scored', len(res), Counter(m['verdict'] for m in res).most_common())

if __name__ == '__main__':
    main()
