# Round 66 — risk windows, risk CSV export and editable drawdown thresholds (0.1.83)

Date: 2026-12-16. All three additions are read-only dashboard operations except
saving the two drawdown percentages; none places or changes an order.

## Risk window selector

`risk_drawdown(engine, store, window="all", now=None)` now filters the
closed-equity curve by timestamp and recomputes peak, current drawdown, max
drawdown and max drawdown USD inside the chosen window (`24h`, `7d` or `all`).
The response adds `window`, `windows` and `range_start`; `GET
/api/dashboard/risk?window=...` passes the window and rejects unknown values
(422). The card has a flat `24h / 7d / all` group with `aria-pressed`; the
`risk & drawdown` request is re-run when the range changes.

## Risk curve export

`export csv` on the risk card downloads `ezur-bot-risk-<window>-<date>.csv`
with columns `ts,equity,peak,drawdown_pct`. The server also exposes
`GET /api/dashboard/risk/export?format=csv|json&window=...` (canonical JSON
`ezur-bot.risk-drawdown.v1`) behind the same local-origin guard.

## Editable drawdown thresholds

`load_alert_thresholds(store)` reads `dashboard_alert_thresholds_v1` from the
store kv and falls back to 5% / 10% when missing or invalid.
`save_alert_thresholds(store, alert, critical)` validates `0 < alert <= 50`,
`0 < critical <= 100` and `critical > alert`, persists the pair and returns it.
`POST /api/dashboard/alerts/thresholds` persists the pair (400 with the reason
when invalid). Both `build_system_alerts` and `risk_drawdown` use the saved
values, and `GET /api/dashboard/alerts` includes them in `thresholds`. The
alerts card shows a small lowercase `alert %` / `critical %` form with `save
thresholds` and `reset` (5% / 10%), reporting `saved X% / Y%` or the server
error inline.

## Verification

- Backend: `tests/test_dashboard_panels.py` adds window filtering with
  recomputed peak, invalid window, threshold persistence/validation, alerts
  honoring saved values, threshold POST and both risk export formats.
- Frontend: `npm run build` (tsc + vite), `npm test` 559/559.
- Browser: headless Chromium walk switches to `24h`, downloads the CSV, saves
  7.5% / 14% thresholds and checks confirmation, at 1440 and 360 px.
- Live: watchdog restarted the server child; `/api/health` reports 0.1.83,
  local Origin 200, foreign Origin 403, no `origin not allowed`; live renders
  saved as `docs/renders/dashboard-0.1.83-{1920x1080,1440x900,390x844}.png`
  with zero horizontal overflow and no console errors.
- Limit: thresholds apply to dashboard alerts and the risk card status; the
  engine's own risk config is unchanged and still owns order-level limits.
