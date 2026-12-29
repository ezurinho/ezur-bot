# Investigation gate closure report (2027-02-26)

**Fast forward to 2026-11-27.** The gate remains formally open until
2027-02-26, but there is no family left to measure in the allowed space: H10 was the
last and was archived without backtest. This document is the deliverable of that gate,
written before the date so that the decision is not made in a hurry.

**Rule applied:** rule 3 of the plan — if no backtest passes all the gates before
2027-02-26, the price/funding search stops, this report is written and
**no real capital is put in**—.

---

## 1. The result in one line

Ten families, **53 measured variants**, none passes ten hard gates in
OOS. `live_enabled=false`, zero capital deployed, zero real operations. The
laboratory found a near-success (H5 raw), five families losing by
cost or by magnitude (H1, H3 and H4 for cost; H8 and H9 for magnitude), three that
fail by concentration or sample (H2, H6 and H7) and one that only pays in the last
year and a half out of seven sample (H10).

## 2. The ten families

| # | Family | Hypothesis | Verdict | Figure that decides it |
|---|---|---|---|---|
| H1 | Donchian 1 h | Breakout of 20/55 candles in 20 majors | **Fail** | PF 0.7529 · expectancy −0.0436 R · P&L −545 USD |
| H2 | Carry BTC | BTC funding as income | **Fail** | 4 episodes · +2.35% annually · IC80 1.85-6.75% (not sample) |
| H3 | Momentum cross-sectional | 7 d winners keep winning | **Fail** | PF 0.7046 · expectancy −0.0447 R · P&L −30.9% |
| H4 | Spot pairs against BTC | 20 alts cointegration with BTC | **Fail** | PF 0.9235 · expectancy −0.0044 R · P&L −2.75% |
| H5 | Price bet with funding bias | Long the lowest funding quintile, 20 majors; the P&L came from price and the funding leg loses on its own | **Fail** | candidate PF 1.1114 · 0.0301 R (gate 0.05) · top-5 −1.864; raw PF 1.1849 but **DSR 0.54** |
| H6 | TSMOM long-only | Momentum of 60 d in 20 perpetuals | **Fail** | −40.8% OOS · PF 0.8766 · worse DD than BTC · top-5 −22,364 (candidate); 60-EW beats BTC with top-5 −20,400 |
| H7 | Taker flow | Aggressive order flow in 3 days | **Fail** | −27.3% OOS · PF 0.9355 · top-5 −11,152; none of the 5 variants passes |
| H8 | Funding spread between venues | Binance against Hyperliquid | **Fail** | +0.32% · PF 10.46 · 0.0094 R · **17 episodes / 34 ops**; no variant reaches 100 ops |
| H9 | Basis spot-perp | Spot against perp in 20 alts | **Fail** | −0.21% · PF 0.1356 · −0.0047 R · 22 episodes; all 5 variants lose |
| H10 | Carry in the long stretch | Extension of H5 to 30-60 names with delisting | **Screening fails, no backtest** | **80.51 bp** of median dispersion compared to **240 bp** of its geometry (k = 8) |

Before H1, the canonical SMA 15 m grid (5 variants) remained at PF 0.9763 and
0.0252 R with PBO 0.4087 and DSR 0.0912: the starting point already warned that the
space was exhausted.

**How ​​they fail, grouped together:**

- **By magnitude** (H8, H9): the signal exists but the edge per operation is
  too small in front of the gate or in front of the cost.
- **Due to noise** (H5): your carry leg loses and what was left of the price is not
  differs from a permutation of funding (p = 0.078).
- **By concentration** (H5 raw, H6, H7): the result depends on four or five
  operations; the top-5 eats up the P&L in each year.
- **By sample** (H2, H8): four or seventeen episodes support nothing.
- **By cost** (H1, H3, H4): the gross does not cover the friction of rotating 20 names.

None failed due to an implementation bug: the carry engine was validated against
`server/funding_xs.py` and the published figures were reproduced
independently.

### 2.1 The five nulls

Each engine family passed a permutation test on what acts as a signal
(50 permutations, seed 20261127). The question was not whether it wins — no one wins —
but whether the verdict is distinguished from noise.

| Family | Observed | Nullity, median | p | What concludes |
|---|---:|---:|---:|---|
| H5 | +0.0301 R | −0.0034 R | 0.078 (one tailed) | It does not reach significance; its isolated funding leg loses (−0.0032 R) |
| H6 | −0.0497 R | −0.1292 R | 0.14 (one tail) | Timing exceeds chance (+0.07 R) without significance; −40.8% is drift |
| H7 | −0.0111 R | −0.0089 R | 0.37 (two-tailed) | Indistinguishable from noise: archived, not because of proven damage |
| H8 | +0.0094 R | −0.0036 R | 0.020 (two-tailed) | The sign distinguishes it; failure by sample (17) and magnitude (0.0094 R) |
| H9 | −0.0047 R | −0.0104 R | 0.020 (one tail) | The ordering informs; 22 episodes and 28 bp cost do not make it edge |

