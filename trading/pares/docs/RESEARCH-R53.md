# Research for round 53

Date: 2026-12-13. Public sources only. Pares stays paper-only.

## 1. A calendar answers "which days are missing"

Sources: <https://plotly.com/blog/calendar-heatmap-guide>,
<https://data.europa.eu/apps/data-visualisation-guide/calendar-heatmap> and
<https://vike.io/docs/trader/gui/data-manager/coverage>.

A calendar heatmap puts one cell per day on a wall-calendar grid: weeks are
columns and weekdays are rows. Plotly says to use it when the question is about
the calendar, such as which days or weeks are empty. The EU data guide adds
that one year of daily values fits in one compact drawing. The Vike data
manager draws coverage as a span with gap cut-outs, so a hole reads as missing
against the recorded range instead of as a low value.

The price chart already shows the selected range, but a gap looks like a
straight line between two distant points. A calendar makes a missing day a
visible hole. Pares has the hourly bars already loaded for the chart. One day
is complete at 24 bars, partial with 1 to 23 bars, and missing with none. The
calendar never fills a day and never invents a bar.

## 2. Full dates, not grid coordinates

Source: <https://www.accessible-data-interfaces.com/virtualization-charts-dynamic-data-displays/chart-type-specific-patterns/accessible-heatmaps>.

That guide asks calendar grids to announce the full date ("Tuesday 2
September, 7 commits"), not a row and column pair. It also asks for four to six
named bins, no red-green-only encoding, and values that are not only on hover.

The new table uses a real table element: weekdays are row headers, weeks are
column headers, and every day cell has a label with the full date and the exact
bar count. A text summary gives the complete, partial and missing totals. The
cell bar length and the named legend carry the state without colour.

## 3. Reuse the loaded series and skip an unchanged redraw

Source: <https://plotly.com/blog/calendar-heatmap-guide> (one cell per day,
compact drawing) and the existing `/api/series` payload.

The calendar does not call a new endpoint. It reads the `t` array that the
price chart already fetched. A minute refresh with the same timestamps skips
the DOM rebuild, so 90 to 400 cells are not replaced for no change.

The coverage table also restores its own scroll position now. The old code
read the first `.table-scroll` on the page, which is not the coverage table,
so a refresh could move the reader to the top of another panel.

## Result

The three ideas use saved hourly bars only. They add no network path, no real
order path and no synthetic price. A missing day stays missing.
