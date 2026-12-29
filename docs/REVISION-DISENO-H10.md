# H7-H9 design review → H10 decision

**Date:** 2026-11-27
**Brings forward** the review that rule 2 of the plan requires after three families
consecutive failed (H7, H8, H9), scheduled for 01-08-2027.
**Decision:** **H10 is not on-chain.** It is the universe extension of H5 to the section
long section of perpetuals. The ten gates are not touched and H11 is not reserved.
**Scope:** it is not downloaded, it is not measured and no variants are added. `TRIALS.md`
is still at 50. (After the archive, and outside of this review, three were redone
H5 settings on the panel: the record is at **53**.)

## 1. What is decided here and what is not

This review does not choose which variant to try: it decides **which family to choose.
pre-register**, with what viability conditions and what is discarded. The
pre-registration with the five frozen variants is a separate document and is not
written before 2026-12-11, when the two-week break ends.

No backtest was run to write this. Everything that follows comes from
`ARCHIVO-H7.md`, `ARCHIVO-H8.md`, `ARCHIVO-H9.md`, `TRIALS.md` and arithmetic
of its own figures.

## 2. The arithmetic shared by the three failures

| | H7 taker flow | H8 spread between venues | H9 spot-perp basis |
|---|---:|---:|---:|
| OOS window | 1.83 y | 1.83 y | 1.83 y |
| Trades | 2,652 | 34 | 44 |
| Episodes | — | 17 | 22 |
| Episodes per month | — | 0.77 | 1.00 |
| Gross (USD) | negative | +199.10 | +140.76 |
| Costs (USD) | 0.0075 R/op | 119.00 | 192.50 |
| Net (USD) | −2,224 price | +80.10 | −51.74 |
| Net (%) | −27.33 | +0.32 | −0.21 |
| Annual on 25,000 | −15.9% | +0.18% | −0.11% |

The same account per episode, which is where the cause is seen:

| | H8 spread | H9 basis |
|---|---:|---:|
| Gross per episode | 46.8 bp | 20.5 bp |
| Cost per episode | 28 bp | 28 bp |
| Net per episode | +18.8 bp | −7.5 bp |
| Gross / cost | 1.67 | 0.73 |
| Episodes for 50 (100 ops) | 65 months | 50 months |

And the realized carry of H9 against its breakeven point:

- Round-trip cost: 4 sides × 7 bp = **28 bp** per episode.
- Average holding period: 15.6 days → **1.79 bp/day = 6.55% annualized** just to
  break even.
- Funding collected: 122.37 / (22 × 3,125) = 17.8 bp in 15.6 days →
  **1.14 bp/day = 4.16% annualized**.
- Basis (price): +18.39 USD on 68,750 USD-notional-episode = 2.7 bp. Noise.

**Even at zero cost, 4.16% of H9 doesn't beat a Treasury bill.** That is the
data that changes the laboratory reading: in the last three families the
problem was not the implementation, nor the cost, nor the sample size.

## 3. Three different causes, the same diagnosis

- **H7 — new data, wrong horizon.** Had the largest sample of
  all (2,652 trades) and the lowest cost (0.0075 R). The gross was already
  negative. The taker flow explains the price contemporaneously; to three
  days reverses or fades away. No z grid fixes that.
- **H8 — the premium was real and rare.** 12-41% annualized spread, +199 USD
  gross, 1.67 times the cost. But 0.77 episodes per month: for 100 trades
  65 months were needed. The sample gate was unreachable by construction.
- **H9 — the premium was where it was wanted, but it no longer pays.** The score of
  entry fell from 10.8 to 4.9 bp/day between development and OOS; the funding by
  episode ($5.56) was below cost ($8.75). Lowering the threshold
  only spread the same cost over a smaller carry.

**Common diagnosis.** All three charge a carry premium in liquid names and
these premiums are, after 2024-2026, at the risk-free rate or below the
friction. Ten families and 50 variants later, the conclusion is not "the
parameter": it is "the place where we were looking no longer pays."

## 4. What the laboratory has to correct (and it is not the hypothesis)

