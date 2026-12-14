# Research for round 51

Date: 2026-12-13. The check used public sources only.

## 1. Cost hurdle for each window

Source: <https://qlumina.com/insights/transaction-costs-and-slippage-in-backtests>
and <https://python.financial/concepts/transaction-costs-and-slippage>.

The sources say a backtest should show gross, net and the cost level where
the edge reaches zero. A table with gross and cost is clearer than one net
number. Pares already saves `gross_usd`, `fees_usd`, `slippage_usd` and
`funding_usd` for each walk-forward window. The new feature shows a flat bar
for gross and a cost bar, names the positive-gross windows that end negative
after cost, and marks the other windows `no edge`. It is a display of saved data. It does not change a strategy,
a parameter, a cost model or a position.

## 2. Doctor with a cause and a next step

Source: <https://www.w3.org/WAI/WCAG22/Understanding/error-identification> and
<https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion>.

WCAG 3.3.1 asks for a text description of an error. WCAG 3.3.3 asks for a
suggestion that helps the user correct it. The doctor will show the latest
candle date, the quality state and one explicit next step. A failed check
names the command to run. The state is text, not color alone. The panel keeps
the paper-only statement.

## 3. Accessible chart with a text equivalent

Source: <https://designsystem.digital.gov/components/data-visualizations> and
<https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-charts>.

USWDS asks for a screen-reader data table beside a visualization. The UK
Analysis Function says a chart needs a text alternative and direct labels.
The cost hurdle uses visible labels, a role list with one row per window and
an aria-label on each bar. The existing walk-forward table stays the full
data table. The chart does not use color as the only signal: each row says
`clears` or `hurdle`.

## Result

The three ideas fit the saved walk-forward data. They add no network path,
no real order path and no synthetic price. All work stays in paper mode.
