# Research for round 54

Date: 2026-12-14. These sources were read before the code changed.

## 1. Show the coverage gap before the failure count

Source: <https://www.turasdesignsystem.nhs.scot/design/data-visualisation/data-dashboards/dashboard-layout>

The Turas dashboard guide says to put the summary first, group related content, and let a reader understand the main message without examining every chart. A failure count is only half of the message: a gate that never ran has no failure count.

Source: <https://osr.statisticsauthority.gov.uk/guidance/regulatory-guidance-dashboards/pages/4>

The Office for Statistics Regulation says quality warnings and limitations must be prominent and upfront. A missing gate is a limitation of the evidence, not a zero.

Decision: add a **Gate coverage** card above **Why runs fail**. It counts pass, fail and no data for the twelve saved gates. It puts gates with a blind spot first. Gray is no data, never a pass. A text table repeats every count.

## 2. Make the narrow page a first-class layout

Source: <https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html>

WCAG 2.2 SC 2.5.8 asks for pointer targets of at least 24 by 24 CSS pixels. A five-button row that wraps without a grid gives small, uneven targets at 360 px.

Source: <https://dash.uga.edu/create-accessible-content/data-visualizations>

The UGA guide says to lead with the takeaway, label data directly, use more than color, and give an accessible table. It also says to reflow narrow layouts instead of forcing horizontal scrolling.

Decision: use a two-column action grid below 560 px, a 34 px button height below 420 px, a skip link, a current-page `aria-current`, and a one-column coverage grid. The page must keep `scrollWidth <= clientWidth` at 360 px.

## 3. Name the next action in the setup check

Source: <https://www.w3.org/WAI/tutorials/tables>

The WAI tables tutorial says a native table with `th` and `td` keeps the row and column relationships for assistive technology. The coverage card can draw bars, but the same numbers must stay in a table.

Decision: add a **Gate data** row to **Check my setup**. When a gate has no data, **Next step** names the selection cycle. The coverage table uses a caption and header cells, and each bar carries an accessible name with all three counts.

## Ideas not used

- A run timeline by date. It would show research cadence, but it does not help a reader judge whether the saved evidence is complete.
- A second palette for the coverage bar. Color is already the verdict signal; a third hue would make the page noisier.
- A per-gate filter on Overview. There are twelve gates and one registry; a filter adds a control without a task that needs it.
