# Data Audit Charter — H12 (v2.0)

**Version:** 2.0
**Date:** 2026-11-29
**Status:** **FROZEN.** Supersedes charter v1.0
(`docs/AUDIT-H12-DATOS.md`), which is not edited and remains as a historical version.
**Family:** H12 — passive liquidity in forced liquidation cascades.
**Trial:** none. This document does not assign a test number or modify
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31, sealed. This charter does not use it, look at it,
or download it.
**Pre-flight:** 2026-11-29, over the existing 30 days. Hashes in §10.

**Decisions frozen in this version:**

| Decision | v2.0 |
|---|---|
| Venue | **Binance USDⓈ-M perpetual (linear)** |
| Symbols | `BTCUSDT` and `ETHUSDT` |
| Window | **2025-11-01/2026-10-31 UTC**, 12 continuous months |
| Budget | **≤500 EUR of data** and ≤40 h of work |
| Frequency | **G4-F** at 10 M: ≥50 raw clusters and ≥30 effective |
| Economy | **G6-E** at 25 M: ≥10 events and ≥20 conservative fills |
| Partial pass | **Does not exist.** No CONDITIONAL GO; only GO or NO GO |
| 25M event | Observation **unconfirmed**; not used as an anchor |

---

## 0. What this charter decides, and what it doesn't

It decides **whether the available data allow H12 to be measured without inventing the book,
the liquidations, or the fills**. It does not decide whether H12 wins.

It is not a pre-registration. It does not contain entry or exit rules for a strategy,
does not calculate P&L, PF, DSR, or PBO, does not run paper or live, and does not commit capital.

A **GO** verdict only authorizes writing a separate pre-registration. That
pre-registration, if written, will freeze the strategy, the evaluation window,
the gates and the test number. None of that is done here.

**This document does not initiate any downloads.** Running the audit requires
separate authorization and starts at the cheap liquidation checkpoint
(§2.4 and §8).

---

## 1. Hypothesis and why v2.0 exists

Forced liquidation cascades generate a large forced flow and little
elasticity. A passive limit order, placed on the opposite side of that flow
before or during the waterfall, can be filled at a better price than the mid
later and capture part of the impact and reversal. The payer is the liquidated
trader and the settlement engine; the edge is not predicting the cascade, it is
providing liquidity.

The audit checks four preconditions:

1. Liquidations can be identified with timestamp, side, price and size.
2. The L2 book can be rebuilt in the event window.
3. A conservative fill model produces verifiable fills, not imaginary ones.
4. There are enough independent episodes, capacity and regime for a
   future pre-registration not to repeat H2/H8.

v1.0 counted clusters with the 10 M floor and, from that same sample,
estimated capacity, cost and markout. That mixes two questions:

1. **Frequency (10M):** Are there enough independent cascades to measure?
2. **Economy (25 M):** Does the large waterfall pay the edge after costs?

v2.0 separates the gates: **G4-F** decides whether there is a sample; **G6-E** decides whether
the ≥25M event economy pays. Neither replaces the other and there is no
compensation between them.

### 1.1 30-day evidence

In the 30-day descriptive sample (`docs/H12-ESTUDIO-REVERSION.md`), with the
v1.0 trigger and 30 minute separation:

| 5 min floor | Trigger minutes | Clusters |
|---|---:|---:|
| 10 M | 8 | 5 |
| 25 M | 1 | 1 |
| 50 M | 0 | 0 |

The 5 10M clusters have a median reversal of **1.1 bp at 1 minute**,
19,4 bp at 5 min, 58,3 bp at 30 min and 99,99 bp at 60 min; **0/5** reach 100 bp
on the probe horizon. The only 25M event (26.78M at 5 min) is
better at 60 min (146.7 bp), but its reversal at 1 min is **−3.3 bp** and at 5 min
19,4 bp.

That does not prove that the 25M economy fails: it is a single observation and is not
a backtest. What it does show is that **the 10 M count says nothing about the
economy of 25 M**. v2.0 cannot use the 5 10M clusters as proof that
large events pay, nor can it require 30 25M clusters before
starting to look.

