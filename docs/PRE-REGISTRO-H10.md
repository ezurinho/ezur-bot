# Pre-registration H10 — cross-sectional carry in the long tail

**Date:** 2026-11-27
**Status:** frozen before downloading the panel and before measuring.
**Hypothesis:** the funding premium that no longer pays in the 20 largest continues
existing in the small perpetuals, where arbitrage capital does not reach.
A dollar-neutral portfolio long in the lowest funding quintile and short in the highest
highest charges that premium if the relative price does not move against it more than
funding pays.

## What is inherited and what changes

H10 is the **universe extension of H5**, not a new family. It copies the
construction of `docs/PRE-REGISTRO-H5.md` without touching anything and three things are changed:

| Element | H5 | H10 |
|---|---|---|
| Universe | 20 majors, only live | 30-60 outside the majors, **with delisted** |
| Cost | 6 bp per position and side | **10 bp** per position and side |
| Universe list | 20 names chosen in 2026 | point in time, reconstructed by date |

The rest—signal, portfolio, exposure, rebalancing, execution, gates—is
identical. If H10 also changed the signal, no difference could be attributed
to the universe, which is the only stated reason for returning to this family.

## Why would there be an advantage?

In the majors, the 2025-2026 funding yields 4% annualized compared to 6.5%
break-even point (H9), and the spread between venues appears 0.77 times a month
In the long tail the mechanics are the
same but the magnitude is not: the perpetual of a small token is moved by a base of
much narrower base of leveraged traders, the market maker charges for the
inventory risk and the capital that would close the basis does not enter because there is no
or does not want the counterparty risk. That is exactly a payment for illiquidity and
due to delisting risk, not a pricing law.

**Why isn't it H5 again.** H5 measured the same signal in names where the
funding dispersion is already arbitrated; its variant that almost passed had 78%
of the P&L in price, that is, it was momentum in disguise. H10 forces the test to
side where funding would have to be the source, and the 120 bp gate is
placed precisely so that it cannot be passed off as a price.

## Data

Checked on 2026-11-27 (`scripts/check_h10_funding_coverage.py`): Binance
Vision keeps the funding of those delisted perpetuals. Of the symbols with
`fundingRate` monthly, 202 do not have a file for 2026-10 (delisted or without data
in October), **157 retain 12 months or more and 73 retain 24 or more**. Six ZIP
downloaded from the last month of each one pass their `.CHECKSUM` and bring rows; the
last month of SXPUSDT has 14 rows and ends on 2025-12-05, which is a delisting and not
a publication break.

| Data | Source | Verification |
|---|---|---|
| Funding | `futures/um/monthly/fundingRate/<SYM>` | monthly `.CHECKSUM` |
| Daily candles | `futures/um/monthly/klines/<SYM>/1d` | monthly `.CHECKSUM` |
| List of symbols | `data.binance.vision` listing S3 | 2026-11-27 census |

The panel is built **before** running the simulator and does not change after
see results. `data/h10/freeze.json` will save SHA-256 of each series, the count
of rows and coverage by symbol and by month.

## Universe and panel construction

**Eligible universe at each date t:**

1. USD-M Perpetuals that are **not** listed on H5 (BTC, ETH, BNB, SOL, XRP,
   ADA, DOGE, AVAX, LINK, DOT, LTC, BCH, TRX, ATOM, NEAR, ETC, FIL, UNI, AAVE,
   SAND). Majors are excluded by construction: they have already been measured.
2. With at least **90 days** of funding and candles before t.
3. With **average daily volume ≥ 5 M USD** in the 30 days prior to t, measured
in `quote_volume` of their own candles. It is a point-in-time filter: it uses the
   volume that the symbol had then, not what it is today.
4. With price and volume **not null** on the day of execution.

**Point in time, with delistings.** A symbol enters the panel in its first month with
data and exits at its last. Today's `exchangeInfo` is not used, which only lists what
it quotes. The high and low months are truncated: the incomplete month is
discarded from the signal series, it is not prorated.

**Portfolio size.** `k = max(2, round(n/5))` positions per side, with `k`
between 2 and 8, where `n` is the number of eligible. With `n < 10` it is not traded and
the previous portfolio is maintained, the same as in H5. If a symbol stops having a price
mid-week, its position is closed at its **last available close** and
it is recorded; it is not extrapolated or filled.

## Exact rules

| Field | Rule |
|---|---|
| Signal | average of daily funding for the last 7 days, standardized against its 90-day average and deviation |
| Signal coverage | at least 80% non-null days in the 7-day window |
| Portfolio | long the bottom quintile of signal, short the top, same notional by position |
| Exposure | 25,000 USD gross (12,500 long / 12,500 short), dollar-neutral |
| Rebalancing | Monday at UTC close; stays for a week (variants: daily or two weeks) |
| Execution | at the close of Monday, with the sign of Sunday |
| Instrument | only perpetual: there is no spot loan or cash long leg |
| Funding | is charged/paid at each event; the short receives positive funding |
| Costs | **10 bp per position and side** (4.5 bp taker + 5.5 bp spread and impact) |
| Capital | 25,000 USD; no additional leverage |
| R | **250 USD** (1% of capital) |