The p values are not homogeneous, and that is why the direction differs: in H5, H6 and H9 the hypothesis
is "better than the permutation"; in H7 and H8, "different from it." In H6 the null
preserves the drift of each symbol (−0.13 R center), so the valid contrast
is the observed difference − null (+0.0715 R), not the level. With 50
permutations the minimum achievable p is 0.02, which is what H8 and H9 indicate: there
the signal does distinguish, and the file is sustained by magnitude and sample, not by the
null.

Read together they say the same thing with two accents: **signal yes, edge no**. In H5 and H7
the verdict does not even depend on this test; in H8 and H9 it confirms that there is
information where there is no money. H10 does not appear because it was archived in screening,
without backtest.

Reproducible with `python scripts/permutation_families.py --permutations 50`
(H6-H9) and `python scripts/engine_validation.py --permutations 50` (H5).

## 3. The two conventions that correct the measurement

These two rules do not change any verdict, but they change what is measured. They
apply to any future family.

### 3.1 Expectation in bp of the notional, not in R per operation

The old gate asked for `expectancy > 0.05 R` per trade with R = 250 USD fixed.
In notional bp that is `125,000 / notional`: 40 bp with positions of 3,125 USD,
90 bp with 1,389 and 450 bp with 278. The bar measured the breadth of the portfolio, not the
edge: with 9 positions per side it demanded 0.9% weekly per name when the
entire quintile differential is 44-98 bp.

**The convention:**

```
expectancy_bp = net / (trades × notional) × 10,000  ≥  40 bp
```

40 bp is the old R0.05 on the reference position of USD 3,125: the
gate keeps its content and stops moving with `k`. **R = 250 USD stays
for sizing and for rule 10**; the operational gates (paper, micro-live,
live) continue in R, because there R is the risk assumed, not a unit of measurement.

Checked on the six families with published geometry: **0 of 6 change
verdict** (`scripts/expectancy_convention.py`).

### 3.2 Daily cash funding, never by event

Funding is measured as **sum of the day's rates**, which is what the position
pay. Multiplying by `8/interval` — the H5 convention — doubles the funding of
a symbol with an interval of 4 hours (multiplies each event by 2 when there is also
twice as many events) and six times it with 1 hour.

In 2026, 70% of symbols are trading on short intervals. The dispersion
transversal in cash is **30.25 bp/day**; with the 8 hour convention it comes out **189.49**,
6.3 times more, and almost all the excess is arithmetic. The short group has no more
average premium (0.3% of the variance between groups) but accounts for 96.8% of the
variance: **is a stress marker, not a multiplier**.

H10 screening already measured cash; the H5 panel is 99.9% at 8 hours and its 856.80 USD
of funding is correct.

## 4. What the method also fixed

- **Cost model `a + b·sqrt(S/ADV)` was rejected based on its own data**
  (R² 0.187, Spearman 0.231) and the pre-registered fallback was applied: empirical
  medians. Cost measured from 1.33 bp (C5, $3,125) to 31.25 bp (C1).
- **The funding signal predicts but does not discriminate.** IC1 of +0.1023 (U20),
  +0.1245 (WIDE) and +0.1350 (FILTERED), with F1-F4 in green in all three panels.
  It enters as a **mandatory diagnosis**, not as a gate: predicting the sign of
  funding is not making money with it.
- **Rule 10 became derived from geometry**: `B ≥ 0.1 R + 2C` per
  position, which in bp is `30 × k`. With k = 37 the bar is 1,110 bp and comparing
  against 120 is a unit error, not a screening.

## 5. The finding of H10 regime

By expanding the panel to 2020-2026 with the same downloader and the same rules
(899 symbols, 887 with data in the window, 642,189 candles, 0 failed checksums),
the screening gives a median of **44.66 bp** in 311 windows:

| Year | Mean | Windows | Over the bar |
|---|---:|---:|---:|
| 2020 (from April) | 29.28 bp | 7 | 0.0% |
| 2021 | 40.81 bp | 52 | 1.9% |
| 2022 | 29.21 bp | 52 | 1.9% |
| 2023 | 20.11 bp | 52 | 5.8% |
| 2024 | 29.43 bp | 53 | 1.9% |
| 2025 | 114.82 bp | 52 | 19.2% |
| 2026 (until October) | **309.42 bp** | 43 | **55.8%** |

**Only 2026 crosses 240 bp.** The window with which H10 was filed (2023-2026,
80.51 bp) was more generous than the historical figure, not harsher. The carry is not a
stable advantage that was there and not seen: it is a bonus that appears when
the market pays for being short alts, and only the last year and a half of seven
crosses it.

This **reinforces the archive** and at the same time says what needs to be said: the family did not
narrowly fail in a representative market, it failed in a market that already
favored a carry that only pays in 55.8% of one-year windows. An exceptional
window is not deployable with the confidence that it will continue.

The pre-registered monitor of that regime (`docs/PRE-REGISTRO-MONITOR-REGIMEN.md`)
closed **INACTIVE** at the cutoff of 2026-11-30: 13-week median of 160.82 bp,
last week 119.69 bp. It was active for 31 weeks from January 19, 2026 and turned off
before this report was written. The regime on which the family depended
was no longer there.

## 6. Decision

