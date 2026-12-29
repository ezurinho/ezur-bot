# Pre-registration: carry regime monitor (H10)

**Date:** 2026-11-27, written **before** calculating the current status.
**Nature:** observation instrument. **It is not a strategy, it does not open
positions, does not calculate P&L and does not reopen anything on its own.**

## Why does it exist

The window diagnosis left one fact: the carry dispersion was 20-41 bp
per window between 2020 and 2024, 114.82 bp in 2025 and 309.42 bp in 2026. Only the
last year and a half crosses the 240 bp of the H10 geometry. If that regime is
passing, the H10 file is final; if it persists, there is a family to
measure—but you can only measure with a ruler set **before** seeing the year that
meets it.

This monitor is that rule. It is written today, with the data for 2026 already seen — there is no
way to avoid it—and precisely that is why the rule is mechanical and not discretionary:
It does not allow you to choose the threshold, the window or the moment.

## The rule, set now

- **Measurement:** the same as the archived screening, without changes: 7-day windows
  since every Monday, `k = max(2, round(n/5))` capped at 8 per side, signal
  standardized 7 days versus 90, eligibility with 90 days of history and
5M USD median volume.
- **Statistic:** the moving median of the **last 13 dispersion windows**
  captured (pb of notional by position and episode).
- **Threshold:** **240 bp**, the rule 10 bar with k = 8. It is not touched.
- **ACTIVE status:** 13-week moving median is ≥ 240 bp in the last
closed week.
- **Status INACTIVE:** < 240 bp.
- It is also published how many weeks it has been active and the first active Monday of the
series.

## What it allows and what it doesn't

**No**: it does not reopen H10 or authorize capital. **No**: it does not change the archived verdict.

It serves only one purpose: when there is a sample **after the holdout**
(2027-06 onwards), decide if there is a regime that justifies pre-registration
new. This pre-registration, if it arrives, will also have to pass the power gate
and explain the mechanism; the monitor only tells if the market continues paying.

## Hygiene rules

1. The monitor runs on data **up to 2026-11-30**, never within the
holdout (2026-12-01/2027-05-31), which remains sealed.
2. It is executed at most **once a week**, on Mondays, and the result is
committed. It is not re-executed until the state changes.
3. If the status changes, it is noted in `docs/TRIALS.md` as an observation, not as
   trial: does not consume search budget.
4. Change the threshold, 13-week window, or definition of ACTIVE after
watching the series invalidates the monitor and forces pre-registering it again with
another name.
