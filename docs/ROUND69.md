# Round 69 — daily ranges, strategy sort and risk JSON export (0.1.86)

Date: 2026-12-16. Read-only UI additions over saved paper data: no route places
or changes an order, no new server route is added (the risk JSON export route
already existed from 0.1.83).

## Sources

1. PineHook dashboard analytics — equity curve, performance by symbol, P&L
   distribution and rolling trade quality; daily performance kept apart from
   drawdown. https://pinehook.io/docs/dashboard/analytics
2. Performax dashboard docs — equity curve range switches (1D/1M/1Y/ALL),
   recovery tracker and drawdown curve ranges.
   https://docs.performax.ai/features/dashboard
3. QuantConnect live results — equity and drawdown plotted as separate time
   series over the selected range.
   https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/results
4. TradeLabs dashboard — a P&L calendar and period tabs (1D/7D/30D/YTD/ALL)
   that move every figure; read-only over closed trades.
   https://tradelabs.org/docs/dashboard
5. OptionsPro dashboard guide — P&L grouped by month with a profitable-months
   ratio, and strategy breakdown with ranked rows.
   https://www.optionspro.com/docs/dashboard
6. TradeSgnl analytics — symbol and strategy tabs with comparable metrics and
   a filter/export bar.
   https://docs.tradesgnl.com/analytics
7. MetaTrader 5 trading report — symbols, risks and drawdown sections in one
   report; exportable history.
   https://www.metatrader5.com/en/terminal/help/trading/report

## What shipped

1. **Daily net result ranges, summary and CSV** (`DailyResults.tsx`,
   `dailyRows`, `dailySummary`, `dailyCsv`). The window stays 7, 14 or 30 local
   days, defaults to 14, saves the choice in `ezur-bot-daily-range`, and keeps a
   missing day as `null` rather than zero. The summary names net result,
   measured days, best and worst measured day with date. `export csv` writes
   `date,pnl_net,trades` with one row per calendar day; a missing day keeps an
   empty `pnl_net` cell and zero is written as `0.00`.
2. **Strategy comparison sort** (`StrategyCompare.tsx`,
   `sortComparisonRows`). A `sort` select reorders the table client-side by
   server order, expectancy, win rate, max drawdown, pnl, trades or name;
   numbers sort high to low with missing values last and ties keeping server
   order. The footer names the active sort. Exports stay on the server table
   and keep their columns unchanged.
3. **Risk JSON export button** (`RiskDrawdown.tsx`). `export json` downloads
   the canonical `ezur-bot.risk-drawdown.v1` payload for the active window from
   `GET /api/dashboard/risk/export?format=json&window=...`, named
   `ezur-bot-risk-<window>-<date>.json`; a failed request shows
   `export failed · <reason>` inline.

## Verification

- Frontend: `npm run typecheck`; vitest covers 7/14/30 rows, saved range,
  summary and CSV output, sort ordering with missing values and the select,
  and the risk JSON download.
- Browser: `tests/test_ui_browser.py` walks the sort select (name + back to
  server order), downloads the risk JSON in the 24h window and checks no
  overflow at 1440 and 360 px.
- Renders: `docs/renders/dashboard-0.1.86-*.png` at 1920, 1440 and 390 px.
- Limits: the daily CSV is built in the browser from the trades already on the
  page; the risk JSON is the closed-equity window curve, not intraday marks;
  sorting does not change the CSV/JSON exports.
