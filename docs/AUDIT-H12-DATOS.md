# Data audit charter — H12

**Version:** 1.0
**Date:** 2026-11-29
**Status:** **FROZEN before downloading a single H12 data.**
**Family:** H12 — passive liquidity in forced liquidation cascades.
**Essay:** none. This document does not assign a test number or modify
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31 sealed. This audit does not use it, does not look at it and
does not download it.

---

## 0. What this charter decides, and what it doesn't

Decide **whether the available data allow you to measure H12 without inventing the book, the
liquidations or the fills**. It does not decide whether H12 wins.

It is not a pre-registration. It does not contain entry/exit rules for a strategy,
it does not calculate P&L, PF, DSR or PBO, does not run paper or live and does not put up capital.

A **GO** verdict only authorizes writing a separate pre-registration. That
pre-registration, if written, will freeze the strategy, evaluation window,
the gates and the test number. None of that is done here.

**This document does not initiate any downloads.** Running the audit requires
a separate authorization and starts at the cheap settlement checkpoint
(§8).

---

## 1. Hypotheses that are audited

Forced liquidation cascades generate a large aggressive flow and little
elastic liquidity. A passive limit order, placed on the opposite side of that flow
before or during the waterfall, can be filled at a better price than the mid
later and capture part of the impact and reversal. The payer is the
liquidated trader and the settlement engine; the edge is not predicting the cascade, it is
providing liquidity.

The audit checks four preconditions:

1. Settlements can be identified with timestamp, side, price and size.
2. The L2 book can be rebuilt in the event window.
3. A conservative fill model produces verifiable fills, not imaginary ones.
4. There are enough independent episodes, capacity and regime so that a
   future pre-registration does not repeat H2/H8.

If any of the four fails, H12 is not pre-registered.

---

## 2. Scope, venue and sources

### 2.1 Minimal universe

- **One venue:** Bybit USDT perpetual (linear).
- **Two symbols:** `BTCUSDT` and `ETHUSDT`.
- **No alts in this audit.** If the mechanism only exists in alts, it is another
  audit, with another budget and another charter. No symbols are added after
  seeing that events are missing.

### 2.2 Window

The actual intersection between L2 coverage, trade coverage and
settlements, with these limits:

- **Minimum:** 12 continuous months.
- **Maximum:** 2023-04-05/2026-10-31.
- **Prohibited:** any data since 2026-12-01. The H11 holdout is not used
  either as a warm-up or as a control.

If the chosen provider only covers 2025-06 onwards, it is accepted, but the
report must declare it and the regime gate (§6, G4) continues to apply.

### 2.3 Primary source

A single primary source for L2, trades and settlements, with:

- exchange and reception timestamps;
- sequence numbers in the book;
- settlements with timestamp, side, price and size;
- documented schema, checksums and license/ToS;
- verifiable coverage by day and symbol.

Current candidates, to be verified during execution:

| Source | Potential use | Limit |
|---|---|---|
| Tardis.dev | L2, Bybit trades and settlements; L2 top-500 since 2023-04-05; settlements since 2020-12-18 | Paid subscription; check plan and window |
| CryptoStruct | Bybit L2, trades and liquidations; liquidations since 2025-06; €1/instrument-day | Short coverage; verify quality |
| Native Bybit | L2/public file trades | Does not guarantee complete settlement history |
| CoinGlass | Liquidation Aggregates | **Contrast only**; 4 hours is not enough to time a waterfall |

**Source bake-off required:** compare at least two candidates within 5 days of
events on schema, timestamps, sequence gaps, liquidation recall and
cost. **One** primary source is chosen; the others only contrast. Timestamps from different vendors are not mixed without documented alignment.

---

## 3. Frozen definition of waterfall

### 3.1 Terms

- **t0:** first minute in which the trigger is crossed.
- **Settlement record:** Source row with timestamp, symbol, side
  (settled position), price and size/notional.
- **Forced flow:** if longs are liquidated, the flow is selling; if shorts are liquidated,
  the flow is buying.
- **Passive side:** the opposite of forced flow. With long liquidations, the
  passive side is buying; with short liquidations, it is selling.
- **Depth at 10 bp:** for passive purchase, sum of bids from the best bid
  up to 10 bp below mid; for passive sales, sum of asks from the best
  ask up to 10 bp above the mid. It is measured in USD and in t0.
- **Raw cluster:** event with a minimum separation of 30 minutes from the
  previous one. Two symbols that fall within 30 minutes form **one time
  cluster**, not two independent observations.