### 1.2 Pre-flight 2026-11-29

Three checks were run on the 30-day CSV. The detail is in
`docs/H12-CHECKS-GRATIS.md`.

**Venue parity.** Only Binance crosses the 10M floor:

| Venue | Trigger minutes | Raw clusters | Effective | 25M | Maximum 5 min |
|---|---:|---:|---:|---:|---:|
| **Binance** | **8** | **5** | **4** | **1** | **26,78 M** |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M |
| OKX | 0 | 0 | 0 | 0 | 4,43 M |

The v1.0 venue, Bybit, has **zero** events in the sample. v2.0 does not
inherit "venue Bybit": the only venue with events is Binance. Binance signal plus
Bybit execution would be another hypothesis (H13), with its own lead-lag and basis, and is not
mixed into this charter.

**25M adjusted.** The only event in the sample is Binance ETH 2026-07-15
12:53 UTC: 26.78 M raw. With the cross-check ratios (0.807 ETH; 0.855
total; 0.949 window) it remains at **21.61-25.41 M**:

| Correction | Factor | Adjusted notional |
|---|---:|---:|
| ETH, daily ratio | 0,807 | **21,61 M** |
| Daily total | 0.855 | 22.90M |
| Event window | 0.949 | **25.41 M** |

At 20 M there is 1 event; at 25M, 1; at 30 M, 0. There is no other event besides
26.78 M between 20 and 30 M. **Without confirmation, the 25 M count of the sample is not
0: it remains indeterminate between 0 and 1. It is only 0 if the daily ETH correction is applied
(0.807 → 21.61 M); with the total ratio or the window ratio it remains
1.** That is why the event is not used as a calibration anchor (§9).

**10/20 gates.** With 1 event every 30 days (12.17/year), P(≥10 events)=0.772.
With 10 events and 50% fill, P(≥20 fills)=0.563; the median is 20 and the
5th percentile is **15**. The joint probability is **0.686** with 50% fill,
0.468 with 40% and 0.173 with 30%. The 20 fill gate is the median, not a conservative
floor: a correct model fails 43.7% of the time. It remains 20
and the risk of a false negative is declared; it is not presented as a neutral gate.

**Quote.** CryptoStruct charges 1 EUR/instrument-day and the credit includes
L2, trades and liquidations. 250 EUR = 375 instrument-days; BTC 12m = 365;
BTC+ETH 12m = 730 = **500 EUR**. The only 25M event is ETH; BTC-only has no
25 M prior. The minimum viable for v2.0 is **500 EUR**; 250 EUR only
covers BTC for 12 m or BTC+ETH for 6 m, and both probably fail.

**Consequence:** v2.0 freezes with Binance as the primary venue, 500 EUR for BTC+ETH
12 m and the 25 M event as an unconfirmed observation. Nothing is purchased
until the audit has separate execution authorization.

---

## 2. Scope, venue, window and sources

### 2.1 Universe

- **One venue:** Binance USDⓈ-M perpetual (linear).
- **Two symbols:** `BTCUSDT` and `ETHUSDT`.
- **No alts, no spot, no COIN-M and no second venue.** If the mechanism
  exists only in alts, it is another audit, with another budget and another charter. No
  symbols are added after seeing that events are missing.
- **No Binance signal + Bybit execution.** That combination is H13 and requires a
  lead-lag and basis study; it is not mixed with H12.

### 2.2 Window

The frozen window is **2025-11-01 00:00 UTC to 2026-10-31 23:59:59 UTC**:
the full 12 months prior to freezing, within the maximum allowed.

- **Minimum:** 12 continuous months.
- **Maximum allowed:** 2023-04-05/2026-10-31.
- **Prohibited:** any data since 2026-12-01. The holdout is not used even as
  warm-up or as a control.
- The window is set **before** counting 12 month events. If the primary provider
  does not cover that entire window, the audit stops before purchasing
  or changes sources within budget; **the window is not shortened after
  seeing the count**.