**Nothing is deployed.** `live_enabled=false`, zero capital, zero real
trades. The 2027-02-26 gate is resolved with this report and not with another
measurement.

What **does** remain:

- The paper infrastructure, the adapter, the kill switch and the gates
  operational, ready and tested. They are not thrown away.
- The method: pre-registration, hashing, freezing, DSR over 53 trials, measured cost,
  expectancy and funding conventions, screening before simulating.
- The 2020-2026 panel and the complete cache, so that a future family does not have to
  pay for the download again.
- A record of ten families that say **where the edge is not**, which is the
  most useful asset produced by a laboratory that does not earn.

What you **don't** do: reopen H5 with the lower bar, try another `k` on H10,
stay with 2026, open the holdout to watch, or put money in to "see if
works". Each of those is Rule 1 in disguise.

## 7. What would it take to reopen the search

Reopening is not retrying. All four things are needed, in this order:

1. **A mechanism, not a correlation.** The family has to explain **why**
   Someone pays that premium and why it doesn't disappear when competing. H10 showed a
   cousin that appears in tension; The mechanism would be a price for tail risk
   to which you can put coverage, not a repeating number.
2. **A sample other than the regime that favors it.** With H10 that means
   post-holdout data (since 2027-06) or a regime rule
   pre-registered **before** seeing the year of completion. Use 2026 because it happens
   exactly the bias that this laboratory exists to avoid committing.
3. **A solution to the concentration.** The top-5 sinks H5 raw and H10 k = 4 in
   every year. No exposure limit per name other than a setting
   Subsequently, any high PF is four operations lucky.
4. **Pass the ten gates with the declared denominator in 53 trials**, and with
   the holdout opened only once, with the family already frozen.

If nothing matching 1-3 appears in the design review, the search **does not occur.
reopens**: the laboratory remains as infrastructure and archive, and this report
remains its conclusion. That is also a valid result: ten families
discarded with numbers is more than most have.

## 8. Reproducibility

| What | Where |
|---|---|
| Trial registry (53) | `docs/TRIALS.md` and `data/lab_ledger.jsonl` |
| Plan, gates and conventions | `docs/PLAN-2027.md` |
| Files by family | `docs/ARCHIVO-H1.md` … `ARCHIVO-H10.md` |
| H10 screening and window | `scripts/screen_h10_dispersion.py`, `data/h10ext/screen_2020_2026.json` |
| Expectancy by convention | `scripts/expectancy_convention.py` |
| Measured cost | `docs/MEDICION-COSTE.md`, `docs/PRE-REGISTRO-COSTE.md` |
| Signal | `docs/MEDICION-SENAL.md` |
| Intervals and cash | `docs/MEDICION-INTERVALOS.md` |

**Source note (audit of 2026-11-27, resolved).** `data/h5_val.txt` saves
`net_usd 6086.46` and `data/h5_engine_validation.json` 6,029.43. Re-running
`server/funding_xs.py --from 2025-01-01 --to 2026-11-01` on the frozen panel,
the engine returns **6,086.46**: that is the net, because `net_usd` leaves the curve
daily compound (`(1+daily).prod()−1` for 25,000 USD) and this is what the
account. The 6,029.43 are the **arithmetic sum of the legs** (6,672.63 + 856.80 −
1,500), which serves to attribute the result but does not compose; the difference is
$57.03 (0.94%). Neither of them is an error: they are two different accounts, and
the net of the laboratory is that of the engine.

Everything published was measured on hashed data and committed with its pre-registration
before seeing the result. No numbers in this report were later adjusted.

## 9. External check

After writing the report, the file was compared against the literature and
industry (`docs/DEEP-RESEARCH-2026-11.md`). **Does not change any verdict**, and yes
reading why:

- Major carry has compressed to a T-bill: BTC paid **+1.7% in all eight
  first months of 2026** and the 30-day basis reached **1.17%** compared to a
  5% breakeven. Our H2 (+2.35% annually with 4 episodes) was in the
  level of literature, not below.
- The institutional basis is being dismantled: **−89% of net shorts on CME**
  since December 2024. The 2026 dispersion is the residual premium for that
  dismantling, not a new and stable regime.
- Funding arbitrage between venues gives **8 profitable portfolios of 20 and one
  Mean Sharpe of −7.40** in the best available study (MDPI 2026): H8 is not a
  outlier, is the form that that trade has.
- The reading correction on H5 is harsher than this report said:
  with constant prices, its funding leg gives **−0.0032 R and PF 0.6301**
  (the carry does not cover the USD 1,500 costs) and the USD 6,086 net compound
  comes from price: 6,672.63 of the price leg against 1,500 of costs and
  −643.20 carry. Furthermore, the permutation test on the engine leaves the result at
  **p = 0.0784** (94th percentile of 50 shuffles): indistinguishable from noise. H5
  was not a carry; it was a price bet with a funding bias.
- Binance reformulated the funding on 18-Sep-2025 (`F = [P + clamp]/(8/N)`), which
  confirms that the daily cash is the only valid measure and that the 2026 dispersion
  is not an interval artifact.

The contrast also does not offer a family that we have not measured: it offers an external
reason for the gate to remain closed.