- **Effective cluster:** collapse the raw clusters of the same calendar
  week and the same settlement address into one. It is the conservative
  unit for the sample gate.

### 3.2 Primary trigger

An event exists when, at t0:

1. The notional settled at the **last minute** is **≥ 5 M USD**.
2. The notional settled in the **last 5 minutes** is
   **≥ max(10 M USD, 0.5 × depth at 10 bp at t0)**.
3. There are **≥ 5 settlement records** in the 5-minute window.

The event ends after **15 minutes without a record ≥ 1M USD**. The 5-minute
window and the calm closing are cataloging rules; they are not used to
decide the fill, which can only use information available at t0.

### 3.3 Two-stage selection

**Stage A — liquidations only (cheap):**

- Candidates with 1 min ≥ 5 M and 5 min ≥ 10 M.
- At least 5 records.
- De-duplication for 30 minutes.
- This stage does not use a book or subsequent price.

**Stage B — with L2 (after downloading windows):**

- Apply the depth filter `5 min ≥ 0.5 × depth at 10 bp`.
- The final catalog is that of stage B.
- The catalog freezes **before** looking at the rollback or markout.

If stage A yields less than 30 clusters, the audit stops before purchasing L2.
If stage B leaves less than 30 clusters, it stops after L2. The threshold is not lowered
to reach 30.

### 3.4 Declared sensitivity, not a rescue

Counts and quality are reported for:

| Parameter | Primary | Sensitivity |
|---|---:|---|
| 1-minute trigger | 5 M USD | 2.5 / 5 / 10 M |
| 5-minute floor | 10 M USD | 10 / 25 / 50 M |
| Depth ratio | 0.5× | 0.25 / 0.5 / 1.0× |
| Separation between events | 30 min | 15 / 30 / 60 min |
| Confirmation bin | 5 min | 1 / 5 / 15 min |

Sensitivity is published to understand the regime, **not to choose later
the threshold that gives more events or better markout**. The primary one is the one in the table and
it is frozen with this charter.

---

## 4. Fill probe

The probe is a measuring instrument, not a strategy. One rule for
all events, without parameter search.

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
- Without re-quoting, without chasing the price, without increasing size, without changing the
  offset after seeing the result.

With 50 clusters and 4 orders per event there are 200 potential orders. With a
50% fill rate it reaches 100 fills; with 30%, only 60. The fills gate
(§6, G5) requires **≥100 conservative fills**, not an isolated percentage.

### 4.2 Conservative model

- **Queue:** our order trails all the visible size at its level at t0.
- **Consumption:** a trade only consumes queue if it is executed at our price or worse.
- **No imaginary fills:** no fill is assumed for cancellations, hidden
  liquidity, iceberg orders or queue priority.
- **Partials:** proportional to the volume consumed by the queue; partial fills are allowed,
  but the capacity gate requires at least one full fill per
  event at the 25th percentile.
- **Latency:** the order arrives with the p95 latency measured in the audit or, if it
  cannot be measured, 500 ms. It does not fill before it arrives.
- **Fees:** maker fee of the published level; exit to taker or passive at 60 s.
- **Price:** the fill is executed at our limit, never at a better price.

### 4.3 Calibration

If there is a sample of real fills from a later pilot:

- ≥100 fills for calibration.
- Fill rate error ≤10 pp.
- Median absolute price error ≤1 tick; p95 ≤2 ticks.
- Size error ≤20%; zero overfills.
- Adverse markout p95 at 1/5/30 min ≤1 R.

If no such sample exists, the model is declared **uncalibrated**. An uncalibrated
model can serve for a pre-registration with a conservative lower bound, but
**does not authorize capital promotion**. Pre-registration must include an explicit
calibration plan.

### 4.4 Published metrics

- Fill rate by offset and by size.
- Queue visible ahead and time until fill.
- Notional filled per event (p25, median, p75).
- Sensitivity to latency ×2 and queue ×2.
- Markout at 1/5/30 min.
- Fills per cluster and total fills.

---

## 5. Capacity, cost and risk

### 5.1 Capacity

Capacity is not measured with the $3,125 probe: it is estimated with depth
and the aggressive volume of the event.

- **Expected lab gross:** 25,000 USD.
- **Depth at 10 bp:** p25 ≥ 2× the expected gross (50,000 USD); median
  ≥ 5× (125,000 USD).