**About R.** R = **250 USD**, verified in the code and not deducted from a figure
rounded: `server/funding_xs.py` sets `RISK_FRACTION = 0.01` on
`CAPITAL = 25_000`, and `server/basis_carry.py` imports that same constant. The
two expectations and the two published costs are expressed **per operation**, and each
episode of a position counts **two** operations (`operations = 2 * len(...)`).
That's why the $8.75 cost of H9 comes out as 0.0175 R: 8.75 / 2 = $4.375 per
operation, and 4.375 / 250 = 0.0175. H10 pre-registration had written 500 USD
for not dividing by two; it is corrected here and in §7.1 of the revision.

**Cost in R.** 10 bp per side on a position of 3,125 USD is 6.25 USD of
round trip (20 bp) and 3.125 USD per operation: **0.0125 R**, well below
the 0.25 R gate.

The two legs open with the same notional. A position open at close t does not
accrue t funding; it starts at t+1. The P&L separates price, funding and costs,
and also publishes the residual beta of the portfolio against BTC.

## Minimum dispersion threshold: 120 bp per episode

Set according to **`docs/PLAN-2027.md` rule 10** (prior economic screening) and
developed in `docs/REVISION-DISENO-H10.md` §7.1, before touching the panel, and it
is not renegotiated here. One episode is one position: 20 bp cost ($6.25) and two
trades, so the R0.05 per trade gate asks for $25 net, which
over 3,125 are 80 bp:

| Requirement | Cost | Minimum gross |
|---|---:|---:|
| Expectancy > 0.05 R/op | 20 bp | 100 bp |
| 2× stress with the same margin | 40 bp | **120 bp** |

**Rule: gross per position ≥ 0.1 R + 2 × round trip cost.** With R = 250 and
6.25 USD of cost, 25 + 12.5 = 37.50 USD = **120 bp** on 3,125.

With the 7-day permanence established in this document, 120 bp is **17.14 bp/day**
or **62.6% annualized** differential between the top and bottom quintile.
The 7-day row was added to the table in §7.1 when freezing the holding period, before
downloading a single day, for the same reason the table was published: so that
no one chooses the duration after seeing the result.

**How to check it, without a strategy.** On the frozen panel and only with
funding: in non-overlapping 7-day windows, average of the top quintile minus
average of the lowest quintile, with the same eligibility as the portfolio. Median, p25 and proportion of windows ≥ 120 bp are published. **The criterion is the
median**, not the mean or maximum.

If the median does not reach 120 bp, **H10 is archived without running the simulator**. No
the threshold is not lowered, the holding period is not extended to cover the annualized amount and
the decile is not tested "because the quintile did not work."

## Pre-registered variants (5)

| ID | Signal | Portfolio | Rebalancing | Holding |
|---|---|---|---:|---:|
| **H10-Q20-Z90-W** | z-score 90 d | quintile | weekly | 7 d |
| H10-Q20-RAW-W | 7 d average funding, no z | quintile | weekly | 7 d |
| H10-Q10-Z90-W | z-score 90 d | decile | weekly | 7 d |
| H10-Q20-Z90-D | z-score 90 d | quintile | daily | 1 d |
| H10-Q20-Z90-W2 | z-score 90 d | quintile | every 2 weeks | 14d |

The candidate is **H10-Q20-Z90-W**: the same construction as the H5 candidate,
so that the only difference is the universe. The other four test the
signal transformation (raw), cutoff depth (decile), frequency
(daily) and the trade-off between holding and sample (two weeks). None
are added after seeing results.

**Expected sample.** 22 months are 96 weeks: the candidate rebalances 96 times
with 8 positions, about 768 OOS trades; the decile, about 384; the daily, more than
5,000. The 100-trade gate can be met in five weeks, unlike
in H8 and H9.

## Windows

| Block | Period | Use |
|---|---|---|
| warmup | 2023-01-01 / 2023-07-01 | cover the 90 days of signal and the liquidity filter |
| Development | 2023-07-01 / 2025-01-01 | PBO, DSR, stability |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sealed, not opened |

Nothing after 2026-10-31 is downloaded or used.

## Hard gates, in order

| # | Criterion | Threshold |
|---|---|---:|
| 0 | Median dispersion per episode | ≥ 120 bp |
| 0b | Eligible symbols by date | ≥ 20 in the median |
| 1 | OOS trades | ≥ 100 |
| 2 | PF OOS | > 1.10 |
| 3 | OOS expectancy | > 0.05 R |
| 4 | Weighted cost | < 0.25 R |
| 5 | P&L without top-5 | > 0 |
| 6 | PBO | ≤ 0.20 |
| 7 | DSR (55 trials) | ≥ 0.95 |
| 8 | Stress 2× | PF > 1.00 |
| 9 | Positive CPCV | > 50 % |
| 10 | Random entries | p < 0.05 |

