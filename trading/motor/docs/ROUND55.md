# Research for round 55

Date: 2026-12-14. These sources were read before the code changed.

## 1. Count complete evidence, not just failures

Source: <https://supabase.com/design-system/docs/ui-patterns/empty-states>

An empty state must say what is absent and what to do next. A registry with no
run that clears every gate is not an empty table; it is a real result about the
evidence.

Source: <https://design-system.agriculture.gov.au/patterns/loading-error-empty-states>

The loading, empty and error states must be different. A card that says "all
passed" when data did not arrive is worse than a dash.

Decision: add a flat **Paper readiness** card to Overview. It counts saved runs
that clear all twelve gates, runs with a blind gate and runs that fail a gate.
It lists the latest runs by label, strategy and date. A run with any missing
gate is blind, not clear.

## 2. Keep the paper lock visible

Source: <https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html>

A focused control must stay visible under a sticky header. A second sticky bar
would make this harder, so the paper state stays inside the normal flow.

Source: <https://designsystem.maersk.com/components/table>

Tables should use a dash for missing data and keep the header visible. Text is
left aligned and numbers are right aligned.

Decision: add a **Paper only** row to **Check my setup** and name the state in
the card. The card uses a table for the same counts and a text state, not color
alone. The new hero and run list do not use a gradient or a shadow.

## 3. Make the numbers scan

Source: <https://artofstyleframe.com/blog/data-table-design-patterns-dashboards>

Right alignment alone is not enough: digits need tabular numerals so columns do
not move. Missing values must say so; a zero is a claim.

Source: <https://www.w3.org/WAI/tutorials/tables>

A native table with a caption, `th` and `td` keeps the row and column
relationships for assistive technology.

Decision: use `font-variant-numeric: tabular-nums` for the count, facts and
table; right align the counts; use a dash for a missing date. The latest list
is the visible view; the table is the accessible text view.

## Ideas not used

- A score out of 100 for the registry. It would be invented and would hide
  which gate is missing.
- A second sticky strip for paper state. The page already has one sticky context
  bar; a second one would obscure focused rows.
- A run filter on this card. The Runs page already has the full list.