1. **A single OOS window and a single regime.** Development no longer reports: H9
  goes from PF 8.24 to 0.1356 and H7 from +328.7% to −27.3%. The 2020-2024 stretch
   rewards any signal that buys risk; 2025-2026 no.
2. **False diversification.** The top quintile of H9 was BNB in ​​13 of 22
   episodes; in H5 78% of the P&L was price and not funding; in H7 the basket
   of dollar-neutral alts remained beta. "20 names" is not a portfolio.
3. **Gates calibrated for H1/H3.** 100 trades in 22 months are 2.3 per
  month. Three families died there (H2 with 4, H8 with 17, H9 with 22) and two of
  them with positive gross. **The gates are not changed**: if the long section does not
  give 100 trades, it is archived like the others.
4. **Cost is not the enemy.** H9 paid R0.0175 per trade, fourteen times
  below the limit of 0.25 R. Lowering the toll does not create a premium.

## 5. Why H10 is not still on-chain

It was the ranking proposal. It is ruled out as **family** for four reasons,
in this order:

1. **It is not falsifiable with our gates.** A long BTC/cash with a weekly signal:
   (i) does not reach 100 operations in 22 months — regime changes are counted
   by tens, not by hundreds—; (ii) a DD ≤ 2.5% is impossible while maintaining
   BTC; (iii) if you stay out of the market most of the time to
   protect the DD, the benchmark of beating BTC in net fails. The family does not
   can pass or fail: it produces a report that decides nothing, and the
   laboratory already knows what that is (H2: +2.35% with 4 episodes).
2. **It is not new data, it is beta with another name.** The supply of stablecoins grows
   with collateral and leverage, which grow with the price. Is
   coincident or delayed. H6 already showed the cost of confusing beta with premium:
+148× in development and −40.8% in OOS with worse drawdown than BTC.
3. **Endogeneity and revisions.** The series by DefiLlama chain are
  are rebuilt (UST break in 2022, bridged supply changes). A
  7/30-day growth is sensitive to these revisions.
4. **The evidence cited does not use the free data.** The reservation paper
  exchange reserves paper (JBF 2022) uses CryptoQuant proprietary clustering; the free part —
  aggregate supply and TVL — is exactly what the paper did not measure.

**Conclusion:** on-chain remains a possible **regime filter** from another
strategy, never as its own family. There is no pre-registration.

## 6. The alternatives, with the criteria of the ranking itself

| Family | Premium per episode | Falsifiable with gates? | Deployable? | Non-measurable risk | Verdict |
|---|---|---:|---|---|---|
| Cross-sectional carry in the long section (ext. H5) | High: dispersion increases as capitalization decreases | Yes | Yes, only perpetual | Delisting, liquidity | **elected (H10)** |
| Spread between venues in the long stretch | High | **No**: Hyperliquid has no history of small caps | Yes | Venue | out for data |
| Stablecoin on-chain flows | Beta, not prime | **No** | Filter only | Endogeneity | discarded as family |
| Macro liquidity | Beta | Yes, but it is timing of an asset | Yes | Regime | discarded (already H6) |
| Options volatility premium | Real | **No**: no free executable surface | No | Tail | discarded |
| Waterfalls and open interest | Real | **No**: truncated history | No (minutes) | Latency | discarded |
| Another price/funding grid in majors | None | Yes | Yes | — | **prohibited** by post-mortem |

There is no family left with its own data, falsifiable test and available execution that
is not the long section.

## 7. The decision: H10 = H5 in the long section

**What it is.** The same cross-sectional funding engine as H5—dollar-neutral,
signal with data up to t-1, quintiles or deciles, cost per leg and side—on a
universe of **30-60 USD-M perpetuals outside the top 20**, with filter
liquidity calculated point in time and a panel that **includes the symbols
delisted**.

**Why it is legitimate and not "just another variant".** The post-mortem admits three
new reasons to return to a family: data, universe or microstructure. Here
the reason is the universe, and the restriction that killed H8 and H9 — premium per episode
of the order of cost, one episode per month — is exactly what changes when you go down in
capitalization: the dispersion of funding is much greater and the extremes are
frequent. The construction or any threshold is not touched.