### 2.3 Sources

**Candidate primary source:** CryptoStruct, 1 EUR/instrument-day, with L2,
trades and liquidations. The 500 EUR pack gives 750 instrument days; 730 are consumed
(BTC+ETH × 365) and 20 are left in reserve.

**Blocking condition:** before paying, the source bake-off must verify that
CryptoStruct covers Binance for the full window, with the fields and
quality that G2 demands. If it does not, the audit stops; Tardis Academic
(958 EUR) falls outside the 500 EUR budget and is not used without a new
decision.

**Contrast:** Tardis.dev for L2/trades/liquidations and CoinGlass only for
aggregates. CoinGlass is not useful for timing a waterfall: its 4 h aggregates
do not have the trigger resolution.

**Source bake-off required:** compare at least two candidates within 5 days of
event on schema, timestamps, sequence gaps, liquidation recall and
cost. **One** primary source is chosen; the others are only a contrast. Timestamps
from different vendors are not mixed without documented alignment.

The primary source must have:

- exchange and reception timestamps;
- sequence numbers in the book;
- liquidations with timestamp, side, price and size;
- documented schema, checksums and license/ToS;
- verifiable daily and per-symbol coverage.

### 2.4 Budget and cheap checkpoint

- **≤500 EUR of data.** 730 instrument days for BTC+ETH 12 m; 20 in reserve.
- **≤40 hours of work.**
- **First checkpoint (stage A):** liquidations only, 4-6 h.
- **L2 is not purchased** until stage A passes G4-F: ≥50 raw clusters,
  ≥30 effective, ≥10/year, ≥3 quarters, ≥25% per direction and top-5 ≤50%.
  There is no conditional pass for 30-49 clusters.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  passes G4-F.

---

## 3. Frozen definition of waterfall

### 3.1 Terms

- **t0:** first minute in which the trigger is crossed.
- **Liquidation record:** source row with timestamp, symbol, side
  (liquidated position), price and size/notional.
- **Forced flow:** if longs are liquidated, the flow is selling; if
  shorts are liquidated, the flow is buying.
- **Passive side:** the opposite of the forced flow. With long liquidations, the
  passive side is buying; with short liquidations, it is selling.
- **Depth at 10 bp:** for passive buying, the sum of bids from the best bid
  up to 10 bp below mid; for passive selling, the sum of asks from the best
  ask up to 10 bp above mid. It is measured in USD at t0.
- **Raw cluster:** event with a minimum separation of 30 minutes from the
  previous one. Two symbols that fall within 30 minutes form **one temporal
  cluster**, not two independent observations.
- **Effective cluster:** collapse the raw clusters of the same calendar
  week and the same liquidation side into one. It is the conservative
  unit for the sample gate.
- **25 M event:** subset of the 10 M clusters whose notional
  liquidated in 5 min is ≥25 M. It is not a new cluster and is not counted twice.

### 3.2 Primary trigger

An event exists when, at t0:

1. The notional liquidated in the **last minute** is **≥5M USD**.
2. The notional liquidated in the **last 5 minutes** is
   **≥max(10 M USD, 0,5 × depth at 10 bp at t0)**.
3. There are **≥5 liquidation records** in the 5-minute window.

The event ends after **15 minutes without a record ≥1M USD**. The 5-minute
window and the calm close are cataloging rules; they are not used to
decide the fill, which can only use information available at t0.

### 3.3 Two-stage selection

**Stage A — liquidations only (cheap):**

- Candidates with 1 min ≥5 M and 5 min ≥10 M.
- At least 5 records.
- 30-minute de-duplication.
- This stage does not use a book or any subsequent price.

**Stage B — with L2 (after unloading windows):**

- Apply the depth filter `5 min ≥0,5 × depth at 10 bp`.
- The final catalog is the one from stage B.
- The catalog freezes **before** looking at the reversal or markout.

