# Three Start-page upgrades for round 54

The Start page answers one question before any chart: can the paper engine take
more risk today? These three ideas use the data the dashboard already has. They
add no request and no new order path.

## 1. Show the risk budget, not only the limit (shipped)

The Today card names the daily loss limit. It does not say how much of that
limit is left. A limit tracker that shows used and remaining is easier to read
than a sentence with one number.

The card shows two budgets: the loss budget and the trade count. Each one has a
flat bar, the used value, the limit and the amount left. A blocked budget says
so in words. The card never shows a bar when the server did not send a limit;
it says `No daily loss limit set.` instead of drawing a fake zero.

Sources:

- NinjaTrader, "Risk Settings":
  https://support.ninjatrader.com/s/article/Risk-Settings?language=en_US
  (daily loss limit is the maximum realised loss for one trading day)
- TradeLog, "The Status Boxes: Risk, Recovery, Limits & News":
  https://tradelog.cot-reports.com/help/trading-journal/mini-dashboard-boxes
  (used and remaining meters; an empty state never shows a fake cap)

## 2. Put the answer at the top (shipped)

The page now opens with a session line, a larger headline and the risk budget.
The three cards keep the details. This follows one plain rule: headline first,
trends next, details last. The operator reads the state and the remaining risk
before the result tape.

Source:

- Government Analysis Function, "Data visualisation: dashboards":
  https://analysisfunction.civilservice.gov.uk/policy-store/top-tips-for-designing-dashboards
  (headlines at the top, trends in the middle, detail at the bottom; remove
  clutter and use spacing)

## 3. Let one number lead the three cards (shipped)

The three cards had the same width. Today now takes more width and a larger
figure at wide sizes. The account and the open position stay smaller. At
1100 px the first card takes a full row; at 700 px all cards stack. The change
uses the space the page already has and does not hide a number.

Source:

- Hudson River Trading, "Optimizing UX/UI Design for Trading":
  https://www.hudsonrivertrading.com/hrtbeat/optimizing-ux-ui-design-for-trading
  (use the screen for a high-level summary; move less important detail away
  from the monitoring view)

## Accessibility checks used

- WCAG 2.2 contrast minimum:
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- WAI-ARIA progressbar pattern:
  https://www.w3.org/WAI/ARIA/apg/patterns/progressbar/

The two bars are `progressbar` elements with a text value. The state is also a
word: `Room left`, `Blocked` or `Not set`. Colour is not the only signal.

## Decision

Ship all three. The risk budget is read-only and uses `risk.daily_pnl`,
`risk.daily_trades` and `risk.limits` from the snapshot. The doctor reads the
same function, so the Start card and **Check my setup** cannot disagree.