- **Aggressor volume of the event:** p25 ≥ 1× the expected gross (25,000 USD).
- **Concentration:** each probe order ≤5% of the visible size of its level
  at t0.
- If H12 is to scale above $25,000, the gate is recalculated to AUM
  target: 10× at the 25th percentile, not 2×.

A conditional laboratory GO can accept p25 ≥1× and median ≥3×, but
it is limited to 25,000 USD and does not authorize scaling.

### 5.2 Cost

- All-in cost = maker fee + exit fee + funding + slippage.
- Must be **≤25% of median absolute movement at 5 minutes** during the
  events.
- AND **≤0.25 R per transaction** (R = 250 USD).
- If the cost eats up the typical movement, there is no strategy to audit.

### 5.3 Risk

- Adverse markout p95 ≤1 R at 1/5/30 min.
- Margin and leverage compatible with not self-liquidating during the event.
- If the adverse scenario p95 exceeds 1 R, it is reduced in size or stopped.

---

## 6. Gates

Each gate is **pass/fail**. No compensation between gates: a hard failure
stops the audit.

### G0. Scope

- One venue, two symbols, declared window, no holdout, no paper/live.
- Charter frozen before first download.
- **Stop:** another universe is used, a symbol is added after viewing events or
  the holdout is touched.

### G1. Origin and integrity

- Manifest with source, license/ToS, date, SHA-256, schema and time zone.
- 100% of files verified by hash.
- Duplicates of `(timestamp, sequence)` < 0.01%.
- ≥95% of days present.
- No gap >5 minutes within an event window.
- **Stop:** undocumented transformations, source without checksums, gaps >5%
  or mixing of sources without alignment.

### G2. Liquidations

- Primary source with timestamp, side, price and size; not just daily aggregates.
- Independent contrast in ≥30 days:
  - event recall ≥90%;
  - captured notional ≥80%;
  - median timestamp offset ≤1 s and p95 ≤5 s;
  - side/price/size present in ≥99% of records.
- Linkage with trades: in ≥80% of events, the settled notional falls between
  0.5× and 2× the aggressor volume on the same side in the window.
- Side mapping checked by hand on 10 events: zero errors.
- **Stop:** there are only 4 h aggregates, recall <80%, missing side/size or linkage
  <50 %.

### G3. Book

- ≥99% of event windows are reconstructed without sequence gaps.
- ≤0.01% of crossed updates after 100 ms of grace.
- ≥95% of windows have non-zero depth at 10 bp.
- Size of the best bid/ask present in 100% of the snapshots.
- Median update interval ≤100 ms; p99 ≤1 s.
- Deterministic reconstruction from snapshot + deltas; mandatory resnapshot
  if there is a gap.
- **Stop:** >1% of windows with gaps, >0.1% of crossed books or missing
  visible queue at the best level.

### G4. Sample and independence

- ≥50 raw clusters and ≥30 effective clusters.
- ≥10 clusters per year; ≥3 different quarters.
- Both directions: ≥25% of long liquidation events and ≥25% of short ones.
- Top-5 clusters ≤50% of the total notional for GO; >50% forces GO
  CONDITIONAL with additional window.
- ≥200 potential orders (4 per event); the real fills are counted in G5.
- 20 control windows without an event.
- **Stop:** <30 raw clusters, <30 effective, or all events in a
quarter or a single address.
- **Conditional:** 30-49 raw clusters, or top-5 >50% of notional; pre-registration
  is allowed only with a longer window or grouped symbols and a power
  calculation.

### G5. Fill model

- Documented, deterministic and conservative model (§4.2).
- **≥100 conservative fills** in the audit sample.
- p25 of the notional filled per event ≥1× the order size (3,125 USD).
- Published offset fill curve; the best offset is not chosen afterwards.
- Sensitivity: latency ×2 and tail ×2 do not lower the fill rate more than 10 pp.
- Calibration: if there are real fills, the errors of §4.3; if not, declare it
  uncalibrated and the pre-registration must include a calibration plan.
- **Stop:** <100 conservative fills, p25 of notional fill <1× the order,
  fill rate <10% at all offsets, or the model only works with a perfect
  queue.

### G6. Capacity, cost and risk

- Capacity: p25 depth at 10 bp ≥2× gross and median ≥5×; p25 aggressor volume
  ≥1× gross.
- Concentration: order ≤5% of the level.
- All-in cost ≤25% of the median move at 5 min and ≤0.25 R per operation.
- Adverse markout p95 ≤1 R.
- **Conditional:** capacity p25 1-2× gross or median 3-5×; lab only at
  25,000 USD, without scaling.
