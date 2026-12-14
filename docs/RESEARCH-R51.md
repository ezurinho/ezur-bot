# Three dashboard ideas for round 51

These are the three ideas I checked before changing the Statistics view. The first
one is the feature shipped in 0.1.65.

## 1. Time-in-trade bands (shipped)

A single average holding time hides the shape of the record. Group closed paper
trades into fixed duration bands and show the count, win rate and net result for
each band. The chart must keep the sample count beside every band, because a
short band can fill with stopped-out trades. Duration is an outcome, not a cause.

The 0.1.65 view uses six fixed bands: under 15 minutes, 15 to 60 minutes, 1 to 4
hours, 4 to 12 hours, 12 to 24 hours and over 1 day. The boundaries and labels
are fixed before the data is read. Negative durations stay out of the bands and
stay counted in the existing impossible-closure warning.

Source:

- Costante, Trade Duration Analysis: https://www.costante.app/blog/trading-performance-by-duration

## 2. A text alternative for the bars

A chart made of coloured bars is not readable by every user. The new panel keeps
the visual bars but also renders a screen-reader table with the same rows. The
bars are decorative and hidden from assistive technology; the table is the
equivalent content. The panel also states the main finding in one sentence and
does not name a "best" band unless it has at least five trades.

Sources:

- W3C WAI, Complex Images: https://www.w3.org/WAI/tutorials/images/complex
- U.S. Web Design System, Data visualizations: https://designsystem.digital.gov/components/data-visualizations

## 3. Skip repeated work when a tab changes

The page renders every time the clock ticks or a tab is selected. The derived
rows, the R entries and the new band rows can be cached with `useMemo` until
their input changes. This is a small, measurable change: it removes repeated
array work from tab switches without changing the rendered figures.

Source:

- React, useMemo: https://react.dev/reference/react/useMemo

## Accessibility checks used

- WCAG 2.2 target size (24 by 24 CSS pixels): https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- WCAG 2.2 focus not obscured: https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html
- WCAG 2.2 reduced motion technique: https://www.w3.org/WAI/WCAG22/Techniques/css/C39.html

## Decision

Ship idea 1 with the text alternative from idea 2 and the memoization from idea
3. The three changes use saved paper data only. They do not add an order path.
