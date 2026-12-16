# round 62 — streak and behaviour analytics, summary CSV export

## features

- `GET /api/stats/streaks` reads the closed history oldest first (`closed_ts`, then `id`) and returns the current run, the longest winning and losing runs with their dates, and the win rate of the decisive close after a loss, after two losses and after a win (`null` when the sample is empty). A flat close breaks a run and stays out of the rate-after sample; a close with no finite `pnl_net` is skipped and counted as `unmeasured`.
- Statistics · Performance carries a **Streaks and behaviour** card from that route. A rate below five closes prints `small sample` next to the figure; a missing rate prints a dash, never a zero.
- `GET /api/stats/summary.csv` (optional `start` / `end`) writes one CSV with `section,key,trades,measured,wins,losses,flats,win_rate,profit_factor,net_pnl,gross_win,gross_loss,avg_r,expectancy` for `overall`, `side`, `weekday`, `hour`, `month`, `hold` and `tag`. Groups are cut by the UTC prefix of `closed_ts`, the same rule as the month review and the calendar; a ratio with no denominator is an empty cell. The Statistics page carries an **export summary csv** link.
- Narrow top bar: the update chip and the theme picker stay whole from 360 px up. The detail the page already states gives up its room first (status, provider, equity, p&l, quality badge, brand text, and the quiet online badge below 400 px). Offline and connecting stay visible; the `LinkBanner` names them.

## verification

```bash
python -m ruff check server tests research_engine installer run.py scripts
python tools/check_english.py
python scripts/check_docs_index.py
python scripts/check_docs_placeholders.py
python tools/check_readme_truth.py
python -m pytest -q
python -m pytest tests/test_ui_browser.py -q
cd frontend && npm run build && npm run test
```

Live dashboard (demo profile, seeded paper closes, headless Chromium):

- `GET /api/stats/streaks`: `current 1 win`, `longest_win 2`, `longest_loss 2`, `after_loss 67% on 3`, `after_two_losses 100% on 1`, `after_win 33% on 3`.
- `GET /api/stats/summary.csv`: 16 lines, sections `overall, side, weekday, hour, month, hold, tag`.
- Streaks card geometry at 1920, 1440, 1366, 768 and 390 px: 0 overlaps, cells inside the card, no clipped text, no console errors; three columns on desktop, one column at 390 px.
- Top bar `scrollWidth - clientWidth` = 0 from 360 to 1440 px; RGB hue moved 4.2 → 58.2 in 1.5 s, accent follows (`hsl(4.2 92% 64%)` → `hsl(58.8 92% 64%)`), 8 theme options, update popover opens.
- The browser walk (`tests/test_ui_browser.py`) opens Statistics -> Performance at 1440 px, reads `STREAKS AND BEHAVIOUR`, checks the `export summary csv` link and proves the three streak cells stay inside the card.
- Renders: `docs/renders/stats-streaks-1920x1080.png`, `docs/renders/stats-streaks-1366x768.png`, `docs/renders/stats-streaks-390x844.png`.

# Ronda 62 — comparación de estrategias y alertas del sistema

## strategy comparison

`GET /api/strategies/comparison` runs every installed strategy through the same
`run_backtest` engine on the bundled seed dataset (`data/BTC_1m.csv`), with the
active risk, fee and fill settings. It saves nothing to the ledger and does not
pick a winner: each row carries trades, win rate, profit factor, expectancy in
R, max drawdown, net P&L, a small equity sparkline, the gate verdict and the
names of the failed gates. Rows with trades sort above rows without trades, then
by expectancy.

The response is cached in memory by dataset path, size/mtime, config
fingerprint and strategy list, so the 20-second dashboard refresh is cheap. The
dashboard shows the table on Start (basic and advanced) as **strategy
comparison**, with `refresh` and `export csv` (UTF-8 CSV with one row per
strategy, the active flag, metrics, verdict and failed gates).

The comparison is orientation on a seed dataset, not a live result and not a
recommendation; the note says so next to the table.

## system alerts

`GET /api/dashboard/alerts` returns a short, plain-language list of what is
broken right now:

- engine error (`engine_error`, critical) and startup blocked (`startup_blocked`, critical);
- while running: missing/stale heartbeat, feed with no data or stale (`critical`);
- feed record file stale, in error or degraded (`warning`/`critical`) and three or more consecutive poll errors (`warning`);
- error events from the last 15 minutes (`recent_errors`, warning, critical at 3+);
- equity drawdown from the stored equity curve above 5% (warning) or 10% (critical);
- failed or dropped alert deliveries from the notifier counters (`warning`).

A deliberately paused or stopped engine is not an incident, so it does not
raise an alert. The card on Start shows one quiet line when everything is
normal, or the alert rows with severity and a `check now` button; it also
refreshes every 20 seconds and shows a failed check instead of pretending all
is well.

## tests

- `tests/test_dashboard_panels.py`: 10 tests for the comparison rows/finite
  metrics/active flag/ordering/unknown strategy, quiet stopped engine, stale
  feed record, drawdown and recent errors, old errors excluded, running engine
  with stale feed and heartbeat, engine error and notifier failures, origin
  guard.
- `tests/test_ui_browser.py::BrowserWalkTest::test_system_alerts_and_strategy_comparison_cards`:
  headless Chromium at 1440 and 360 px loads both cards, waits real alert rows,
  clicks `check now` until healthy, checks the active row and failed gate,
  clicks `export csv` and reads the downloaded file, clicks `refresh`, and
  checks that the page does not overflow sideways.
- Existing vitest suite (86 files, 529 tests) passes; the basic-view mock now
  includes the two new API calls.

## live check

The running dashboard on `http://127.0.0.1:8765` (paper mode, watchdog) was
restarted by its watchdog after the change and verified in headless Chromium at
1440, 1920, 1024 and 390 px: no console errors, no `origin not allowed`, zero
horizontal overflow, the strategy table populated from the okx profile and the
alerts card reading `all systems normal`. Captures are in `docs/renders/`.
