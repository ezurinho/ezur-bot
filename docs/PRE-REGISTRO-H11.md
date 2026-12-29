# Pre-registration H11 — end of panel with fixed position size

**Date:** 2026-11-27
**Status:** frozen before downloading a single day after 2026-10-31 and
before measuring anything. No simulator has been run for this family.
**Trial:** **54**. The laboratory count goes from 53 to 54 as soon as it is
family is measured; see `docs/TRIALS.md`.

## Hypothesis

The funding premium is not in the quintile of the panel but at its end. With
four positions per side on the filtered eligibles, the dispersion between
tails is large enough to pay R0.05 per transaction with the fixed notional
of H5 ($3,125), and the result does not depend on five trades.

## Where does it come from, and what cannot be concluded

Exit the re-measurement of H5 on the H10 panel
(`docs/MEDICION-H5-PANEL-H10.md` §5): with k = 4 on the filtered panel, the
configuration passed PF (1.2409), expectancy (0.1331 R) and cost, and the top-5 added
(+2,077) — but missed the top-5 **in each year separately** (−2,463 in 2025,
−9,237 in 2026).

That window (2025-01/2026-10) is spent and the configuration was chosen **after**
seeing the quintile fail. Nothing there confirms this hypothesis: it is a family
new with its own trial, not a resurrection of H5. The only thing that contributes
measurement above is the size of the effect that needs to be beaten and the failure
mode that must be monitored.

## What is inherited and what changes

| Element | H5 / H10 | H11 |
|---|---|---|
| Universe | frozen H10 panel, without the 20 majors | **same** |
| Signal | funding average 7 d, z-score 90 d | **same** |
| Portfolio | dollar-neutral, long tail and short tail | **same** |
| Exposure | 25,000 USD gross | **same** |
| Rebalancing | Monday at UTC close, persistent position | **same** |
| Funding | accrues from t+1; the short cashes in the positive | **same** |
| R | 250 USD (1% of capital) | **same** |
| Size per side | `k = round(n/5)`, notional = gross / (2k) | **fixed k = 4, fixed notional = 3,125 USD** |
| Cost | 6 bp (H5) / 10 bp (H10) | **10 bp per position and side** |

Two changes, and only two: the position size stops being diluted with the
breadth of the panel, and the cost remains at the 10 bp that H10 had already declared
for illiquid names. The measurement that motivated the family used 6 bp; at 10 bp
expectancy for that same window was 0.1328 R (`docs/MEDICION-COSTE.md`), so
the bar is not being lowered.

## Exact rules

| Field | Rule |
|---|---|
| Universe | frozen H10 panel (887 symbols, point in time, with delistings), excluding the 20 majors |
| Eligibility | ≥ 90 days of funding and candles; 30-day ADV ≥ $5M (median, shifted one day); non-zero price on the day of execution |
| Minimum operable | 20 eligible; with fewer it does not trade and the previous portfolio is maintained |
| Signal | 7-day daily funding mean, standardized against its 90-day mean and deviation; ≥ 80% non-null days in the window of 7 |
| Portfolio | long the 4 lowest signals, short the 4 highest, **fixed notional of $3,125 per position** |
| Exposure | 25,000 USD gross (12,500 / 12,500), dollar-neutral; no leverage |
| Rebalancing | Monday at UTC close with Sunday signal; the position is maintained as long as it remains in the portfolio |
| Delisted | They close at the last available close and pay an exit cost; it is not extrapolated |
| Costs | 10 bp per position per side: 20 bp round trip = $6.25; 3.125 USD per trade = **0.0125 R** |
| Capital | 25,000 USD |
| R | 250 USD per trade (one episode is two trades) |

The fixed size is the hypothesis, not a detail: with 4 positions per side of 3,125
USD the R0.05 per trade gate is achievable; with the diluted notional of
the quintile (1,389 USD) it was not even with a perfect signal (§4 of the document of the
re-measurement).

## Prior economic screening (rule 10), without strategy