**It is declared as a universe extension of H5**, not as a new family. The DSR
of H10 will count the previous 50 variants, not five.

**Viability condition, before pre-registering.** The panel must include
the perpetuals that Binance delisted, with their funding. If Binance Vision does not allow
reconstructing the funding of a delisted contract, H10 cannot be measured without
survivorship bias — and the bias is exactly what makes the long section
look profitable — so **it is not pre-registered**: the closing report is written.
closing. This check is a data availability check, not a measurement.

**Checked on 2026-11-27: condition is met.**

Binance Vision Public Listing Census (`scripts/check_h10_funding_coverage.py`,
output in `data/h10_coverage.json`): of the symbols with monthly `fundingRate`,
**202 do not have a file for 2026-10** — delisted or without data in October — and
**157 of them retain 12 months or more of funding and 73 retain 24 or more**. The
sample with more history reaches 72 months (ICXUSDT, STORJUSDT). The daily
candles of the same symbol are also in the file, so there is price and
volume for the liquidity filter.

It is not enough that the file exists: six ZIPs from the last month of
each symbol were verified against their `.CHECKSUM`. The six pass and bring
real rows. Proof that the series ends in a delisting and not in a cut
publication is **SXPUSDT**: its last month is 2025-12 and it only has **14 rows**,
ending on 2025-12-05; a live symbol does not leave a truncated month. ICXUSDT and
STORJUSDT end on 2026-08-27, also in the middle of the month.

**Consequence:** the H10 panel can be built point in time with the
The long-range survivorship bias — which would
make the family look profitable by construction — is closed by
data availability, not by assumption.

What the check **doesn't** solve, and the pre-registration must declare:

- The universe of each date is reconstructed with the first and last month of each
  symbol, not with today's `exchangeInfo`, which only lists what it quotes.
- The high and low months are truncated; they are discarded or prorated, and
  the rule is set before measuring.
- There are symbols with funding and without candles, or the other way around; the panel is the intersection.
- The funding of a delisted contract says nothing about its liquidity during life: the
  filter is calculated with the volume of its own candles, not today's.

**Declared cost.** 10 bp per leg and side (40 bp round trip), above
the 7 bp of the majors, because the spread is wider. It is declared in the
pre-registration, it is not adjusted after seeing the result.

**Gates.** The ten of the plan, unchanged: ≥ 100 OOS trades, PF > 1.10,
expectancy > 0.05 R, cost < 0.25 R, P&L without top-5 > 0, PBO ≤ 0.20, DSR ≥ 0.95,
2× stress with PF > 1.00, CPCV and random entries.

### 7.1 Minimum dispersion threshold, set before measuring

This number is declared here, with the cost already written and without having consulted a
panel day only. It is not an entry filter: it is the economic condition that
panel day only. It is not an entry filter: it is the economic condition that
family is archived **without calculating P&L**.

**Unit.** 25,000 USD gross: 4 long positions and 4 short positions of 3,125 USD each.
**An episode is a position**, from entry to exit, and there are **two
trades**; this is how the simulator counts them (`operations = 2 * len(episodes)`).
R = **250 USD**: `RISK_FRACTION = 0.01` on `CAPITAL = 25_000` in
`server/funding_xs.py`, a constant imported by `server/basis_carry.py`.

A position pays 10 bp on opening and 10 on closing: **20 bp = $6.25** round trip.
The expectancy gate asks for R0.05 **per trade** = $12.5; an
episode is two trades, so you need **25 USD net**, which on 3,125
of notional is **80 bp**.

**Same day correction.** The first version said R = 500 USD and 100 bp,
deduced from two shortcuts: divide the cost of the H9 episode by R without
split it between your two operations, and treat the episode as the complete pair
(40 bp) when the simulator counts one position (20 bp). With the code in front,
8.75 / 2 / 250 = 0.0175 R, which is exactly what H9 publishes. **The threshold
stays at 120 bp, not 100.**

