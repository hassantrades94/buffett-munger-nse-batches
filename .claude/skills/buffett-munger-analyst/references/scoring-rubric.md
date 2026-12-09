# Buffett & Munger scoring rubric (India edition)

This rubric turns the two men's written philosophy into numbers. Each stock gets a **Buffett score** and a **Munger score**, each 0–10. Each score is built from six weighted sub-scores (each 0–10), then hard caps are applied. A stock is a **Berkshire Buy** only if it passes **both** filters, as the user requires.

The scores are a disciplined first pass. They are not the final word. Buffett: "we prefer to be approximately right than precisely wrong." Every score should be read with the commentary, and finalists always get a qualitative deep dive (see SKILL.md).

## 0. Market constants (update every run)

| Constant | Value used | Why |
|---|---|---|
| 10-year G-sec yield | **7.3 %** (8 Dec 2026, Trading Economics / Investing.com) | Risk-free yardstick. Buffett compares earnings yields with long bond yields. |
| Hurdle / discount rate `r` | **12 %** | India opportunity cost: G-sec plus ~4.7 % equity premium, which is roughly the Nifty's long-run CAGR. Munger: opportunity cost is the yardstick, so use the best easy alternative (an index fund). |
| Terminal growth `g2` | **6 %** nominal | Mature-company growth after year 10 (Indian inflation ~4 % plus modest real growth). |
| Stage-1 length | 10 years | |

## 1. Company type

| Type | How detected | Main yardsticks |
|---|---|---|
| Operating company | default | ROCE, OPM, FCF, D/E, interest cover |
| Bank | P&L has *Financing Profit* and BS has *Deposits* | ROA, ROE, leverage (assets ÷ equity), deposit share of funding, P/B |
| NBFC / HFC | *Financing Profit* without *Deposits* | as banks, with stricter leverage and no deposit franchise |
| Insurer | industry contains *Insurance* | ROE, growth, earnings DCF (valuation marked low-confidence; embedded value is not in the data) |
| Holding / investment co. | industry contains *Holding* or *Investment Company* | look-through value is not available, so it goes to the "too hard" pile unless reviewed by hand |

## 2. Derived metrics (last 10 fiscal years where available, FY17–FY26, plus TTM)

