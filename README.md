# ezur bot

[![Install ezur-setup-0.2.74.exe](https://img.shields.io/badge/Install-ezur--setup--0.2.74.exe-2ea44f?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur-setup-0.2.74.exe)
[![Download ezur.exe](https://img.shields.io/badge/Download-ezur.exe-1f6feb?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur.exe)

ezur bot is a local **paper-trading** terminal. It runs a deterministic engine on public crypto candles, shows the result in a browser dashboard, and never places a real order.

Release 0.2.74 fixes the review findings: the startup backfill only warms the indicators and never executes old candles, a restored pending order cannot fill on a candle that closed before it, a signal on candle B0 is evaluated on B0 and fills at the next open (no extra candle delay), Auto is opt-in (a fresh profile starts in Manual and keeps its own base risk), the Brain panel reads the real snapshot fields, the public feed asks OKX first, partial exits keep both legs in the book and the curve, and the last Spanish strings are gone. The default preset is unchanged.

## Research status

This is a research lab, not a proven bot. No strategy here has shown a large enough edge to trust with real money.

- **Default 4h BTC profile** (`channel_trend` plus break-even 1R): full out-of-sample validation 2024-01-01 to 2026-12-01 (OKX data, 5 bps) PF 2.30 over 60 trades, +6,395 USDT. It stays positive at +600 USDT without the 5 best trades. At double fees PF 2.00 over 58 trades, +3,937 USDT, and -611 USDT without the 5 best trades.
- **Forward paper quarter (2026-09-01 to 2026-12-01)**: the newest closed quarter before the sealed holdout. This is still historical data, not a live forward book (0 live trades on the new rule). On BTC the break-even profile made PF 2.35 over 7 trades, +1,175 USDT, max drawdown 870, -870 USDT without the 5 best trades, against PF 0.00 over 1 trade, -170 USDT for the profile without break-even. At double fees BTC made PF 1.06 over 7 trades, +35 USDT (baseline PF 1.80, +300). ETH made PF 1.15 over 6 trades, +18 USDT (baseline PF 1.52, +48). The 11-symbol pool made PF 2.24 over 58 trades, +1,238 USDT (baseline PF 0.57, -122; double fees PF 1.24, +165). The corrected 7-symbol pool (real OKX contract sizes for ADA and DOT) made PF 1.71 over 30 trades, +924 USDT and -1,303 USDT without the 5 best trades (baseline PF 0.28, -603); at double fees it lost -119 USDT.
- **Break-even 1R is in the default preset** (`risk.breakeven_at_r: 1.0`, the stop moves to entry at +1R). It beat the old preset out of sample on OKX BTC (PF 1.67 over 44 trades) and on an independent Binance 4h BTC check (PF 2.22 over 62 trades, +6,117 USDT, +421 USDT without the 5 best trades). The pooled 11-symbol OKX universe went from PF 1.49 over 475 trades to PF 2.00 over 694 trades.
- **Real OKX contract sizes for the six new alts** (`data/okx/contract_specs.json`, OKX public instruments API, fetched 2026-12-22): DOGE 1,000 DOGE, ADA 100 ADA, AVAX, LINK, LTC and DOT 1 coin per contract. With those sizes over the full out-of-sample 2024-01-01 to 2026-12-01 window, **ADA** (PF 1.62, +2,280 USDT; double fees PF 1.63, +2,064) and **DOT** (PF 1.33, +323 USDT; double fees PF 1.25, +245) keep an edge and stay in the corrected pool. **DOGE** (PF 1.05), **AVAX** (PF 1.09), **LINK** (PF 0.99, -24) and **LTC** (PF 0.61, -1,424) show no edge after the size fix and are dropped, even though DOGE, AVAX and LTC had a good last quarter.
- **Annual backtest (2020-01-01 to 2026-12-01, OKX BTC-USDT-SWAP 4h, 5 bps fee, 1 tick slippage, 0.5% risk, break-even 1R)**: 134 trades, win rate 16.4%, profit factor 1.75, net +7,851 USDT (+31.4%), max drawdown 1,393 USDT (5.57%). Average year +1,122 USDT (+4.02%), CAGR +3.98%; 2022 was the only losing year (-234 USDT, PF 0.79). This is a full-history backtest, not out of sample; the sealed holdout from 2026-12-01 stays untouched. Run it from the Annual backtest card or with `python -m server.annual`.
- **What did not help**: SMA slope filters, ATR volatility caps, time stops, opposite-signal exit, trailing stops, partial exits, pyramiding and the earlier 4R / no-Monday / structural-stop plan.
- **Limits**: the quarter sample is tiny (7 BTC trades, 1 in the baseline; bootstrap p 0.47 on BTC R) and paper only. The BTC double-fee margin is thin (PF 1.06), the corrected pool loses at double fees (-119 USDT), ADA lost money in the quarter, and SOL, BNB and XRP are near zero or worse. No funding cost. The sealed holdout from 2026-12-01 is still untouched.

Read the full note in `docs/research/round-0.2.69.md` with the pre-registration in `docs/research/round-0.2.69-preregistration.md`. The previous 2024-2026 validation and Binance check are in `docs/research/round-0.2.68.md`. The reference strategy is unvalidated: `docs/ESTRATEGIA_REFERENCIA.md`.

## Install

- **Windows setup (recommended)**: download `ezur-setup-0.2.74.exe` and run it. It installs per user in `%LOCALAPPDATA%\Programs\ezur` and adds Start Menu and desktop shortcuts. Settings, logs and the shared paper book stay in `%LOCALAPPDATA%\ezur`.
- **Single file**: download `ezur.exe` and run it directly. The app is unsigned, so SmartScreen may warn.
- **Source**: `python -m pip install -r requirements.txt`, then `cd frontend && npm install && npm run build && cd ..`.

The release page also carries `SHA256SUMS.txt` and `SHA256SUMS.txt.sig`. Check a download with `sha256sum -c SHA256SUMS.txt` (Git Bash) or `Get-FileHash ezur.exe -Algorithm SHA256` (PowerShell). The app checks the signature with the public key in `server/update.py` before it installs anything.

## Use

```bash
python run.py --shared --open
```

For the double-click launcher, run `start.bat` once first (it sets up `pythonw`), then double-click `start_paper.vbs`. It starts hidden and opens no browser; use `start.bat` for the visible window and logs.

`--shared` uses the same account folder as the exe: `%LOCALAPPDATA%\ezur\profiles\okx` (`EZUR_HOME` moves the root). The first start copies `config.json` (and a `terminal.db` if one exists in `profiles/okx` or the old exe folder) into the shared folder; a new folder starts with an empty paper book. The dashboard opens at `http://127.0.0.1:8765`; the **Auto Trading** page is **Simple** by default (feed time and age, risk mode, today's result, preset progress) and has an **Advanced** toggle for every number, equity curve, recent trades and change history. Both the exe and a source run read the same candles from `%LOCALAPPDATA%\ezur\market` (override with `EZUR_MARKET_DIR`).

The risk card switches between 24h, 7d and all history, and the alerts card sets drawdown alert percentages. **Check my setup** compares the installed version with the latest release and lists open risk, the session clock and feed health.

### Fresh public data

- `feed.provider: "public"` polls closed candles at the strategy timeframe from OKX first, then Binance Vision (`data-api.binance.vision`), Kraken and Coinbase. No key and no account are needed.
- The last fetched bars are merged into `BTC_4h.csv` and `BTC_4h.meta.json` in the shared market folder; the metadata records source, fetch time, rows and SHA-256.
- If every source fails, the bot replays the saved cache. The engine then treats old cached bars as stale and blocks new entries. A 4h candle is fresh until 3 minutes after the next close, delayed until 15 minutes after, and stale after that.
- On upgrade, an existing profile still using the old OKX one-minute feed on a timeframe above 1m is switched to the public feed once, with a `.before-public-feed.bak` backup next to `config.json`. Strategy, risk and execution settings are not changed.
- **Real-data test (2026-12-22)**: started the server on a temporary profile with `EZUR_HOME` and `EZUR_MARKET_DIR` in a temp folder. Binance Vision returned 240 closed BTC 4h bars, `BTC_4h.csv` (18,043 bytes) and its metadata were written, `/api/brain` answered `feed ok · last candle 51 min ago` with the last closed candle at 08:00 UTC, and the real API served it. The engine stale-entry block and timeframe freshness limits were covered by tests with fixed clocks. Offline cache fallback was tested with a fake failing fetcher. Kraken, Coinbase and OKX parsers were checked against real endpoint shapes; full end-to-end server runs used Binance Vision only. On 2026-12-23 the OKX public candles endpoint answered from the same machine with closed BTC 4h bars (last close 2026-12-22 20:00 UTC, 48,034.8), so the first source in the list is the one the research data uses.

### Break-even 1R in the default profile (BTC 4h)

Since the break-even release the default paper profile (`profiles/okx/config.json`) uses `risk.breakeven_at_r: 1.0`: once a trade is up 1R, the stop moves to the entry price plus one tick. Strategy parameters, risk per trade, fees and paper-only flags are unchanged. `profiles/okx-breakeven/config.json` keeps the same settings as a ready-made side-by-side paper profile with its own book:

```bash
python run.py --profile profiles/okx-breakeven --port 8766 --open
```

The 2024-2026 validation, the 11-symbol OKX report and the Binance 4h re-check are in `docs/research/round-0.2.68.md`; the forward quarter (2026-09-01 to 2026-12-01) and the real OKX contract sizes for the six new alts are in `docs/research/round-0.2.69.md`; earlier candidates (the user's plan with 4R target / no-Monday / fixed $2,500 risk / 40-unit cap / 856 sessions, 1h and 1d data, partial exits, pyramiding, re-entries, walk-forward) are in `docs/research/round-0.2.65.md`.

### Alt contract sizes (paper research pool)

The six new alt files (DOGE, AVAX, LINK, LTC, ADA, DOT) use their real OKX USDT-SWAP contract value, tick size and lot size from `data/okx/contract_specs.json`, not the copied BTC contract. In the research pool, only ADA and DOT keep an out-of-sample edge with those sizes; DOGE, AVAX, LINK and LTC are dropped. The shipped default profile stays BTC-only. Contract table and per-symbol numbers: `docs/research/round-0.2.69.md`.

### Daily preset instead of 4h

For a new paper profile on daily bars:

```bash
mkdir -p profiles/daily-1d && cp config/okx-daily.json profiles/daily-1d/config.json
python run.py --profile profiles/daily-1d --port 8767
```

## Features

- **Channel breakout with confirmation** (`channel_trend`): Donchian breakout, SMA trend filter, optional SMA slope (`filter_slope_bars`), ATR floor/cap (`atr_pct_min`, `atr_pct_max`), RSI, ADX and volume filters, ATR stop, optional 4R target and Monday skip (`excluded_weekdays: [0]`).
- **Risk tools**: fixed-percent or fixed-dollar risk (`fixed_risk_amount`), unit cap (`max_units_per_trade`), break-even at R, R trailing stop, partial exit at R (`partial_exit_at_r`, `partial_exit_fraction`), pyramiding (`pyramid_at_r`, `pyramid_add_fraction`, `max_pyramid_adds`), re-entry after a stop on reclaim (`reentry_after_stop`, `reentry_window_bars`) and opposite-signal exit.
- **Auto Trading**: Simple and Advanced views; feed state with last-candle clock and age; Auto is opt-in (a fresh profile starts in Manual and keeps its own base risk; turn Full auto on to let it tune risk from closed trades); progress bars for preset sample and forward bar; today's paper result; equity sparkline; recent forward trades; change history.
- **Record and Statistics**: trade journal with notes and tags, monthly P&L calendar, week/month review, Monte Carlo, walk-forward lab, streak and behaviour stats, CSV exports.
- **Trade replay**: pick a trade in History and press **replay** in the journal editor. The card draws the candles while the trade was open plus a few on each side, with entry, stop and target lines, and steps through them with prev, play, next or a slider. Each step shows the close move in R and the best and worst move inside the trade. Trades without candles are named, never guessed.
- **Risk sizing**: Statistics · Performance shows the Kelly fraction from the closed R multiples (full, half and quarter Kelly), the payoff ratio and a risk-of-ruin table at 0.25%, 0.5%, 1%, 2% and 5% risk per trade: ruin chance, loss chance, median final multiple, worst 5% and median drawdown. The current risk row is marked. It is a stress map, not a forecast.
- **Review tab**: trade excursions (best and worst move while each trade was open, share of the move kept on winners, stopped trades that were up first), cost stress (net result at 1x, 1.5x, 2x and 3x fees, break-even fee multiple, extra slippage of 1, 5 and 10 bp per side) and a buy-and-hold comparison with return and max drawdown.
- **Alerts and safety**: local alerts, drawdown alerts, heartbeat and stale-feed alerts, startup checks, `127.0.0.1` binding, paper-only live block (`live.live_enabled = false`).
- **Automatic updates**: the server checks GitHub for a new release 45 seconds after start and every 6 hours after that. It downloads `ezur.exe`, checks the Ed25519 signature of `SHA256SUMS.txt`, the SHA-256 digest and the size, then swaps the exe and restarts. A watchdog restores the old exe and marks the version bad if the new build does not answer `/api/health`. Updates older than the highest installed version are refused. `GET /api/update` shows the check result, the release notes, the asset SHA-256 and the automatic updater state. `EZUR_AUTO_UPDATE=0` turns the automatic install off (the version chip still installs by hand); `EZUR_UPDATE_CHECK=0` turns the check off; `EZUR_UPDATE_INTERVAL_S` and `EZUR_UPDATE_FIRST_DELAY_S` change the timing; `EZUR_UPDATE_URL` points to another manifest.

## Quickstart from source

```bash
python -m pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python run.py --profile profiles/demo --port 8765
```

## Docker

```bash
docker compose build
docker compose up
# dashboard at http://127.0.0.1:8765, data in the ezur-data volume
```

The image publishes the port on `127.0.0.1` only; the terminal has no login.

## Command-line options

`python run.py`:

- `--host ADDRESS` binds one address (default `127.0.0.1`).
- `--allow-remote` allows a non-loopback bind. The dashboard has no authentication.
- `--port PORT` sets the dashboard port (default `8765`).
- `--profile DIR` selects a profile folder.
- `--shared` uses the shared paper profile that the exe uses.
- `--open` opens the dashboard in a browser.
- `--version` prints the version.
- `--help` prints the options.

`ezur.exe`:

- `--port PORT` sets a fixed port (`0` picks a free port).
- `--self-test` starts the app, checks the API and exits.
- `--no-window` runs the server without a window.
- `--check-update` checks for a newer release and exits (exit 1 if the check cannot run).
- `--updated` starts the new exe after an in-app update and removes the old one.
- `--debug` writes debug details to the log.
- `--help` prints the options.

## What it does not do

- It is paper-only. There is no live order path and no real money.
- The default strategy is a research candidate, not a promise of profit.
- The dashboard has no authentication. Keep it on `127.0.0.1`.
- Free public candle sources can be blocked or late; the feed then falls back to the saved cache and blocks new entries while it is stale.
- To remove it, close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur` (back up the folder first if the paper history matters).

MIT license. Research notes and sources are listed in `docs/README.md`. A green backtest is not a promise about future returns.