**Where does the number come from?** Each gate imposes a different minimum gross:

| Requirement | Cost per position | Minimum gross | Net left |
|---|---:|---:|---:|
| Survival (break-even) | 20 bp | 20 bp | 0 |
| PF > 1.10 | 20 bp | 22 bp | 2 bp |
| Expectancy > 0.05 R/op | 20 bp | 100 bp | 80 bp = 25 USD |
| Stress 2× (PF > 1.00) | 40 bp | 40 bp | 0 |
| **2× stress with the same margin** | 40 bp | **120 bp** | 80 bp = 0.05 R/op |

**Declared threshold: 120 bps of dispersion captured per position and episode**,
$37.50. The rule that applies to pre-registration is a sum, not a multiple:

> gross per position ≥ 0.1 R + 2 × round trip cost

With R = 250 and 6.25 USD cost: 25 + 12.5 = 37.50 USD = 120 bp over 3,125. The
duplicate cost is already in the formula, so the threshold is not "the minimum
to tie" but the minimum to keep charging 0.05 R per trade when the
toll doubles.

**Why not 100 bp.** 100 bp is just the point where expectancy touches 0.05 R
with normal cost: zero margin, and the gate asks ">". With 120 bp the margin
survives 2× stress, which is the test that should require the most.

**The figure in bp is not universal.** 0.1 R are fixed dollars and the notional per
position no: with 2 positions per side (6,250 each) the same 37.50 USD are
60 bp, and with 8 per side (1,562.50) it is 240 bp. That is why pre-registration sets the
threshold in **dollars per position** and publishes 120 bp as its equivalent for the
candidate geometry. Comparing variants of different size in bp would be
comparing two different things; between variants we compare in R, as always.

**Over time.** The threshold is per episode; holding period is frozen in
pre-registration. The conversion is published now so that no one chooses to stay
longer after seeing the result:

| Holding period | bp per day | Annualized | Non-overlapping windows in 22 months |
|---:|---:|---:|---:|
| 7 days | 17.14 | 62.6% | 96 |
| 14 days | 8.57 | 31.3% | 48 |
| 21 days | 5.71 | 20.9% | 32 |
| 28 days | 4.29 | 15.6% | 24 |
| 42 days | 2.86 | 10.4% | 16 |

The last column is the other side of the threshold: the longer the stay,
the fewer independent windows to calculate the median (96 with 7 days, 16
with 42) and the more fragile the screening. The trade sample is not a
limit: with 8 positions per rebalance, the 100-trade gate is covered
in seven weeks.

The 7-day row was added on 2026-11-27, by freezing the holding period in
`docs/PRE-REGISTRO-H10.md`, and before downloading a single day of the panel. It is left
noted so that the table does not appear adjusted after the fact: the formula did not change;
only the row that the pre-registration needed was published.

**How ​​to measure it, without strategy.** On the frozen panel, only funding and without
prices: in non-overlapping windows of the declared permanence, the average of the `k`
names with the highest signal except the lowest `k`. The median is published, p25
and the proportion of windows ≥ the bar of their geometry (`30 × k` bp: 120 with 4 per
side, 240 with 8).

**The criterion is the median, not the mean.** The top-5 gate already punishes the
concentration; using the average here would let a week of 400 bp pay
forty flat weeks. If the median does not arrive, H10 is not viable although the mean is.

**It is dispersion of funding, not price.** If the threshold is only reached when
the price is added, the family is H5 again and it is archived. Price P&L is
measured separately and does not count toward this number.

**If it does not arrive.** It is archived. The threshold is not lowered, the holding period is not extended
to improve the annualized figure, the decile is not changed and a quintile is not tested
"because the decile did not show signs." If it reaches 60-99 bp, the expected result is
that of H8 — positive and below the gate — and it is archived the same way.

**If the actual cost rises.** The rule applies to the declared cost: at 15 bp per
leg and side the cost per position would be 9.375 USD and the threshold 43.75 USD = 140 bp.
The declared cost is not revised after viewing the fills of a backtest.