- **ROCE**: Screener's yearly ROCE %. Report the median, the minimum and the coefficient of variation (CV).
- **ROE** for financials: Screener's ROE %. **ROA** = net profit ÷ average total assets.
- **Incremental ROCE**: ΔEBIT ÷ Δcapital employed over the decade, where EBIT = PBT + interest and capital employed = equity + borrowings. This is Munger's "return on reinvested capital", which decides the long-run return.
- **Cash conversion**: ΣCFO ÷ Σnet profit over 10 years. This tests whether accounting profit is real cash.
- **FCF conversion**: ΣFCF ÷ Σnet profit. A high value means the business needs little capital (See's Candy). A negative value means growth eats all the cash (the 2007 letter's "gruesome" business).
- **Interest cover**: (PBT + interest) ÷ interest, using Buffett's pre-tax definition. EBITDA is banned.
- **D/E**: borrowings ÷ equity at the latest balance-sheet date.
- **Dilution**: change in share count, where shares = net profit ÷ EPS (Screener's EPS is split- and bonus-adjusted). Expressed as % per year. Negative means buybacks.
- **$1 retained-earnings test** (1983/84 letters): market value added over N years ÷ earnings retained over N years. Market value N years ago = today's market cap × (shares then ÷ shares now) ÷ (1 + price CAGR)^N.
- **Predictability**: loss years, share of years with sales growth, the worst peak-to-trough fall in net profit, and 10-year EPS CAGR.
- **Accounting and integrity flags** (from Screener's cons list and the numbers): promoter pledge %, promoter stake change over 3 years, interest capitalisation, low tax rate, rising debtor days, other income above 30 % of PBT, and CFO ÷ NP below 0.7.
- **PSU flag**: curated list of government-controlled companies. The incentive problem: the controlling owner has non-shareholder goals (fuel subsidies, forced capex, dividend stripping).

## 3. Intrinsic value: owner-earnings DCF with the value-driver formula

Buffett (2000 letter, Aesop): value = cash that can be taken out over the business's remaining life, discounted. Munger: whether growth creates value depends on the return on the money reinvested. Both ideas are combined in one formula:

```
E0     = normalised earnings = TTM net profit (5-yr average for cyclicals)
         × cash factor k = clamp(CFO/NP, 0.5, 1.0), where CFO/NP = 10-yr ΣCFO ÷ Σ(NP − 0.75 × other income)
         (k = 1 for lenders, brokers, holding companies and other businesses whose CFO is not meaningful)
RONIC  = average of (post-tax ROCE median = ROCE × 0.75) and (history-implied return
         = g_hist ÷ (1 − FCF/NP), max 60 %), clamped to 8–60 %. Insurers: 20 %.
g_hist = median of sales and profit CAGRs over 10, 5 and 3 years
g1     = clamp(0.8 × g_hist, 2 %, cap), and never above 0.9 × RONIC
         cap = 15 % if ROCE median ≥ 20 %, 12 % if 12–20 %, 8 % otherwise;
         AI-exposed archetypes: IT services 7 %, BPO 5 % (see §7)
FCF_t  = E0 (1+g1)^t × (1 − g1 / RONIC)           t = 1..10
TV     = E11 × (1 − g2 / RONIC_T) / (r − g2)
         g2 = 6 % (3 % cyclicals, 4 % AI-exposed, overridable)
         RONIC_T = RONIC only if the moat test passes (ROCE min ≥ 15 %, median ≥ 18 %, no loss years), else r
IV     = Σ FCF_t /(1+r)^t + TV /(1+r)^10            (₹ Cr, compared with market cap)
MoS    = 1 − market cap / IV                         (also reported at a 10 % hurdle: mos_10)
Implied growth = the g1 that makes IV = market cap, searched up to min(45 %, 0.9 × RONIC).
         If even that ceiling does not justify the price, the commentary says so; if RONIC ≤ r, growth adds no value.
Earnings yield = E0 / market cap, compared with the G-sec yield
```

**Financials** (banks, NBFCs) use an excess-return model:

- IV = BV0 + Σ (ROE_s − r) × BV_(t−1) ÷ (1+r)^t over 10 years, plus a terminal value.
- ROE_s = clamp(min(5-yr ROE median, 10-yr median + 3 pp), 5 %, 25 %). This keeps a windfall year from being treated as normal.
- Book grows at ROE_s × (1 − payout).
- Terminal excess return is kept at 50 % only for proven franchises: ROA ≥ 1.5 % and no loss years. Otherwise it is 0.
- Also reported: the ROE implied by the market price.

## 4. Buffett score: four filters plus price (1977 letter, refined to 2025)

| Code | Sub-score | Weight | What earns a 10 |
|---|---|---|---|
| B1 | **Understandable business** (circle of competence) | 10 % | Simple product, stable industry, predictable economics: brands, distribution, insurance, toll bridges. Tech-disrupted, R&D-binary or commodity businesses score lower. |
| B2 | **Durable competitive advantage**: moat evidence | 25 % | ROCE median ≥ 30 %, never below 22 %, low CV, OPM band within ±1.5 pp, stable or rising trend. Financials: ROA ≥ 2 %, ROE ≥ 18 %, deposit-funded. |
| B3 | **Financial conservatism** | 15 % | D/E ≤ 0.1, interest cover ≥ 15×, CFO/NP ≥ 1, FCF positive in 9 of 10 years. Banks: modest leverage, no loss years, no dilution. |
| B4 | **Consistent earning power** (predictability) | 15 % | No loss years in 10, sales up in 9 of 10 years, EPS CAGR ≥ 15 %, worst profit drawdown ≤ 10 %. |
| B5 | **Able and honest management, owner-oriented** | 15 % | $1 test ≥ 2.0, buybacks or no dilution, zero pledge, promoters not selling, clean accounting flags, payout policy matching ROE (1984 rule). PSU: capped at 5. |
| B6 | **Very attractive price** (margin of safety) | 20 % | MoS ≥ 35 %, earnings yield ≥ 1.2 × G-sec, implied growth below what history supports. |

Also in B2 for operating companies: steady margins only count as pricing power when the margin itself is meaningful. If the median OPM is below 8 %, the margin-stability term is capped at 5, because thin steady margins mean cost-plus pricing.

B5 is capped at **5** for state-controlled companies, **4** for an `incentive_conflict` override (for example a controlling shareholder with heavy debt of its own) and **2** for an `integrity_doubt` override.

**Buffett hard caps.** Each applies whatever the weighted total:

- TTM loss, or 3+ loss years in 10 → max **3** ("turnarounds seldom turn").
- Fewer than 7 years of history → max **4.5** (no demonstrated earning power), unless the override marks the company `established` (for example a long-history business that listed recently).
- Operating D/E > 1.5 → max **4**, unless the debt is explained (`skip_de_cap`, e.g. gold metal loans).
- Pledge > 25 % → max **3**.
- ROCE median < 10 % (ROE for financials) → max **4.5**: below the cost of capital is a "gruesome" business.
- No usable return-on-capital record → max **4**.
- B1 ≤ 3 → max **4**: outside the circle.
- `integrity_doubt` override → max **4.5**.
- Insurers → max **6.5** until an embedded-value review is recorded (`insurer_reviewed`).

**Buffett approves** when all of these hold:

- B ≥ **7.0**, and the quality-only composite BQ (B1–B5 re-weighted) ≥ **7.0**.
- Margin of safety ≥ **0 %** for a wonderful business (BQ ≥ 8), or ≥ **15 %** for a merely good one.
- No Buffett cap fired.

## 5. Munger score: inversion, incentives, quality at a fair price

| Code | Sub-score | Weight | What earns a 10 |
|---|---|---|---|
| M1 | **Return on capital and its durability**: a stock's return converges on ROIC | 30 % | ROCE median ≥ 35 %, minimum ≥ 25 %, incremental ROCE ≥ 35 %. Financials: ROE ≥ 20 %, ROA ≥ 2.2 %, ROE floor ≥ 15 %. |
| M2 | **Moat / lollapalooza**: several advantages reinforcing each other | 15 % | 40 % sector moat prior (brand, network, regulation, scale, switching costs) + 60 % evidence (ROCE, OPM and sales stability). |
| M3 | **Integrity and incentives**: "show me the incentive" | 20 % | Starts at 10. Deductions: pledge (up to −6), promoter selling > 5 pp (−2), dilution > 3 %/yr (−2), CFO/NP < 0.6 (−3), each accounting flag (−1.5), PSU (−3). |
| M4 | **Inversion: how could this go to zero?** | 15 % | Starts at 10. Deductions: D/E > 1 (−3; > 2: −5), cover < 3× (−3), 2+ loss years (−2), profit drawdown > 50 % (−2), sector fragility (commodity, AI or tech disruption, regulation; up to −3), negative FCF with rising debt (−2), bank leverage > 14× (−2). |
| M5 | **Runway**: room to reinvest at high returns | 10 % | 40 % sector runway prior + 60 % evidence: 5-yr sales CAGR ≥ 20 %, with a bonus when incremental ROCE is high. |
| M6 | **Fair price versus opportunity cost**: "a wonderful business at a fair price" | 10 % | MoS ≥ +15 % scores 10, fair value scores ~7, a 50 % premium scores 0. More forgiving than Buffett's B6. |

**Munger hard caps:**

- Understandability ≤ 3 → max **4** (too-hard pile).
- Integrity red flag (pledge > 10 %, CFO/NP < 0.5 or M3 ≤ 3) → max **4**: no amount of upside fixes a bad partner.
- `integrity_doubt` override → max **4**.
- `incentive_conflict` override → max **6.5**, and M3 ≤ 5: the controlling owner's incentives point away from the minority.
- Operating D/E > 1.5, bank leverage > 16× or NBFC leverage > 8× → max **3**: "smart men go broke three ways: liquor, ladies and leverage."
- TTM loss or 3+ loss years → max **3**.
- History under 5 years → max **4**, unless `established`.
- Insurers → max **6.5** until reviewed.

**Munger approves** when all of these hold:

- M ≥ **7.0**, and the quality-only composite MQ (M1–M5 re-weighted) ≥ **7.5**.
- Margin of safety ≥ **−10 %**: he will pay a little above a conservative value for a great business.
- No Munger cap fired.

## 6. Verdict ladder

Rules are checked in this order; the first match wins.

| Verdict | Rule |
|---|---|
| **Berkshire Buy** | Buffett approves **and** Munger approves. |
| **Split decision** | Exactly one of them approves. Not a buy: both filters must pass. |
| **Too hard** | B1 ≤ 3, holding company, or < 5 years of history (unless `established`). |
| **Reject** | A hard failure: losses, D/E, pledge, integrity, lender leverage or a management-trust doubt. |
| **Wonderful business, wait for price** | BQ ≥ 7.5, MQ ≥ 7.5, **and** high returns: ROCE median ≥ 20 % (lenders: ROE ≥ 16 % and ROA ≥ 1.5 %). |
| **Good business, too expensive** | BQ ≥ 6.5 and MQ ≥ 6.5, MoS < 15 %. |
| **Watchlist** | BQ ≥ 6.5 and MQ ≥ 6.5, MoS ≥ 15 %, but not approved (e.g. a cap or a sub-threshold total). |
| **Cheap but not wonderful** | MoS ≥ 25 % on a business that is not good enough: the cigar butt Buffett gave up. |
| **Reject** | Everything else. |

## 7. India adaptations

- **Promoter pledge** is the single most reliable early-warning signal in India. Treat it as both an integrity flag and a ruin risk.
- **PSUs**: low valuations reflect real minority-shareholder risks: the government is the controlling owner with policy goals. They can pass on numbers but are capped on management (B5 ≤ 5, M3 −3).
- **Group-company risk**: leverage, related-party flows and controlling-shareholder incentives at group level. Record facts carefully and with dates. Example: for the Adani group, SEBI dismissed the Hindenburg-linked allegations in Sept 2025 and the US criminal case was dropped in 2026, so no integrity cap is applied, but group leverage and complexity stay in the notes. Vedanta-controlled companies get an `incentive_conflict` override because the indebted parent relies on dividends and brand fees.
- **IT services and BPO (2026)**: generative AI deflates the labour-arbitrage model. Munger's inversion question ("what kills it?") is now a live one. So: a sector fragility penalty, growth capped at 7 % (IT services) or 5 % (BPO) and a 4 % terminal growth rate.
- **Solar modules and cells**: a global commodity whose Indian margins today rest on policy (approved-maker lists, import duties) and a US export window. Archetype `solar`: cyclical (5-yr average earnings), moat prior 2, high fragility.
- **Electronics contract manufacturing (EMS)**: high ROCE from asset-light assembly, but thin margins show the brands hold the pricing power. Archetype `ems`: moat prior 3.
- **Commodity sectors** (steel, metals, oil refining, sugar, textiles, shipping, airlines): Buffett's textile and US Air lessons. No pricing power, so low moat prior and a high fragility penalty.
- **Exchanges, depositories, rating agencies, AMCs**: toll bridges on India's financialisation. High moat prior, but regulator risk (SEBI F&O curbs, market coupling for IEX).
- **SME board**: short records, thin liquidity, frequent governance surprises. Most land in *Too hard* by rule.
- **Size**: Berkshire's real size limits buying to mega-caps. This rubric applies the philosophy as Buffett would with modest capital (his "50 % a year with small money" remark), so size is not a filter.

## 8. Commentary rules (brutal honesty)

Every stock gets one line each for **quality**, **moat** and **price**, plus a one-line **Buffett lens** and **Munger lens**:

- Put numbers first: ROCE median and minimum, cash conversion, D/E, implied growth vs delivered growth.
- Say plainly when a business is mediocre, over-levered, over-priced or untrustworthy. No hedging adjectives.
- Paraphrase the men's views, and only quote a few words. Never invent quotes or attribute made-up sentences to them.
- Never give personal buy/sell instructions. The output is "what the Buffett–Munger framework concludes", not advice.
