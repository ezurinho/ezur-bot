# Pares

Pares is a statistical-arbitrage research tool for crypto pairs, written for people who want a reproducible data lake, a quality gate and a paper-only walk-forward instead of a trading bot.

Release [0.2.59](https://github.com/ezurinho/pares/releases/tag/v0.2.59) (2026-12-14) carries `pares.exe`, `Pares-0.2.57-windows-x64.zip`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. The new **Candle age** line in the Data health band shows how old the saved candle is in words (`2h 14m old`, `stale at 3h`). The **Setup score** in the Data health band shows one number out of five saved facts (quality, fresh candle, walk-forward study, saved screen and paper lock) and names the first gap in words; **Check my setup** returns the same score and the same gap. The new **Evidence verdict** above the walk-forward chart names the saved evidence in one line: how many windows end positive, how many clear the 5× cost bill, and one plain state (`evidence holds`, `cost fragile`, `no edge`, `cost unknown`, `thin sample` or `no study`). The rule is a plain majority and a thin sample is not scored. The new **Data health** band above the charts shows the quality state, the latest candle, the latest saved out-of-sample day and the saved screen. Each cell has a plain word and a link to the panel that owns the detail. The new **Focus pair** panel reads the saved screening report and names the best pair for the selected symbol. It shows beta, half-life, BH q and EG p, and it says when the saved window has no pair for that symbol. Its button moves focus to the same row in the pair table. The topbar now has a paper stamp with `paper / no orders`, and every dashboard section has a number. The layout wraps at 360 px, and the health band uses two columns. The walk-forward panel still has the window timeline, the drawdown of the stitched out-of-sample sequence, the positive-window share, the longest losing run, the worst window, the 5x cost survival strip and the cost hurdle. The scrollable tables take keyboard focus and the chart has a screen-reader label. The zip contains `pares.exe`, the dashboard assets, the default configuration and the license. Unzip it and run `pares.exe serve` from that folder; the dashboard uses the bundled `web/` and `config.default/`. Check my setup shows the installed version, the latest release, the data quality state, the saved walk-forward windows and their latest out-of-sample day, the saved screen, the latest candle and one next step. It reads saved data only, shows the paper mode, and fails when live mode is on. It is unsigned, so SmartScreen may warn.

The coverage calendar shows one cell per UTC day for the selected symbol and market. A full bar means 24 hourly bars, a short bar means 1 to 23, and a dashed cell means none. The table gives every date and its bar count to a screen reader. A missing day stays missing: the calendar never fills a price.

## Setup score

The Data health band shows one number, `5/5`, for five saved facts: the quality report passes, the latest candle is fresh, a walk-forward study is saved, a screen report is saved, and the paper lock is on. A gap is a gap, not a zero. The line under the number names the first gap, for example `first gap: fresh candle`. **Check my setup** shows the same score and the same first gap, so the two screens agree. The score reads the payloads the page already fetched and adds no request.

## Data health

Four cells sit above the charts: data quality, latest candle, walk-forward out-of-sample and saved screen. Each cell states a value and a plain word (`pass`, `stale`, `missing` or `unavailable`), so colour is not the only signal. Each cell opens the panel that owns the detail. The band reads the payloads the page already fetched; it adds no request. A missing value stays missing. At 640 px and narrower the band uses two columns.

## Evidence verdict

The first block in the walk-forward panel answers one question before the chart: does the saved evidence hold? It counts the windows above zero at 1× cost and the windows that stay above zero at 5× cost. More than half must pass on both counts to say `evidence holds`. If the 1× count fails, it says `no edge`. If the 1× count passes but the 5× count fails, it says `cost fragile`. A missing 5× bill says `cost unknown`, and fewer than five saved windows says `thin sample`. The block names the counts and keeps a text state, so colour is not the only signal. It reads the payload the panel already fetched and adds no request.

## Focus pair

The focus panel uses the selected symbol and the latest saved screen report. It prefers a pair that passed every stage, then the lowest BH q. A pair that did not pass says `watch`, not `shortlist`. The panel reads no new file and runs no screen. The full pair table stays the source of truth. **Show in table** scrolls to the row and puts keyboard focus on it. A missing report, a symbol with no pair and a failed API call each have their own state. None of them leaves an empty box.

The dashboard is flat: solid rules, no gradient and no card shadow. At 360 px the topbar wraps, the focus stats use two columns, the chart is shorter and the focus button is full width. The page has no horizontal scroll; wide tables scroll inside their own box.

## Run from source

Requires Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
uv run pares backfill --from 2023-01-01 --timeframe 1h
uv run pares verify-data
uv run pares instruments
uv run pares serve
```

The dashboard runs at `http://127.0.0.1:8088`. The walk-forward panel has a chart and a table with one row per window, so the exact net, profit factor and trade count stay readable. The chart and the table show the same windows at 1x cost and at 5x fee and slippage, so a fragile edge is visible before it is trusted. A second table splits fees, slippage, funding and total cost by symbol. Each pair trade gives half of its bill to each leg, so the panel shows which symbols carry the cost without a second cost model.
 The cost table shows the net result of each symbol for each leg. The walk-forward panel shows the best and worst symbols by net result, with win rate and leg count. Each leg carries half of its pair result. The panel also warns when a symbol breaks its prior worst window: it checks the newest window against every earlier window and names both values. The cost table shows each symbol's longest losing streak, and the header names the sample gate when the study failed it. The server rejects a Host header that is not loopback unless the address is allowed by `--allow-remote`; a wildcard bind accepts IP-literal hosts but not domain names. A reverse proxy that keeps its own domain in Host needs `--public-host`. `uv run pytest` runs the test suite and `uv run ruff check .` runs the lint gate. `uv run pares --help` lists the `backfill`, `verify-data`, `instruments`, `screen`, `stability`, `walkforward`, `positive-control`, `serve`, `evidence` and `carry` commands. `uv run pares --version` prints the release version.

`positive-control` accepts `--beta`, `--half-life`, `--is-days`, `--kill`, `--no-kill`, `--oos-days`, `--seed`, `--spread-sd`, `--step-days` and `--windows`. `stability` accepts `--grid`, `--no-grid`, `--null-reps`, `--output`, `--placebo-reps`, `--power-pair`, `--power-reps`, `--report`, `--seed`, `--step` and `--windows`. `walkforward` adds `--bootstrap-block-days`, `--bootstrap-reps`, `--cost-scale`, `--is-days`, `--kill`, `--no-kill`, `--null-reps`, `--oos-days`, `--report`, `--seed`, `--step-days`, `--subuniverse` and `--windows`.

`backfill` is resumable. The lake and reports live in `data/`, outside git, so a clean checkout starts empty. `uv run pares screen --from 2023-01-01 --days 180` writes a screening report; `--no-universe-filter` runs without the liquidity filter for diagnosis. The `/api/screen` payload is cached for ten seconds, so a minute refresh does not re-read and reparse the same report.

## Coverage calendar

The calendar sits under the price chart and follows the selected symbol, market and range. One cell is one UTC day. The number is the day of the month; the bar is the share of the 24 hourly bars that exist. Complete, partial and missing days are named in the summary and in the cell label, so colour is not the only signal. The same saved bars feed the price chart, so the calendar adds no request. A missing day is drawn as missing, not as a zero price.

## Update check

`pares update-check` reads the latest public release from `https://api.github.com/repos/ezurinho/pares/releases/latest` and compares it with the installed version. The comparison is strict `vX.Y.Z`: a prerelease such as `v0.3.0-rc1` and a malformed tag are not treated as newer. The answer is cached for six hours under the user cache folder (`%LOCALAPPDATA%\pares` on Windows, `$XDG_CACHE_HOME/pares` elsewhere); `PARES_UPDATE_CACHE` points the cache at another file.

```bash
uv run pares update-check
uv run pares update-check --force
```

The dashboard runs the same check on page load and every **Check now** press. A newer tag adds a release-page link and a `git pull` step for a source checkout; the Windows build is downloaded from that page. If the feed is offline, the panel says the latest release was not checked and the rest of the dashboard keeps working. The setup check returns `current_version`, `latest_version`, `update_available`, `release_url` and `checked_at` in its JSON.

## Remove it

Stop the process and delete the extracted folder. The `data/` lake and any `config/` you created live there; there is no installer or service to remove.

## What it does not do

- It is paper-only. There is no live order path, and `live_enabled` cannot be turned on without explicit out-of-band approval.
- It does not claim an edge. The published walk-forward shows none, and the stability screen is in-sample only. See [the strategy review](docs/studies/strategy-review-2026-12-09.md).
- It does not invent missing data. A missing series is shown as missing, not filled with a synthetic price. The walk-forward gate fails closed when the lake does not cover the requested window; the current checkout has one day of spot bars and no perp or funding data.
- It does not provide investment advice.

The strategy rules, costs and universe are in `config/`; changing them changes the research result, not a live position.

## Flags

- `backfill`: `--timeframe`, `--from`, `--to`, `--markets`, `--symbols`, `--max-symbols`, `--funding`, `--no-funding`, `--venue`, `--config-dir`.
- `verify-data`: `--timeframe`, `--cross-venue`, `--no-cross-venue`, `--json`, `--config-dir`.
- `instruments`: `--venue`, `--config-dir`.
- `screen`: `--from`, `--days`, `--market`, `--venue`, `--min-corr`, `--fdr-q`, `--min-obs`, `--symbols`, `--exclude`, `--snapshot`, `--universe-filter`, `--no-universe-filter`, `--top`, `--save`, `--no-save`, `--config-dir`.
- `serve`: `--host`, `--port`, `--config-dir`, `--allow-remote`, `--public-host`.

To check a setup or a paper study, read [docs/VERIFY.md](docs/VERIFY.md).

Releases before round 47 were published by GitHub Actions. From round 47, ezurinho publishes each release.
