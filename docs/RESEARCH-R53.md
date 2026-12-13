# Three dashboard upgrades for round 53

These are the three ideas I checked before changing the dashboard. All three
shipped in 0.1.67. The paper engine is unchanged: every figure comes from saved
closed paper trades.

## 1. Record halves (shipped)

The summary states one total. It does not say whether the result came from the
whole record or from one lucky stretch. A chronological split shows the older
half and the newer half side by side: closes, wins, losses, win rate and net
result. A sign flip between the halves is a warning, not proof of an edge.

The split is by close time, not at random. Market data is ordered: neighbouring
trades are similar, and a random split can put both sides of the same stretch
in both halves.

Sources:

- tick-stream, "Does your strategy work every year? Testing regimes":
  https://tick-stream.xyz/blog/strategy-regime-stability-every-year-test
  (compare both halves; a sign flip is a warning about the window, not the rule)
- tick-stream, "Walk-forward analysis and out-of-sample testing":
  https://tick-stream.xyz/blog/walk-forward-out-of-sample-testing-trading
  (checklist: treat a sign flip between halves as a kill)
- Colloso Trading, "Out-of-sample testing for EAs":
  https://www.collosotrading.com/blog/out-of-sample-testing-ea
  (split by time, not at random)

## 2. Four file checks in Check my setup (shipped)

The page used to read only the browser's saved state. It could not say whether
the dashboard files, the profile or the database were present. The server now
adds four read-only checks: app files, profile file, paper database and data
folder. A missing file, a broken profile, a failed SQLite check or less than
50 MB free is a clear amber line with the path.

`PRAGMA quick_check(1)` stops at the first error, so the manual page does not
scan a large database for no reason. The data-folder check reads free space and
never writes a probe file: the page stays read-only.

Sources:

- SQLite, PRAGMA quick_check:
  https://www.sqlite.org/pragma.html#pragma_quick_check
  (a faster integrity check; stops at the first error)
- Python, `shutil.disk_usage`:
  https://docs.python.org/3/library/shutil.html#shutil.disk_usage
  (free space of the folder the app writes to)

## 3. Remove the last decorative shadows (shipped)

Most panels were already flat. Four leftovers were not: a gauge glow, a pulse
dot glow, a transparent icon filter and an inset shadow on the clock cell with
five trades. The cell keeps its stronger line as an outline, which does not
move the grid. The result stays readable without colour alone.

Sources:

- Government Analysis Function, "Accessible charts: a checklist":
  https://analysisfunction.civilservice.gov.uk/policy-store/charts-a-checklist
  (remove clutter; no shadows; label data directly)
- Mass.gov, "Data visualization accessibility":
  https://accessibility.mass.gov/training/data-vis/index.html
  (provide a table alternative; do not use colour alone)

## Accessibility checks used

- WCAG 2.2 contrast minimum:
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- WCAG 2.2 focus not obscured:
  https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html

## Decision

Ship all three. Record halves is read-only and uses the same trade rows as the
rest of the page. The file checks add no write and no order path. The style
pass changes no number.