**Stop rule:** if stage A does not reach 50 raw clusters or 30 effective,
or does not meet the rest of G4-F, the audit stops before purchasing L2. If
stage B leaves fewer than 50 raw or fewer than 30 effective, it stops after
L2. The threshold is not lowered to reach 30.

The catalog carries two flags: `cluster_10m` and `event_25m`. `event_25m` is a
subset, never a new cluster. Counts are published separately, with
dates, directions and notionals.

### 3.4 Declared sensitivity, not a rescue

Counts and quality are reported for:

| Parameter | Primary | Sensitivity |
|---|---:|---|
| 1-minute trigger | 5 M USD | 2,5 / 5 / 10 M |
| 5-minute floor | 10 M USD | 10 / 25 / 50 M |
| Depth ratio | 0,5× | 0,25 / 0,5 / 1,0× |
| Separation between events | 30 min | 15 / 30 / 60 min |
| Confirmation bin | 5 min | 1 / 5 / 15 min |

Sensitivity is published to understand the regime, **not to choose later
the threshold that gives more events or a better markout**. The primary one is the one in the table and
freezes with this charter.

---

## 4. Fill probe

The probe is a measuring instrument, not a strategy. One rule for
all events, with no parameter search.

### 4.1 Placement

At t0, on the passive side:

| Offset from the best price | Order price |
|---:|---|
| 0 bp | Best bid (buy) or best ask (sell) |
| 2.5 bp | 2.5 bp below the bid or above the ask |
| 5 bp | 5 bp below the bid or above the ask |
| 10 bp | 10 bp below the bid or above the ask |

- Four post-only orders per event, **3,125 USD each**.
- Prices rounded to the tick; never cross the spread.
- Cancel at **60 seconds** or at the close of the event, whichever comes first.
- No re-quoting, no chasing the price, no increasing size, no changing the
  offset after seeing the result.

With 50 clusters and 4 orders per event there are 200 potential orders. With a
50% fill rate that reaches 100 fills; with 30% only 60. The fill gate
(G5) requires **≥100 conservative fills** in the full 10 M sample, not an
isolated percentage.

### 4.2 Conservative model

- **Queue:** our order trails all visible size at its level at t0.
- **Consumption:** a trade only consumes queue if it executes at our price or worse.
- **No imaginary fills:** no fill is assumed for cancellations, hidden
  liquidity, iceberg orders or queue priority.
- **Partials:** proportional to the volume consumed by the queue; partial
  fills are allowed, but the capacity gate requires at least one full fill per
  event at the 25th percentile.
- **Latency:** the order arrives with the p95 latency measured in the audit or, if it
  cannot be measured, 500 ms. It does not fill before it arrives.
- **Fees:** maker fee of the published level; exit as taker or passive at 60 s.
- **Price:** the fill executes at our limit, never at a better price.

### 4.3 Calibration

If a sample of real fills from a later pilot exists:

- ≥100 fills to calibrate.
- Fill rate error ≤10 pp.
- Median absolute price error ≤1 tick; p95 ≤2 ticks.
- Size error ≤20%; zero overfills.
- Adverse markout p95 at 1/5/30 min ≤1 R.

If no such sample exists, the model is declared **uncalibrated**. An uncalibrated
model can serve a pre-registration with a conservative lower bound, but
**does not authorize capital promotion**. The pre-registration must include an
explicit calibration plan.

**v2.0 decision:** G6-E uses the same conservative model from §4.2, calibrated, if
a real sample exists, on the complete 10 M sample. It is not recalibrated on
25 M events: there are too few and the extrapolation is declared. If there is no
real sample, G6-E can only produce a conservative lower bound and does not
authorize capital.

### 4.4 Metrics that are published

- Fill rate by offset and by size.
- Visible queue ahead and time until fill.
- Notional filled per event (p25, median, p75).
- Sensitivity to latency ×2 and queue ×2.
- Markout at 1/5/30 min.
- Fills per cluster and total fills.

---

## 5. Capacity, cost and risk

### 5.1 Capacity

Capacity is not measured with the $3,125 probe: it is estimated from depth
and the aggressive volume of the event.

