# Three dashboard ideas for round 52

These are the three ideas I checked before changing the dashboard. The first one
is the feature shipped in 0.1.66. The paper engine is unchanged: all figures
come from saved closed paper trades.

## 1. Session clock heatmap (shipped)

The hour view answers "which hour has the best win rate". It does not answer
"which weekday and hour together carry the loss". One average per hour hides a
slot that loses only on Mondays, and one average per weekday hides the hour.

A 7 by 24 grid, one cell per session-clock slot, makes both dimensions visible
at once. Two rules keep the grid honest:

- A cell with no closed trade stays empty. It is not a zero.
- The summary names a best or worst slot only when it has at least five paper
  trades. With fewer, the text says so and names no slot.

A heatmap carries meaning in colour, so the same data is also rendered as a
table for screen readers. The colours use the theme's good and bad tokens at
different strengths, and each cell has a text label.

Sources:

- U.S. Web Design System, Data visualizations:
  https://designsystem.digital.gov/components/data-visualizations
  (lossless representation: provide a tabular form of the underlying data)
- W3C WAI, Complex Images: https://www.w3.org/WAI/tutorials/images/complex
  (charts need a short description and a long text alternative)
- Government Analysis Function, Accessible charts: a checklist:
  https://analysisfunction.civilservice.gov.uk/policy-store/charts-a-checklist
  (declutter, light gridlines, no shadows, labels as text)

## 2. Serve Statistics from the engine cache (shipped)

`GET /api/stats` rebuilt the whole aggregate on every request. The aggregate
runs a 10,000-resample bootstrap for the mean R and regroups every closed trade
six times. The engine already keeps that aggregate in memory and clears it when
a trade closes or the history is reset. The endpoint did not use it.

The change makes the endpoint return a copy of the cached aggregate and then
adds the intraday marks. The cache is invalidated on write, so a new close is
still visible on the next read. The measurement is in `docs/MEDICIONES.md`.

Sources:

- Microsoft Azure Architecture Center, Caching guidance:
  https://learn.microsoft.com/en-us/azure/architecture/best-practices/caching
  (invalidate on write; cache the result of a complicated calculation)
- SciPy, `scipy.stats.bootstrap`:
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html
  (the default is 9,999 resamples: a bootstrap is not free)

## 3. A flat result tape on Start (shipped)

The Start page states the day and the three headline numbers. It does not show
the shape of the last closes. A single row of one mark per measured close shows
streaks and clusters without a new table of numbers.

The tape is hand-built from the trade rows already loaded by the page. Each mark
shows a plus or a minus, so colour is not the only signal. A plain sentence names
the sample, the wins, the losses and the current streak. The tape is a list, and
every mark carries a screen-reader label.

The same pass removes the remaining decorative shadows from the header and the
cards: one hairline, a solid surface and direct labels.

Sources:

- Government Analysis Function, Accessible charts: a checklist:
  https://analysisfunction.civilservice.gov.uk/policy-store/charts-a-checklist
  (remove chart clutter; no shadows or 3D shapes)
- UGA DASH, Data visualizations:
  https://dash.uga.edu/create-accessible-content/data-visualizations
  (label data directly; use more than colour; give equivalent information)
- Elastic UI Framework, Dashboard good practices:
  https://eui.elastic.co/docs/dataviz/dashboard-good-practices
  (most important content at the top, detail increases down the page)

## Accessibility checks used

- WCAG 2.2 contrast minimum:
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- WCAG 2.2 focus not obscured:
  https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html

## Decision

Ship all three. The heatmap is read-only and uses the session clock named on the
page. The cache changes no number. The tape uses the same trade rows as the
recent-closes list. No idea adds an order path or a live account.
