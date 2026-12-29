# Pre-registration — funding signal diagnosis

**Date:** 2026-11-27.
**Status:** frozen and committed **before** any CI was calculated.
**What it is:** the step that the laboratory skipped in the ten families. Before
build a portfolio, check if the signal predicts what the portfolio needs
charge. It does not produce P&L, it does not add trials (`TRIALS.md` is still at 53) and it cannot
promote anything.

## 1. The question

The ten simulators assume that sorting by funding from the last 7 days sorts
the funding for the following week. That is a hypothesis **measurable without a portfolio**:
If the signal does not predict future funding, no construction will fix it, and
if it predicts it but the portfolio loses, the problem is economics, not signal.

## 2. Universes

Three, on the frozen H10 panel and the same weekly grid (Monday):

| Universe | Definition | For what |
|---|---|---|
| **U20** | H5's 20 majors (`data/funding_xs` list) | say what would have been said about H5 |
| **WIDTH** | entire panel with ≥ 90 days of history | the long tail without filter |
| **LEAKED** | WIDTH with ADV ≥ 5 M USD | the real H10 universe |

Window: 2023-01-01 / 2026-10-31, the one on the panel. **Cannot replay
2020-2024 development of H5**, and it is declared: whatever is said about H5 is about 2023-2026.

## 3. Metrics, defined before looking

**Signal** on date `t` (Monday): average of daily funding for the 7 days
prior to `t`, standardized against its 90-day mean and deviation. Identical
to H5 and H10.

**Target** horizon `h` weeks: average of daily funding of the days
`(t, t + 7h]` — the funding that the portfolio would collect if it opened at the close of `t`.

**Rank-IC:** cross-sectional Spearman between signal and target, by week, over the
eligible symbols (≥ 90 days of history, price > 0, and ADV ≥ 5M in FILTERED).

They are published by universe: median, mean, **proportion of weeks with IC > 0** and
the series per year. For `h > 1` the windows overlap and the t of the mean is
inflated: **the criterion is the median and the proportion of positive weeks**, not the
t.

**Decay:** the same IC at `h = 1, 2, 4` weeks.

**Autocorrelation of dispersion:** cross-sectional deviation of the mean funding of
7 days, per week; autocorrelation at lags 1-4. Also published is the
level (cross-sectional median). It measures whether the dispersion regime persists, which is what
makes a cross-sectional carry exploitable.

**Stability by regime:** Median IC by year and by dispersion tertile
(low/medium/high, cuts calculated on the series itself).

## 4. Gates, declared before measuring

| # | Gate | Threshold |
|---|---|---:|
| F1 | Median rank-IC at 1 week | ≥ 0.05 |
| F2 | Weeks with IC > 0 | ≥ 60% |
| F3 | Median rank-IC at 4 weeks | ≥ 0.03 |
| F4 | Years with median IC > 0 | ≥ 3 out of 4 |

They are evaluated by universe. **A universe that does not pass F1 and F2 should not have
reached the simulator**: signal does not order future funding enough
so that the portfolio collects.

## 5. Rule for protocol, stated here

If the diagnosis is confirmed useful, enter `docs/PLAN-2027.md` as **gate
-1**, before economic screening and before writing a simulator: none
family passes to backtest with median rank-IC < 0.05 or less than 60% of weeks
positive in their universe. It is evaluated on the frozen panel, without costs and without
prices.

## 6. What is not done

- No portfolio is constructed nor P&L calculated.
- H5, H10 and their verdicts are not changed.
- The holdout is not touched or new data is downloaded.
- The universe is not chosen after seeing the IC: all three are set above.

## 7. Planned artifacts

- `scripts/signal_diagnostics.py` → `data/signal/diagnostics.json`.
- `docs/MEDICION-SENAL.md`.