They are applied in order. Gates 0 and 0b are evaluated **before** calculating P&L: if
they fail, there is no measurement to discuss. If 1-5 fail, it is archived without spending time
on PBO/DSR and the file says so. Only if the simple ones pass are the
remaining ones, with **55 trials** (50 previous + 5 from H10).

## Robustness controls

- **PBO:** CSCV with 10 blocks on the five daily curves.
- **DSR:** Annualized Sharpe of the candidate against the 55 declared tests.
- **CPCV:** contiguous blocks with 7-day purge; fraction of positive paths.
- **Random:** same dates, same number of positions and duration, symbols
  chosen at random from those eligible on that date; 1,000 replicas.
- **Stress:** doubling the costs (20 bp per position and side) on the same OOS.
- **Benchmark:** cash (0%) and BTC buy-and-hold.
- **Top-5 by subperiod:** 2025 and 2026 separately, not just the window together.

## Declared biases

- **Delisting mid-position.** A delisted symbol closes at its last
  close, not at the liquidation price. If the delisting is disorderly, the real loss
  would be greater: the bias favors the test.
- **Survival of the price.** The funding of those delisted is there, but it is not
  It cannot be known if its last month was fully published; those days are discarded.
- **Margin and settlement.** They are not modeled. A short on a small token can
  suffer a squeeze that only appears as a price loss in the backtest.
- **Funding caps.** Binance cuts funding on extremes per interval,
  right where this family lives: the measured spread is a lower limit.
- **Estimated cost.** 10 bp per side is a stated assumption, not a measurement.
  It is not reviewed after seeing the fills of a backtest.
- **A single development regimen.** 2023-07/2025-01 does not include alts mania
  of 2021. If the premium only exists in manias, this test will not see it.
- **Capacity.** $1,562 per position is small; the result does not prove that
  the premium holds size.

## What would kill it

Median dispersion below 120 bp; less than 20 eligible; less than 100
operations; PF ≤ 1.10; expectancy ≤ 0.05 R; P&L without top-5 ≤ 0; DSR < 0.95;
2× stress with PF ≤ 1.00; and - the most important - that the net is mostly
price and not funding, in which case it is H5 with another name and is filed the same.

## Acceptance criteria

Pre-registration in `master` before downloading the panel and measuring; hashed panel;
frozen rules and variants; no execution until closing this document. The
measurement is made on 2026-12-18, filed the same day and updated
`docs/TRIALS.md` to 55 variants. If it fails, H11 is not reserved: the hard gate of the
2027-02-26 is resolved with the closing report.

## Closing note (2026-11-27) — k is fixed at 4

The rules above **are not rewritten**: they are the ones that were frozen and the ones that were
were applied. This note only resolves a contradiction that remained within the
document and that the screening found when it was run.

**k = 4 positions per side.** It is the value that makes the rules table coherent and
everything that depends on it: 12,500 USD per side between 4 positions is 3,125
USD of notional that use the cost (6.25 USD round trip), the 37.50 USD of the
rule 10 and its translation to 120 bp. It is also the number assumed by the
paragraph by R.

**The problem of the formula.** `k = max(2, round(n/5))`, in “Portfolio size”,
cannot coexist with that fixed notional. With the 183 eligible
resulted in the `round(183/5) = 37` panel, and 37 positions per side leave the
notional at 337.84 USD: then 37.50 USD per position is no longer 120 bp but
1,110, and the round trip cost stops being 0.0125 R and becomes 0.0014 R. The cap
"between 2 and 8" does not save it either, because 8 is not 4 in the table either. The formula
scales with `n` and the notional does not; both things cannot be true at the same time.

**What was done.** The screening was carried out with the limit of 8 per side, which is the
most generous reading that the document allows, and it failed the same: median of 80.51 bp
compared to the 240 bp required by its own geometry. The numbers, the sensitivity
with k = 4 and k = 37, and the correction of the script so that the bar leaves the
geometry are in `docs/ARCHIVO-H10.md`.

**Date and registration.** Screening was carried out on **2026-11-27**, not 2026-12-18
that “Acceptance Criteria” sets: the panel was frozen with hash and the rules
closed, so advancing the date does not change anything that was pre-registered, only
brings the answer closer. And `docs/TRIALS.md` is still in **50** variants, not the 55 that
that criterion announces, because the five of H10 were not measured and the
registry rule is that only measured variants count. The two acceptance-criteria
figures remain as they were; this note records why the
result did not follow them.

**What the rest of the document continues to say.** Several passages above do not
match what was executed and are left **as they are**, as they are frozen text: the
Gate 0 asks for "≥ 120 bp" and the "How to check" paragraph talks about quintile and
windows ≥ 120 bp, when the screening used 8 per side and its bar of 240 bp; and the
gate 7 (DSR), the “each variant” paragraph and the DSR control say “55
trials", when the real denominator is **50**. Read with this note there is no
ambiguity; rewritten, they would no longer be the pre-registration that was frozen.

**For the next family.** Either `k` and the notional are set, or the threshold is declared
in dollars per position and is recalculated by geometry. Both things at the same time
produce a document that can be read in two ways and a result that can be
compared with the wrong bar.