**Screening result (2026-11-27).** It was executed on the frozen panel and
**did not pass**: 187 windows, median **80.51 bp**, p25 21.01, p75 187.61, 20.3%
of windows above the bar of its geometry (240 bp), median margin of
−159 bp. The average (149.30) did pass, which is exactly
why the criterion is the median. H10 was archived without backtest in
`docs/ARCHIVO-H10.md`.

**What happens to the expectancies already published.** Nothing: they are not recalculated. H5
(0.0301 R) and H9 (−0.0047 R) came out of the same code with R = 250 and per
trade, so they were fine. The verification closes on both sides:
0.0301 × 250 × 800 trades ≈ $6,020, up from $6,087 at +24.35%
on 25,000 of H5; and −0.0047 × 250 × 44 = −51.7 USD, which is the net of H9. The
mistake was mine in this section, not in the files.

**Beta.** The price P&L and the funding P&L are published separately, and the beta
portfolio residual against BTC. If the net is mostly price,
archive it: it would be H5 again, with more noise.

**What would kill it.** Less than 100 trades; unresolved survivorship; net
explained by price; DSR below 0.95; top-5 that changes the sign; and a
median dispersion per episode below the bar of its geometry — 240 bp with
8 per side, 120 with 4 — (§7.1).

**What would success mean?** That the long-term premium exists and is the payment
due to illiquidity and risk of delisting. That is a risk that this backtest does not
the result is documented as a finding and **it will not go to
paper**. An illiquidity premium does not become a $25,000 strategy
without measuring that risk, and it is not measured with free data.

## 8. What is not done in this review

- Holdout does not open 2026-12-01/2027-05-31.
- `live_enabled` is not touched (it remains `false`).
- Nothing is measured nor are H10 variants added: `TRIALS.md` is still at 50. The
  step to 53 comes from redoing H5 on the panel, which does not add any variants to
  this family nor changes its verdict.
- H7-H9 gates, costs and verdicts are not changed.
- H11 is not reserved. If H10 fails, no family remains in the allowed space and
  the 2027-02-26 gate is resolved with the closing report.

## 9. Calendar

| Date | Milestone | Deliverable |
|---|---|---|
| **2026-11-27** | This review | `docs/REVISION-DISENO-H10.md` |
| ~~2026-12-11~~ **2026-11-27** | H10 pre-registered (brought forward) | `docs/PRE-REGISTRO-H10.md`: 5 variants and 120 bp frozen |
| ~~2026-12-18~~ **2026-11-27** | H10 archived without backtest | `docs/ARCHIVO-H10.md`; screening 80.51 bp vs 240 bp |
| **2027-02-26** | Research hard gate | no changes |

The two-week break closed on **2026-11-27** upon writing pre-registration,
by explicit indication and not by convenience of the calendar. It keeps what
the pause protected: the measurement was made with the rules already frozen and the panel
hashed and closed before looking at any scatter, and between pre-registration and
screening no thresholds were touched and no variants were added. What was not kept
was the separation of dates — both fell on the same 2026-11-27, three weeks
before the planned 2026-12-18 —; what you gain is weeks of margin before the
hard gate, not more weeks of searching.

## 10. Annex — where the numbers come from

- H9 round-trip cost: 2 legs × 2 sides × 7 bp = 28 bp on 3,125 USD
  = $8.75 per episode. 22 episodes × 8.75 = $192.50, which matches
  the file.
- Breakeven point: 28 bp / 15.6 days = 1.795 bp/day; × 365 = 6.55%
  annualized.
- Carry earned: 122.37 USD / (22 × 3,125) = 17.8 bp in 15.6 days =
  1.14 bp/day = 4.16% annualized.
- H8: (179.90 + 19.20) / 17 = 11.71 USD per episode over 2,500 USD per leg =
  46.8 bp; cost 119/17 = 7.00 USD = 28 bp.
- Annualization on capital: H8 +0.32% / 1.83 a = +0.18%/year; H9 −0.21% /
  1.83 y = −0.11%/year. Capital is idle most of the time; the
  return per unit of notional deployed is better than that of capital, and even
  so H9 does not cover costs.
