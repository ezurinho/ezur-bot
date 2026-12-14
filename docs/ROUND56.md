# Research for round 56

Date: 2026-12-14. Sources read before the code changed.

## 1. Name the strategy that has evidence

Source: <https://supabase.com/design-system/docs/ui-patterns/empty-states>

An empty or partial list must say what is absent and what to do next. A
registry with many runs can still have no clear run for one strategy. That is
a result about the evidence, not an empty table.

Source: <https://design-system.agriculture.gov.au/patterns/loading-error-empty-states>

The loading, empty and error states must differ. A card must not say "ready"
when the data did not arrive.

Decision: add a flat **Strategy readiness** card to Overview. It groups saved
runs by strategy and counts the clear, blind and fail runs. A strategy is
ready only when one of its runs clears every gate.

## 2. Keep numbers scannable

Source: <https://data.europa.eu/apps/data-visualisation-guide/table-design-scannability>

Text stays left aligned and numbers stay right aligned. Digits use tabular
numerals, so a column does not move.

Source: <https://www.w3.org/WAI/WCAG21/Understanding/status-messages.html>

A status change that does not take focus must reach assistive technology. The
new card uses text states, a caption and header cells, not colour alone.

Decision: the card uses a large lead count, right-aligned tabular numbers and
a text table with the same counts.

## 3. One next step, not a second dashboard

Source: <https://www.nngroup.com/articles/empty-state-interface-design>

A new screen should say what will appear there and what the user can do next.
The setup check already names one action.

Decision: add a **Strategy readiness** row to **Check my setup**. When no
strategy has a clear run, the next step says to keep the registry as raw
evidence. No new endpoint and no order path.

## Ideas not built

- A per-strategy gate heat map. The Gate coverage card already holds the gate
  counts for the whole registry.
- An evidence age badge. It needs a clock and a stale rule that this round did
  not test.

## What this round did not test

- No new market backtest ran. The card reads saved runs.
- The Windows `.exe` was not started on this Linux machine. The release
  workflow builds it and runs the smoke checks on `windows-latest`.