Before writing the simulator, it is verified that the opportunity exists in the
magnitude that the gate requires. On the panel and **only with funding**: in windows
7-day non-overlapping, mean of the lower tail (4 per side, 9%) minus
the higher tail, with the same eligibility as the portfolio. Median, p25 and
proportion of windows exceeding the threshold. **The criterion is the median.**

Threshold: **≥ 120 bp per episode**, which is `0.1 R + 2 × round-trip cost`
(25 USD + 12.5 USD = 37.5 USD on 3,125).

If the median is not reached, **H11 is archived without running the simulator**. The threshold
is not lowered, the decile "because the tail of 4 did not work" is not tested and the
holding period is not extended to make up the annualized amount.

This screening uses already spent data and therefore does not validate anything: it only checks a
economic precondition before spending the good window.

## Power gate

`python scripts/power_gate.py --edge-bp 106 --available 100` with dispersion
of screening as sigma:

- estimated opportunity sigma: **81.3 bp** (311 screening windows
2020-2026; it is an upper bound, a hedged position has less variance).
- With the effect measured in the spent window (106 bp, optimistic): **6.7
episodes**.
- With the mandatory floor of 40 bp per episode: **47 episodes**.
- The window gives about 640 trades (≈ 320 episodes at 12.3 ops/week).

Verdict: **PASS** with a margin in both scenarios. The 100-trade gate
is met in ~8 weeks; the one-year window gives six times that
allows us to require the top-5 per block.

## Windows

| Block | Period | Use |
|---|---|---|
| Reserved | 2026-11-01 / 2027-05-31 | **not used**: overlaps the holdout since 2026-12-01 and November alone is not enough |
| Evaluation | 2027-06-01 / 2028-05-31 | single read on close |
| Holdout | 2026-12-01 / 2027-05-31 | sealed; not touched even for screening |

Single reading at end of window: **no early stop and no
extension**. If as of 2028-05-31 there are fewer than 100 trades, it is archived for
insufficient sample. The engine must reject any date within the holdout;
if it does not, it does not run.

## Hard gates

| Criterion | Threshold |
|---|---:|
| Window trades | ≥ 100 |
| PF | > 1.10 |
| Expectancy per trade | > 0.05 R |
| Weighted cost | < 0.25 R |
| P&L without top-5, aggregate | > 0 |
| P&L without top-5, in each natural block (2027 and 2028) | > 0 |
| Stress 2× (20 bp per side) | PF > 1.00 |
| DSR with **54 trials** | ≥ 0.95 |
| Random entries (1,000 permutations) | p < 0.05 |
| PBO | not applicable: single setting, no selection to overfit |

PBO is not calculated because there is no set of configurations to choose from;
the multiplicity control is the DSR with the denominator of 54 trials. It
is declared here so that no one misses it later as if it had been forgotten.

## Mandatory diagnosis: price versus funding

The price P&L, funding and costs are published separately. If the net
positive depends on the funding but the relative price loses more than the
funding pays, the family is not accepted as carry even if the PF comes out high. It is the
same diagnosis that knocked down H5 and the one that separated the result from the queue of 4 in
2026 (funding +24,729, price −14,849).

## What would kill it

- The economic screening does not reach the median of 120 bp.
- Negative Top-5 in the aggregate or in any of the two natural blocks.
- Expectancy ≤ 0.05 R, PF ≤ 1.10 or cost ≥ 0.25 R.
- That the positive net is sustained in less than five operations.
- That the relative price eats up the funding and the net only survives for
  a few weeks of funding.

Any of them archives the family without a second reading and without changing k, cost
or holding period.

## What stays frozen

Rules, screening threshold, window, gates and test number. The code must
accept the cost per side as a parameter (today `scripts/validate_h5_engine.py` does
is fixed at 6 bp) and validated against the H5 control before measuring. The panel
is rebuilt with the same files and its SHA-256 is published before the
first execution. Any change to the above invalidates this pre-registration and
adds a new trial.

## Planned artifacts

- Simulator: `scripts/h11_tail_panel.py` (or the validated engine with cost
  parameterized).
- Panel freezing: `data/h11/freeze.json` with hashes and coverage.
- Cribado: `data/h11/screen.json`.
- Result and closing: `docs/ARCHIVO-H11.md`.
