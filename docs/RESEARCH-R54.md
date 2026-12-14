# Research for round 54

Date: 2026-12-14. Public sources only. Pares stays paper-only.

## 1. A dense board needs one clear first read

Source: <https://finweb.agency/blog/fintech-dashboard-design-patterns>.

That guide says a data-dense dashboard works when the first screen has a
headline row of three to five values and a working table below it. The reader
should not hunt for the one number that matters. Pares already has a chart and
many tables. The selected symbol changes the price, funding and basis charts,
but the saved screen report did not name the pair for that symbol. The reader
had to scroll to the pair table and scan it.

The new focus panel puts one pair above the coverage calendar. It reads the
saved screen payload that the page already fetched. It shows beta, half-life,
BH q and EG p, and a plain sentence that says whether the pair passed. The
number is still in the table; the panel is a second way to read it, not a new
source.

## 2. Keyboard and status are part of the trading UI

Source: <https://www.hedgeui.com/blog/accessibility-trading-uis>.

That article asks for a logical tab order, a skip link, arrow-key movement and
selective live regions. It also warns that a price tick must not be announced
on every update. Pares has a skip link and a polite status line. The focus
panel adds a real button, so a keyboard user can jump from the summary to the
pair row. The table row takes focus and a visible outline marks it. The panel
does not use a live region, because a minute refresh would repeat the same
pair.

The same article says empty and loading states need a designed answer. The
focus panel has named states for loading, no report, no pair for the symbol
and an API error. A blank box is not one of them.

## 3. Flat density holds at 360 px

Sources: <https://makreate.com/articles/fintech-dashboard-ux-design> and
<https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-testing-dashboards-for-design-and-accessibility>.

The fintech UX guide asks for freshness, scope and status to be hard to miss.
The government guide asks for reflow at zoom and a text alternative for every
chart. Pares keeps the paper mode in a bordered stamp, not a colour-only chip.
At 360 px the topbar wraps into two rows, the focus stats use two columns and
the chart is shorter. The pair table keeps its own horizontal scroll, so the
page itself does not grow wider than the screen.

The round also removes the one remaining `box-shadow` focus ring. A solid
outline carries focus without a shadow, and the flat rule stays true.

## Result

The three ideas use saved reports and saved bars only. They add no network
path, no real order path and no synthetic value. A missing report stays
missing, and the paper mode stays on.
