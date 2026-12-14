# Round 56 research: the evidence read

Date: 2026-12-14. Public sources only. Pares stays paper-only.

## Sources

- Turas Design System, **Dashboard layout**:
  <https://www.turasdesignsystem.nhs.scot/design/data-visualisation/data-dashboards/dashboard-layout>.
  Headline measures belong near the start of the page. A reader should get the
  main message without examining every chart or table.
- U.S. Web Design System, **Data visualizations**:
  <https://designsystem.digital.gov/components/data-visualizations>.
  State the intended message as text. Do not leave the reader guessing what
  conclusion the chart supports.
- Government Analysis Function, **Testing dashboards for design and accessibility**:
  <https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-testing-dashboards-for-design-and-accessibility>.
  Use an inverted pyramid: the headline first, the detail later. Avoid
  horizontal page scrolling.
- Office for National Statistics, **Dashboards**:
  <https://service-manual.ons.gov.uk/data-visualisation/guidance/dashboards>.
  Put the most important insight at the top or in the most prominent position.
- W3C WAI, **Understanding SC 4.1.3: Status messages**:
  <https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html>.
  A status change that does not take focus must reach assistive technology. The
  verdict is a polite status region.

## Three ideas

### 1. Evidence verdict (shipped)

The walk-forward panel opened with a chart. The chart shows the history, not
the answer. The new first block names the saved evidence in one line: how many
windows end positive, how many clear the 5x cost bill, and one plain state
(`evidence holds`, `cost fragile`, `no edge`, `cost unknown`, `thin sample` or
`no study`). The rule is a plain majority, not a score: more than half of the
saved windows must end positive at 1x cost, and more than half of the windows
with a 5x bill must survive it. Fewer than five windows is named as a thin
sample. The block reads the payload the panel already fetched. It adds no
request and no order path.

### 2. Compare the latest two saved studies (not built)

A delta line could name what changed since the previous saved study: net,
positive-window share and 5x survivors. It needs a saved-study index that the
current payload does not carry. It is not built in this round because the
evidence read is the first-read change, and a comparison would need its own
empty and error states.

### 3. One-page evidence note (not built)

A short text export could give the same verdict, the window counts and the
worst window for a research note. It is not built because the CSV export
already carries the window rows, and a second format needs a stable schema.

## Decisions

- The verdict uses a majority rule. It does not invent a score out of 100.
- A missing 5x bill says `cost unknown`; it is not a zero.
- A thin sample is named, not scored.
- The panel keeps the flat theme: one-pixel rules, no gradient, no shadow.
- At 360 px the verdict stacks and the page must not scroll sideways. The
  browser test checks `document.body.scrollWidth` at 360.
- Pares stays paper-only. `live_enabled` stays false. No strategy, sizing, cost
  or order route changes.