- **Expected laboratory gross:** 25.000 USD.
- **Depth at 10 bp:** p25 ≥2× the expected gross (50.000 USD); median
  ≥5× (125.000 USD).
- **Aggressor volume of the event:** p25 ≥1× the expected gross (25,000 USD).
- **Concentration:** each probe order ≤5% of the visible size at its level
  at t0.
- If H12 is to scale above $25,000, the gate is recalculated for the target
  AUM: 10× at the 25th percentile, not 2×.

Capacity is measured against laboratory gross (25k), not the 25M
of the event. The 25 M selects the large waterfalls; it does not change the size of
the probe.

### 5.2 Cost

- All-in cost = maker fee + exit fee + funding + slippage.
- Must be **≤25% of the median absolute move at 5 minutes** during the
  events.
- AND **≤0.25 R per transaction** (R = 250 USD).
- If the cost eats the typical move, there is no strategy to audit.

### 5.3 Risk

- Adverse markout p95 ≤1 R at 1/5/30 min.
- Margin and leverage compatible with not self-liquidating during the event.
- If the adverse p95 scenario exceeds 1 R, size is reduced or trading stops.

---

## 6. Gates

Each gate is **pass/fail**. No compensation between gates: a hard failure
stops the audit. There is no CONDITIONAL GO.

### G0. Scope

- One venue (Binance USDⓈ-M), two symbols, declared window, no holdout, no
  paper/live.
- Charter frozen before the first download.
- **Stop:** another universe is used, a symbol is added after viewing events, or
  the holdout is touched.

### G1. Provenance and integrity

- Manifest with source, license/ToS, date, SHA-256, schema and time zone.
- 100% of files verified by hash.
- Duplicates of `(timestamp, sequence)` <0,01 %.
- ≥95% of days present.
- No gap >5 minutes within an event window.
- **Stop:** undocumented transformations, a source without checksums, gaps >5%
  or mixing sources without alignment.

### G2. Liquidations

- Primary source with timestamp, side, price and size; not just daily aggregates.
- Independent contrast over ≥30 days:
  - event recall ≥90 %;
  - notional captured ≥80 %;
  - median timestamp offset ≤1 s and p95 ≤5 s;
  - side/price/size present in ≥99% of records.
- Linkage with trades: in ≥80% of events, the liquidated notional falls between
  0.5× and 2× the aggressor volume on the same side in the window.
- Side mapping verified by hand on 10 events: zero errors.
- **Stop:** only 4 h aggregates exist, recall <80%, side/size missing, or linkage
  <50 %.

### G3. Book

- ≥99% of event windows are reconstructed without sequence gaps.
- ≤0,01 % of crossed updates after a 100 ms grace period.
- ≥95% of windows have non-zero depth at 10 bp.
- Size of the best bid/ask present in 100% of snapshots.
- Median update interval ≤100 ms; p99 ≤1 s.
- Deterministic reconstruction from snapshot + deltas; mandatory resnapshot
  if there is a gap.
- **Stop:** >1% of windows with gaps, >0.1% of crossed books or missing
  visible queue at the best level.

### G4-F. Frequency (10 M)

**Question:** Are there enough independent clusters at 10M to measure?

**Cluster definition:** that of §3.1. A 10M cluster is an event with 5 min
≥10 M, ≥5 records, a minimum separation of 30 min from the previous one and
de-duplication per week and direction. 25M events are **not** counted a second
time as 10M clusters: they are the same cluster with a larger label.

**Pass criteria:**

| Criterion | Threshold |
|---|---:|
| Raw clusters | ≥50 |
| Effective clusters | ≥30 |
| Clusters per year | ≥10 |
| Distinct quarters | ≥3 |
| Long/short direction | ≥25% each |
| Top-5 share of total notional | ≤50% |
| Potential orders | ≥200 (4 per raw cluster; 50 × 4) |
| Control windows | 20 |

