# Motor IA BTC

Motor IA BTC is a deterministic research runner for BTC strategy specifications, with a local registry and a browser view for people who want the numbers to come from code rather than from a model.

Release 1.0.53 (2026-12-14) carries `MotorIA-Registry.exe`, `MotorIA-1.0.53-windows-x64.zip`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. The zip contains the registry executable, a README and the license. Unzip it and run `MotorIA-Registry.exe`; it serves the local registry at `http://127.0.0.1:8787` and does not run a backtest. See [docs/VERIFY.md](docs/VERIFY.md) for the setup check, and the [release page](https://github.com/ezurinho/motor-ia-estrategias-btc/releases/tag/v1.0.53) for the download.

The 1.0.53 release splits the dashboard into 27 modules with one job each; `app.js` keeps the shell and the router. The server serves the scripts that `index.html` asks for, so a new module cannot 404 and leave the page on its skeleton. **Check my setup** has a **UI split** row with the count. The note action now opens **Events**, and the Runner and Compare pages fit at 360 px.

The 1.0.52 release adds a flat **Update** strip to the dashboard. It shows the installed release, the latest public release, a **Check now** button and a release-notes link. The answer is cached for six hours. A failed check says so and stays `unknown`; it never invents a version. In a source checkout the upgrade action copies the `git pull` command; the packaged app links to the release page and never replaces its own executable.

The 1.0.51 release adds a flat **Next step** strip above the cycle band. It names one action: review the first failed saved cycle gate, add the first run, or keep paper mode. The dashboard scripts now split by responsibility (`format.js`, `charts.js`, `overview.js`, `nextstep.js`), and `app.js` keeps only the shell and router. The 1.0.50 **One gate away** card stays: The large number counts the saved runs that block on exactly one gate. The card names the closest run, the gates that block it with `fail` or `no data`, and keeps the same rows in a text table. A run with no blocker is clear; a missing gate is not a pass. **Check my setup** adds a **One gate away** row and names the first blocker in the next step. The card uses saved runs only, stays flat and has no horizontal scroll at 360 px.

The 1.0.49 release adds a flat **Strategy readiness** card to Overview. It counts the strategies with at least one saved run that clears every gate, lists each strategy with its clear, blind and fail counts, and repeats the numbers in a text table. A strategy with no clear run is not ready. **Check my setup** adds a **Strategy readiness** row and names the no-clear-run state in the next step. The card uses saved runs only, keeps tabular numerals and stays inside 360 px with no horizontal scroll.

The 1.0.48 release adds a flat **Paper readiness** card to Overview. It counts the saved runs that clear every gate and the runs with a blind gate, and lists the latest runs with their pass and no-data counts. A gate with no data is not a pass. The same numbers stay in a text table. **Check my setup** adds a **Paper only** row; the card and the row do not add an order path. The card uses tabular numerals, a larger count and a narrow layout with no horizontal scroll at 360 px.

The 1.0.47 release adds a flat **Gate coverage** card to Overview. It counts pass, fail and no data for the twelve saved gates. A gate with no data is not a pass: gray means the registry has no result for that gate, not a zero. The card puts gates with a blind spot first and repeats every count in a text table. The setup check adds a **Gate data** row and names the selection cycle when a gate lacks data. The page header has a new eyebrow line and a ruled title block. The type is larger, the spacing is wider, the loading state is a flat skeleton, a skip link opens the content, the active navigation item has `aria-current`, and the actions form a two-column grid at narrow widths. The 360 px page has no horizontal scroll. The 1.0.46 release adds a flat `Shape` column to the Runs table and to each strategy's run table. Every line is the change from that run's first saved equity point, in percent, and all lines in one table share one y scale, so a shallow loss and a deep loss do not look the same. A run without two finite points shows a dash. Each row is now a keyboard stop: Enter or Space opens it, and the line has a screen-reader name. The setup check adds a `Storage` row that writes a temporary file in the database folder and reports `writable` or `read-only`. The dashboard groups runs by strategy once per load. The 1.0.45 release adds a flat `Month spread` card on Overview. It turns each saved monthly equity curve into month-over-month returns and pools them, so the chart shows the real spread of winning and losing months instead of one average. It reports the pooled median, the share of positive months, the best and the worst month, and a text table per run. The release also cuts the packaged exe by 305,905 bytes, from 10,011,602 to 9,705,697 bytes, with optimized bytecode and unused modules excluded. The 1.0.44 release adds a flat `Underwater time` card on Overview. It reads each saved monthly equity curve and counts the months below the prior high. It reports the longest episode, its depth and whether the run is still under water. It skips a run with fewer than two points. The 1.0.43 release adds a flat `Risk map` on Overview. Each dot is a saved run: net profit factor on the vertical axis and max drawdown on the horizontal axis. It skips a run with a missing number and keeps the break-even line at 1.00. The 1.0.42 release adds a flat `Why runs fail` chart. It counts saved runs where each gate failed; a gate that could not run is not counted. The setup check now reads the installed release from the registry and checks the GitHub release feed with a short timeout. This repo is private: set `GH_TOKEN` with read access to see the latest tag, or the check says `not checked` and names the missing token. It never invents a version. The 1.0.41 release adds a `Check my setup` screen and the registry age in days. The 1.0.39 release adds positive folds to the out-of-sample table by symbol. It counts the folds with real net R above zero and shows the share. The 1.0.38 release adds R/trade to the same table. It divides the real net R by the real trade count. The 1.0.37 release adds a flat out-of-sample result table by symbol. It adds each symbol's net R across every fold, its trades and its worst fold. The 1.0.36 release adds a plain verdict under the out-of-sample consistency strip. It states how many folds fell below a profit factor of 1.00 and names the worst fold with its test window. The 1.0.35 release adds the consistency strip. It shows how many folds beat a profit factor of 1.00, the total out-of-sample trades, and the worst and best fold. The 1.0.34 release adds a flat heatmap of walk-forward folds by symbol. Each cell is the real out-of-sample net R for that symbol in the fold window. A dash means the symbol had no close. The card does not show only the chosen config. The 1.0.32 release ranks the out-of-sample folds by net R. The best fold is first and losing folds stay red; each row keeps its profit factor and trade count. The 1.0.31 release adds an out-of-sample equity curve by fold. It totals the net R of each walk-forward fold in order. The final value is the result of the stitched test windows. An older cycle without R by fold shows the real fold profit factor in a flat strip instead; it does not invent equity. The 1.0.30 release adds `Export CSV` to the dashboard. It downloads the registered runs with their metrics and gate counts. The release also rejects a `metrics` or `costs` value that is not a JSON object with a clear 400. It also returns the same timestamp it stores for an event, and rejects a non-string event `type`, `actor` or `run_id` with a clear 400. The walk-forward card charts in-sample and out-of-sample profit factor for every fold; below-one out-of-sample folds stay red. The dashboard keeps the `made by ezur` line. The registry keeps a checkpoint valid when the case order changes.

The zip is the registry only. It does not contain `runner/`, `research/` or a frozen market cache, so the spec commands below need a source checkout.

## Screenshots

| Desktop 1440x900 | Narrow 360x800 | Setup check |
|---|---|---|
| ![registry desktop](docs/screenshots/registry-1440x900.png) | ![registry narrow](docs/screenshots/registry-360x800.png) | ![setup check](docs/screenshots/doctor-1440x900.png) |

The Runs table with the shared-scale equity sparkline is in [docs/screenshots/runs-sparkline-1440x900.png](docs/screenshots/runs-sparkline-1440x900.png). The Month spread card from a saved registry is in [docs/screenshots/month-spread-1440x900.png](docs/screenshots/month-spread-1440x900.png).

## Run a spec from a source checkout

```bash
python runner/run_strategy.py --spec runner/specs/btc-mom-5m-ema-12-48.json --sample
```

`--sample` runs a seeded synthetic 5m fixture. It proves the engine executes and is never evidence; its result goes to a temporary folder and cannot be registered. A market run reads the frozen cache and writes `runner/out/<id>-v<version>.json`.

## Market cache

The full check needs `research/cache/btc_5m.pkl`. The file is not in git because it is about 50 MB. Generate it from the public monthly klines:

```bash
python research/load_data.py
```

Source: `https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/5m/`. The script reads the monthly `BTCUSDT-5m-YYYY-MM.zip` files from 2020-01 through 2026-10. It writes 718,848 rows with UTC timestamps, no gaps and no duplicates. The columns are `ts`, `open`, `high`, `low`, `close`, `volume`, `quote_volume`, `count` and `taker_buy_volume`. Prices use USDT. The script needs `pandas` and `numpy`; the CI install uses the same major versions. A full check re-runs every registered backtest against this cache. The cache stays out of the repository, so a clean checkout must run the command before the full check.

Validate a spec without running the backtest:

```bash
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json --dry-run
```

Run the project checks (Node.js 22 is needed for the JavaScript syntax check):

```bash
python runner/verify_all.py --quick
```

`--quick` skips re-running the 19 registered backtests. Without it, the full check can take several minutes.

Open the local registry:

```bash
python app/server.py --port 8787
```

The registry starts at `http://127.0.0.1:8787`. `--allow-remote` binds a non-loopback host; the server has no authentication, so keep it local unless the network is trusted.

## Flags

The registry accepts `--port`, `--host`, `--allow-remote`, `--db`, `--version` and `--help`. Use `--db` to choose a different registry file. The runner accepts `--spec`, `--sample`, `--out`, `--cycle`, `--register`, `--dry-run`, `--quiet`, `--validation` and `--help`. The project check accepts `--quick` and `--help`. The full verification accepts `--quick`, `--report PATH` and `--help`; `--report` writes the check table as JSON to that path.

## Updates

The dashboard has a flat **Update** strip that names the installed and latest release, the last check time, a **Check now** button and a release-notes link. It reads the public release feed once per page load and caches the answer for six hours in the user cache directory; a failed read, a missing release or a malformed tag reports `unknown`. In a source checkout the only upgrade action is **Copy git pull** plus the release page. The packaged app links to the release page and never replaces its own executable.

## Remove it

Close the registry and delete the extracted folder. If the folder was read-only, the database is in `%LOCALAPPDATA%\MotorIA`; delete that too if the registry history is no longer needed.

## What it does not do

- It is paper-only research. There is no live order path, no broker connection and no position sizing for a real account.
- It does not let the model calculate metrics. The runner validates the spec, hashes the data, applies the gates and writes the result.
- It does not claim a working strategy. In the recorded audit, 0 of the 23 recorded runs passed every gate.
- The sample fixture is synthetic and must not be cited as market evidence.

Read the result's `missing_artifacts` before treating a verdict as complete. A gate that could not run stays `null`; it is not filled in.

Releases before round 47 were published by GitHub Actions. From round 47, ezurinho publishes each release.
