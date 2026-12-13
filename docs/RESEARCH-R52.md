# Research for round 52

Date: 2026-12-13. Public sources only. Pares stays paper-only.

## 1. One timeline for in-sample and out-of-sample spans

Source: <https://www.backtestlabs.com/docs/charts/walk-forward> and
<https://traderoid.io/docs/components/wfa/folds>.

Both walk-forward tools draw the training span and the test span on one shared
date axis. Backtest Labs calls it a window timeline: one row per cycle, the
muted span is in-sample, the following span is out-of-sample, and the colour
says whether the test window made money. Traderoid adds that a fold table alone
hides where each test window sits in time.

Pares already saves `is_start`, `is_end`, `oos_start` and `oos_end` for every
window. The new panel draws those saved dates. A window without a complete or
ordered date pair stays out of the drawing and is counted in the note. The
timeline does not invent a date and does not change a strategy.

## 2. Drawdown of the stitched out-of-sample result

Source: <https://help.tradestation.com/10_00/eng/tswfo/topics/about_wfo.htm> and
<https://multiwalk.net/knowledge-base/report-viewer-detail-panels>.

A walk-forward report chains the out-of-sample results in window order. The
combined curve answers a different question from one window: how deep did the
sequence fall before it recovered? TradeStation describes the combined
in-sample and out-of-sample equity, and MultiWalk draws the walk-forward
equity over the tested period. A total without a drawdown can hide a sequence
that gives back most of its gain.

Pares now reads the saved net of each window, stitches the sequence from zero
and reports the largest peak-to-trough drop and the window where it happened.
This is a display of saved fields, not a new backtest.

## 3. A text summary beside the chart

Source: <https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-charts>
and <https://designsystem.digital.gov/components/data-visualizations>.

The UK Analysis Function says every chart needs a text alternative that serves
the same purpose, as a table, a description or both. USWDS asks for a
screen-reader data table and a plain-text summary of the trend, because a table
alone does not give the message. WCAG 2.2 success criterion 1.1.1 is the base
rule: <https://www.w3.org/WAI/WCAG22/Understanding/non-text-content>.

The walk-forward chart now has a short text summary with the window count, the
OOS net at 1x and 5x cost, the positive-window count and the drawdown. The chart
points to it with `aria-describedby`. The saved-window table remains the full
data table, and the timeline rows carry dates and net values in their labels.

## Result

The three ideas use only saved walk-forward fields. They add no network path,
no real order path and no synthetic price. The data stays in paper mode.