**The count is from the chosen venue.** In the 30-day sample, Binance has 8
trigger minutes, 5 raw and 4 effective clusters; Bybit and OKX have 0. G4-F cannot
be evaluated "in general": it is evaluated on Binance, the frozen venue.

**What it authorizes:** only passage to the next data section (L2 for the event
windows) and the economic evaluation. **It does not authorize GO.**
**What it does not do:** it does not measure capacity, cost, markout or P&L; it does not say
the strategy is good; it does not authorize L2 if it fails.

### G5. Fill model

- Documented, deterministic and conservative model (§4.2).
- **≥100 conservative fills** in the full 10 M sample.
- p25 of the notional filled per event ≥1× the order size (3,125 USD).
- Published offset fill curve; the best offset is not chosen afterwards.
- Sensitivity: latency ×2 and tail ×2 do not lower the fill rate by more than 10 pp.
- Calibration: if real fills exist, the errors of §4.3; if not, declare the model
  uncalibrated and the pre-registration must include a calibration plan.
- **Stop:** <100 conservative fills, p25 of notional filled <1× the order,
  fill rate <10% at all offsets, or the model only works with a perfect
  queue.

### G6-E. Economy (25M)

**Question:** in large cascades, does the passive probe win after costs
and survive the adverse scenario?

**25M event definition:** subset of the 10M clusters whose
notional liquidated in 5 min is ≥25 M. The same 30 min separation applies
and the same de-duplication; a 25M event is not counted twice. **All** 25M
window events are used, not the best.

**Minimum evidence:**

| Condition | Threshold | If it is not met |
|---|---:|---|
| Independent 25 M events | ≥10 | <10: **NOT EVALUABLE → NO GO** |
| Conservative fills in the 25 M subset | ≥20, with ≥1 fill in half the events | **NOT EVALUABLE → NO GO** |
| Directions | ≥2 events per direction | **NO GO**; reported |
| Concentration | top-1 ≤50% of 25 M notional | **NO GO**; reported |

The minimum of 10 events is not a global frequency gate: global frequency
is judged in G4-F at 10 M. It is the minimum so that the 25 M economy is not
decided by a single waterfall.

**Fill rule (explicit).** The probe launches 4 orders per event, so the
maximum fills in a section is `4 × events`. With 5 events the maximum is 20
orders and **30 fills is impossible**; with 9, the maximum is 36 orders and 30 fills
would require **83% fill**, well above the 50% assumed by the conservative
model. That is why the floor is expressed per event and not as an absolute:

- **≥20 fills in total**; with 10 events that is equivalent to 2 fills per event
  on average. It is the same 50% rate with which v1.0 reaches 100 fills with 200
  orders.
- **≥1 fill in at least half of the events**, so that the total does not depend
  on a single cascade.
- **There is no 5-9 event band and no CONDITIONAL GO.** Fewer than 10 events or
  fewer than 20 fills is **NOT EVALUABLE → NO GO**, not a partial pass.

**Risk of false negative.** With the observed rate and 50% fill, the
joint probability of passing 10 events and 20 fills is **0.686**; with 40% fill,
0.468; with 30%, 0.173. The 20 is the median of Binomial(40; 0.5), not a
conservative percentile; the 5th percentile is **15**. Maintaining 20 requires declaring that
risk: the gate can fail by sampling even if the premise is true.

**Economic criteria** (only on the 25 M subset, with the
3,125 USD order and the conservative model):

| Criterion | Threshold |
|---|---:|
| Depth at 10 bp on the passive side | p25 ≥2× 25 k; median ≥5× 25 k |
| Aggressor volume of the event | p25 ≥1× 25 k |
| All-in cost | ≤25 % of the median absolute move at 5 min and ≤0,25 R |
| Median net markout at 1 min | >0 after costs |
| Adverse markout p95 at 1/5/30 min | ≤1 R |
| Fill model | §4.2/§4.3: calibrated if a real sample exists; if not, uncalibrated with a lower bound; latency ×2 and tail ×2 do not turn the median negative; zero overfills |

