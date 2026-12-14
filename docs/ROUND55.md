# Research for round 55

Date: 2026-12-14. Public sources only. Pares stays paper-only.

## Sources

- <https://patterns.konigi.com/dashboards/freshness-indicator> says people need
  to know how old the data is before they act on it. Show the last update and
  the period, keep it separate from the page refresh, and mark data stale when
  it passes the expected delay.
- <https://www.turasdesignsystem.nhs.scot/design/data-visualisation/data-dashboards/designing-a-dashboard>
  says to show headline information before detail, group related data, plan
  loading, error, zero and no-data states, and state the reporting period and
  the latest update.
- <https://designsystem.digital.gov/components/table> says to keep data tables
  simple, always use a header row, and use short plain labels. Wide tables need
  a usable narrow layout, not a page that grows wider than the screen.
- <https://www.w3.org/WAI/tutorials/tables> requires real header cells and a
  logical relationship between cells. A table is not a picture.
- <https://service-manual.ons.gov.uk/data-visualisation/guidance/dashboards>
  says the most important insight goes first and a dashboard does not have to
  fit on one screen.

## Three ideas

### 1. Data health band (chosen)

Put four saved-data facts above the charts: quality, latest candle,
walk-forward out-of-sample, and saved screen. Each cell states its value and a
word (`pass`, `stale`, `missing`, `unavailable`), so colour is not the only
signal. Each cell links to the panel that owns the detail. A missing value
stays missing. The band reads the payloads the page already fetches, so it adds
no API request and no trading path.

This follows the freshness guidance and the “headline before detail” rule. It
also gives the reader one first read before the price chart.

### 2. Saved-data change ledger (not built)

A small line under the health band could say what changed since the last visit:
a new screen report, a new walk-forward window, or a quality result that moved
from pass to fail. It would compare the saved inventory timestamps with a
localStorage mark. It reads saved data only. It is not built because it needs a
second state model and the round already adds a first-read band.

### 3. Keyboard panel directory (not built)

A compact “on this page” list could name every panel, mark the panel in view,
and move focus with the arrow keys. It would help a long dashboard without a
mouse. It is not built in this round because the health cells already provide
four direct jumps to the panels that need attention.

## Decisions

- The health band uses the existing `/api/overview`, `/api/walkforward` and
  `/api/screen` payloads. No new endpoint and no extra request.
- The stale rule is three hours for the latest 1 h candle, the same rule the
  topbar status uses. A missing candle is `missing`, not `0`.
- The walk-forward cell names the saved window count and the latest
  out-of-sample day. The screen cell names the shortlist count and the saved
  date. A failed panel says `unavailable` and leaves the other cells alone.
- The band wraps to two columns at 640 px. Every cell is a link with a visible
  `open` word and a real `aria-label`. The page stays flat: solid rules only.
- The new tests use saved fixtures and headless Chrome. They cover ready,
  loading, stale, empty and unavailable states, and a full saved screen at
  360 px with a long pair table. The Windows exe and a live lake stay untested
  here; the Windows workflow builds and smokes the exe.
- Pares stays paper-only. `live_enabled` stays false. No strategy, sizing, cost
  or order route changes.
