# round 63 — alert history, acknowledgement and CSV export

## features

- `GET /api/dashboard/alerts` now feeds the saved alert history before it answers. Each alert spell is one entry with `id`, `severity`, `title`, `detail`, `first_seen`, `last_seen`, `resolved_at`, `acked_at` and `count`. A spell that stays open for several 20-second polls keeps one entry (first seen stays, last seen moves, count stays 1); when the alert disappears the entry closes with `resolved_at`; if the same fault returns later it opens a new entry. The store keeps the newest 50 entries (`dashboard_alert_history_v1` in kv) and the API returns the newest 10 as `history`; active alerts carry `acked` from their open entry.
- `POST /api/dashboard/alerts/ack` with optional `{"id": "..."}` acknowledges one open alert, or every open alert when the id is empty/omitted. It returns `{acked, id, acked_at}` and never hides, clears or resolves a fault: the alert row stays visible with an `acked` badge, and only the history entry gets `acked_at`. Unknown ids return `acked: 0`; an id over 80 characters is a `422`.
- The **system alerts** card shows an `ack` button on every open, unacknowledged alert and a **recent alerts** list with `active`/`acked`/`resolved` badges, detail, resolved time, repeat count and `export csv` (`ezur-bot-alerts-YYYY-MM-DD.csv`, columns `id,severity,title,state,count,first_seen,last_seen,resolved_at,acked_at,detail`). The export uses the returned history window; the server keeps 50 entries. The list is display-only; no trading state is touched.

## verification

```bash
python -m ruff check server tests research_engine installer run.py scripts
python -m pytest tests/test_dashboard_panels.py -q
cd frontend && npm run typecheck && npm run test && npm run build
python -m pytest tests/test_ui_browser.py -k system_alerts -q
```

Headless browser walk (mocked alerts API, 1440 px): first load shows two open alerts plus one resolved history row; clicking `ack` on `drawdown` posts `{"id":"drawdown"}`, reloads the card with the `acked` badge while both alerts stay visible, and `export csv` downloads a file whose header is `id,severity,title,state,count,first_seen,last_seen,resolved_at,acked_at,detail`. `check now` then shows the quiet `all systems normal` line.

Limits: the history lives in the profile kv store and is capped at 50 entries; acknowledgement is a local operator note (there is no user account or multi-user conflict handling). No real money is involved.