**The markout that decides is 1 minute**, which is the real life of the probe
(§4.1). The markouts at 5/30/60 min are diagnostic and do not rescue the gate: an
event with 146,7 bp at 60 min and −3,3 bp at 1 min does not pass G6-E.

**What it authorizes:** only the judgment that the economy of events ≥25 M is
viable with the conservative model. **It does not authorize GO on its own.**
**What it does not do:** it does not count 25M events as additional frequency; it does not lower the
10 M floor; it does not use the best event; it does not authorize capital.

### G7. Leakage and reproducibility

- Event detection uses only data up to t0; the fill uses the book at the
  order's arrival.
- Poisoned future proof: shifting subsequent data +1s does not change the
  catalog or fill decisions.
- Two runs produce the same result.
- Data hashes, catalog, configuration and model.
- **Stop:** any look-ahead, non-deterministic result or undocumented manual
  adjustment.

### G8. Budget

- ≤40 hours of work.
- **≤500 EUR of data.**
- First checkpoint: liquidations only, 4-6 h.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  passes G4-F.

---

## 7. Decision matrix

| G4-F (10M frequency) | G6-E (25M economy) | Decision |
|---|---|---|
| PASS | PASS | **GO**, subject to G0-G3, G5, G7 and G8 |
| PASS | FAIL | **STOP**: there is frequency, but the large waterfall does not pay |
| PASS | NOT EVALUABLE (<10 events or <20 fills) | **NO GO**: cannot conclude; not promoted |
| FAIL | PASS | **STOP**: few events are not compensated by a few 25 M |
| FAIL | FAIL / NOT EVALUABLE | **STOP** |

Matrix rules:

1. **There is no compensation.** A pass in G4-F does not cover a miss in G6-E; a pass in
   G6-E does not cover a miss in G4-F.
2. **There is no threshold reduction after viewing the count.** If there are not 10 events of
   25 M, the threshold is not lowered to 20 M to get there; NO GO is declared.
3. **There is no CONDITIONAL GO.** Each gate passes or not; the matrix only returns GO
   when G4-F and G6-E pass. There is no partial pass for 5-9 events or for
   capacity, fills or concentration.
4. **Window enlargement** is only declared before looking at the 25M results;
   if it is decided later, it is look-ahead and the family is archived. An
   expanded window does not lower the minimums: if there are still <10 events or <20
   fills, it is NO GO.

---

## 8. How to measure and artifacts

- The event catalog has two flags: `cluster_10m` and `event_25m`.
  `event_25m` is a subset, never a new cluster.
- Counts are published separately: how many 10M clusters and how many 25 M
  events, with their dates, directions and notionals.
- The 12 month window is mandatory for G6-E. The 30-day checkpoint only
  gives a preliminary count; it cannot close G6-E.
- The source bake-off and G2 still apply. If the primary source is missing
  liquidations in 25M events, G6-E is **NOT EVALUABLE**, not a pass.
- L2 is not purchased before G4-F passes. L2 is not bought to "find"
  25M events: detection uses liquidations only.
- The probe remains at 3,125 USD. The 25M is notional of the event, not the size of the
  order.
- No P&L, no paper, no live and no holdout.

Planned artifacts (none is generated by this charter):

- `data/h12/audit/manifest.json` — sources, hashes, coverage and schema.
- `data/h12/audit/event_catalog.parquet` — events, clusters and controls.
- `data/h12/audit/book_quality.json` — gaps, crosses, depth and latency.
- `data/h12/audit/fill_model.json` — probe, queue, fills, calibration and markout.
- `data/h12/audit/capacity.json` — depth, volume and cost.
- `docs/AUDIT-H12-RESULTADO.md` — one page memo with **STOP / NO GO / GO**
  and the evidence by gate.

---

## 9. The 25M event in this version

The Binance ETH event 2026-07-15 12:53 UTC is an **observation from the
pre-flight**, not a charter anchor:

