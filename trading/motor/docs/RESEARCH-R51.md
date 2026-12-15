# Research for round 51

Date: 2026-12-13. These three ideas were read before the code changed.

## 1. Add time underwater, not only drawdown depth

Source: <https://research.slackquant.com/methods/40_PORTFOLIO_METHODS/QM008_DRAWDOWN_UNDERWATER_DURATION_RECOVERY/article.html>

The source separates drawdown depth from duration: the underwater curve is the
gap below the running high-water mark, and an episode lasts from the peak until
the value recovers. A shallow drawdown can last much longer than a deep one.

Source: <https://plotly.com/blog/drawdown-chart-guide>

The Plotly guide shows a drawdown chart below an equity curve and explains that
the width of each dip is its duration.

Decision: add an **Underwater time** card on Overview. It computes the longest
underwater run from each saved monthly equity series. It reports the depth of
that episode and whether the run is still under water. The saved `mdd` metric is
not reused for duration. A run with fewer than two equity points is skipped.

## 2. Give the chart a text table and a real accessible name

Source: <https://developer.mozilla.org/en-US/docs/Web/SVG/Element/title>

MDN states that `<title>` gives an SVG graphic its accessible, short text
description and that it should be the first child of its parent.

Source: <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast>

WCAG 2.2 SC 1.4.11 requires at least 3:1 contrast for graphical objects that
carry meaning. The guidance also links focus visibility with non-text contrast.

Decision: the new chart has `role="img"`, a `<title>`, a visible summary and a
`<details>` text table with every plotted run. The bars use the existing dark
ink colours, not pale decoration. The old risk dots get a keyboard focus style
and a text table too.

## 3. Make the setup check say what to do next

Source: <https://www.nngroup.com/articles/error-message-guidelines>

NN/g asks for a precise problem, plain words and constructive advice. A generic
"error" is not enough.

Source: <https://design-system.service.gov.uk/components/error-message/>

The GOV.UK design system says an error message must explain what went wrong and
how to fix it.

Decision: add a **Next step** row to **Check my setup**. It names one action
from the saved state: start the server, set `GH_TOKEN`, restore runner
artifacts, get the newer release, or no action. Add a **Copy report** button so
a user can paste the same facts into a report. Tests cover the row and the plain
text copy.
