# Round 58 research: one dashboard, small files

Date: 2026-12-14

## Sources

1. Microsoft Learn, **Windows design principles**. One clear focus and one
   primary action beat a page of equal cards.
   <https://learn.microsoft.com/en-us/windows/apps/design/design-principles>
2. W3C WAI, **ARIA22: Using role=status to present status messages**. A short
   status message tells assistive technology what changed, without focus.
   <https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22.html>
3. GOV.UK Design System, **Error summary**. Put the first problem at the top
   and link to the place that fixes it.
   <https://design-system.service.gov.uk/patterns/error-summary/>

## Three ideas

1. **Next step strip.** Name the one action the saved registry asks for:
   review a failed cycle gate, add the first run, or keep paper mode. It uses
   saved data and adds no request. **Shipped in 1.0.51.**
2. **Run timeline.** A shared time axis for saved runs, so the reader sees
   gaps in the research record. It needs a second chart scale and stays open.
3. **Gate drift since the last visit.** Compare the saved gate counts with a
   local mark. It needs a second state model; not built this round.

## Module split

`app/ui/app.js` keeps only the shell, router and wiring. The rest moved to
files with one job each:

- `format.js` — number, percent and text formatting.
- `charts.js` — the five flat SVG chart builders.
- `overview.js` — the Overview view, its band and its cards.
- `nextstep.js` — the next-step rule, UMD so a Node test can call it.

`app/test_ui_modules.py` checks the load order and that each file owns its
part. All views keep the same markup and behaviour.