- 26,78 M raw; **21,61-25,41 M** after the bias adjustment.
- Without confirmation, the 30-day sample count is **indeterminate between
  0 and 1**. It is only 0 if the daily ETH correction is applied (0.807 → 21.61M);
  with the total ratio (0.855 → 22.90 M) or the window ratio (0.949 → 25.41 M)
  it remains 1.
- **Not used as a calibration anchor** or to set the 12-month frequency
  prior. The 1/30 day rate is a sensitivity, not a promise.
- Before citing it as an anchor, a third independent source for
  2026-07-15 is needed. Free Tardis only covers the first day of each month and is not valid for
  that day.
- In the 12-month window, the count **does not inherit** the 0-1 from the pre-flight: it
  uses the primary source notional and G2 quality. The correction for
  collector bias is reported as sensitivity, not as an official value.
- If the primary source does not cover the event or does not pass G2, it is not counted and is not
  used to calibrate. If the 12-month count falls below 10 events,
  G6-E is NOT EVALUABLE → NO GO; it is not filled in with this observation.

---

## 10. Freeze, seal and change control

**Frozen on 2026-11-29.** This is version 2.0. The v1.0
(`docs/AUDIT-H12-DATOS.md`) **is not edited** and remains as the frozen historical
version. Any change to definitions, thresholds, probe, gates or
budget creates a **v2.1 or v3.0** with a new hash.

**Hashes of the cited artifacts:**

| Artifact | SHA-256 |
|---|---|
| `docs/H12-CHECKS-GRATIS.md` (pre-flight) | `1ce5ed739d9c448f79b0a2098824d2640d501247cd47d9364c58f8c39dc49b35` |
| `scripts/h12_free_checks.py` | `b17c66c5c25d73ab3661df0b78d26d4585aa9b33214b56c58efd8c388b0ef256` |
| `data/h12/audit/liquidations_full_20260807.csv` | `c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8` |
| `docs/AUDIT-H12-DATOS.md` (v1.0) | `bfc54b073d347b7f85abc96bf1dd2b8c8aa68a44ebb9ad0ec9bfe174e80edb20` |

**Stamp of this file:** the SHA-256 of `docs/AUDIT-H12-DATOS-v2.md` is calculated
after writing and published in the freeze commit and in the execution
report, as with v1.0. It is not inserted into the body so as not to invalidate the
seal.

**Change control:**

- A threshold is not changed after viewing the event count, book or
  markout. If a gate turns out to be impossible, **NO GO** is declared; it is not relaxed.
- If an error is detected after starting the download, the audit stops and
  the amendment is written before continuing. Data already seen is not used to
  choose the new rule.
- The pre-flight and the script mentioned are frozen by their hashes. If they are
  rerun and change, the charter does not change: the new output is reported as a
  separate analysis.

---

## 11. What this charter does not do

- It does not download or purchase data. Execution requires separate authorization.
- It does not use L2, does not calculate P&L, PF, DSR or PBO.
- It does not use the 2026-12-01/2027-05-31 holdout.
- It does not pre-register H12, does not assign a trial number and does not modify
  `docs/TRIALS.md`.
- It does not choose entry, exit, stop, size or schedule of a strategy.
- It does not convert a GO from the audit into a pre-registration: that would be a
  separate, later document.
- It does not replace rule 10: when H12 is pre-registered, it must declare its gross
  minimum per position and pass it before any backtest.
- It does not authorize capital, paper or live.

---

## 12. References

- `docs/AUDIT-H12-DATOS.md` — frozen v1.0 charter; not edited.
- `docs/H12-CHECKS-GRATIS.md` — 2026-11-29 pre-flight; venue parity,
  25 M adjusted and 10/20 gates.
- `scripts/h12_free_checks.py` — reproducible pre-flight script.
- `docs/H12-ESTUDIO-REVERSION.md` — 5 clusters at 10 M, 1 at 25 M; descriptive
  reversal.
- `docs/H12-CROSSCHECK-TARDIS.md` — collector cross-check; 10M yes, 25M no
  on the tricky day.
- `docs/PLAN-2027.md` — rule 10 and budget.
- `docs/TRIALS.md` — trial registry; not modified.
