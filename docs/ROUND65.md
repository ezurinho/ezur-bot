# Round 65 — risk and drawdown, strategy comparison export

## What shipped

- `GET /api/dashboard/risk` (read-only): underwater drawdown curve from the closed paper equity curve against the initial capital, current/max drawdown percent and USD, peak and latest equity, open risk, daily loss used vs the configured wall, trades used vs the cap, auto risk preset with reasons, configured drawdown cap, and a status badge using the same 5%/10% thresholds as the system alerts. Empty history still answers with limits and zero drawdown.
- `GET /api/strategies/comparison/export?format=csv|json`: CSV with the same columns as the comparison card and canonical JSON (`format: ezur-bot.strategy-comparison.v1`, sorted keys, fixed separators). The card adds `export json` next to `export csv`.
- Start (basic and advanced) shows the **risk & drawdown** card with six flat cells, a flat SVG chart, auto preset line and `refresh`; dark themes, lowercase labels, 160 ms enter animation removed under reduced motion, single column at 560 px. DeepAI's 0.1.81 Monte Carlo, position size and wide update chip stay intact.

## Verification

- Backend: `tests/test_dashboard_panels.py` covers the risk curve math, limits, empty history, origin guard and both export formats (including byte-identical cached JSON).
- Frontend: `npm run typecheck`, `npm test`, including `risk-drawdown.test.tsx`.
- Browser: `tests/test_ui_browser.py -k system_alerts_and_strategy` exercises the risk card, refresh, CSV and JSON downloads at 1440 and 360 px with no overflow.
- Live dashboard on `http://127.0.0.1:8765` restarted through the watchdog and checked for health version, local origin 200, foreign origin 403 and no console errors; renders saved under `docs/renders/`.

## Limits

- Drawdown uses the realized closed-equity curve (not intraday marks); it is a read-only view, not a risk gate change. Paper only; no real orders.