- **Stop:** p25 capacity <1× gross, cost ≥ typical movement, or risk of
  self-liquidation.

### G7. Leak and reproducibility

- Event detection uses only data up to t0; the fill uses the book at the
  arrival of the order.
- Poisoned Future Proof: Shifting subsequent data +1s does not change the
  catalog or fill decisions.
- Two executions produce the same result.
- Data hashes, catalog, configuration and model.
- **Stop:** any look-ahead, non-deterministic result or undocumented manual
  adjustment.

### G8. Budget

- ≤40 hours of work.
- ≤250 EUR data.
- First checkpoint: liquidations only, 4-6 h.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  gives at least 30 clusters.

---

## 7. Stop/go rule

| Decision | Condition |
|---|---|
| **STOP** | Any hard gate G0-G3, G5-G8 fails; there are <30 raw or <30 effective clusters; there are only 4-h aggregates; look-ahead appeared; or the budget is exhausted. H12 is filed as “not auditable with current data” and **is not pre-registered**. |
| **CONDITIONAL GO** | All hard gates pass, but there are 30-49 raw clusters, 100-199 fills, p25 capacity 1-2× (lab only), top-5 >50% of notional or the model is not calibrated. It is allowed to write the pre-registration only with a longer window or grouped symbols, power calculation that guarantees ≥100 fills and the frozen conservative model. The event threshold is not lowered. |
| **GO** | ≥50 raw and ≥30 effective clusters, ≥200 potential orders, ≥100 conservative fills (≈50% of the 200 orders), sensitivity ≤10 pp, p25 capacity ≥2× and median ≥5×, cost ≤25% of typical movement, zero leaks. Then it is authorized to write the H12 pre-registration. |

**GO is not the pre-registration.** The pre-registration would be a separate document and
would freeze strategy, evaluation window, gates and trial number. This
charter does not touch `TRIALS.md` or the DSR denominator.

---

## 8. Budget and artifacts

### 8.1 Budget

| Block | Hours | Comment |
|---|---:|---|
| Source bake-off and manifest | 3-4 | 5 days of event, two candidates |
| Liquidation checkpoint (stage A) | 4-5 | Liquidations history only |
| Catalog of events | 5-7 | Deduplication, clusters, controls |
| L2/trades download and quality | 7-9 | Event windows only + 20 controls |
| Fills and calibration model | 8-10 | Fixed probe, tail, markout |
| Capacity, cost and memo | 4-5 | Gates and decision |
| **Total** | **≤40** | **≤250 EUR data** |

The full L2 history is not downloaded. Windows of −10/+60
minutes around each event are downloaded, plus 20 70-minute controls. If the provider
only sells per instrument-day, the budget is calculated for different days, not
per window.

### 8.2 Planned artifacts

- `data/h12/audit/manifest.json` — sources, hashes, coverage and schema.
- `data/h12/audit/event_catalog.parquet` — events, clusters and controls.
- `data/h12/audit/book_quality.json` — gaps, crosses, depth and latency.
- `data/h12/audit/fill_model.json` — probe, queue, fills, calibration and markout.
- `data/h12/audit/capacity.json` — depth, volume and cost.
- `docs/AUDIT-H12-RESULTADO.md` — one page memo with STOP/GO CONDITIONAL
  /GO and the evidence by gate.

None of these artifacts are produced in this charter. Execution starts only
with separate authorization.

---

## 9. Change control and seal

- **v1.0 — 2026-11-29.** Version frozen before first download.
- The SHA-256 of this file is published in the commit and in the execution
  report. It is the seal of the version.
- Any change to definitions, thresholds, probe, gates or budget creates
  a **v2.0** with a new hash. v1.0 is not edited.
- A threshold is not changed after viewing the event count, book, or
  markout. If a gate turns out to be impossible, **NO GO** is declared; it is not relaxed.
- If an error is detected after starting the download, the audit is stopped and
  the amendment is written before continuing. The data already seen is not used to
  choose the new rule.

---

## 10. What this charter does not do

- Does not download data.
- It does not run a backtest or calculate P&L, PF, DSR or PBO.
- It does not choose entry, exit, stop, size or schedule of a strategy.
- Does not use the holdout 2026-12-01/2027-05-31.
- It does not run paper or live.
- It does not pre-register H12 or assign it a trial number.
- It does not replace rule 10: when H12 is pre-registered, it must declare its gross
  minimum per position and pass it before any backtest.
