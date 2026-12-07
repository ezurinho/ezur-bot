<img src="frontend/public/logo.svg" width="56" height="56" alt="ezur bot" align="left" hspace="12" vspace="2" />

# ezur bot

[![CI](https://github.com/ezurinho/ezur-bot/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/ezurinho/ezur-bot/actions/workflows/ci.yml)

**Local algorithmic trading terminal.** The engine is deterministic, risk is
explicit, validation gates are versioned and execution is paper-only. The
display name is **ezur bot**; the technical prefix `EZUR_*` stays because
renaming it would break profiles, environment variables and installed tasks.


State lives in SQLite in WAL mode, and a web dashboard shows it. Strategy logic
is an interchangeable plugin: the infrastructure knows nothing about instruments
or entry rules.

- **Rejection counterfactual (CLI):** rerun with `--max-trades-per-day 0` or
  `--max-stop-ticks 0` and compare the `--out` files. That shows which signals
  the daily stop or the stop width blocked. Replaying each blocked signal from
  the saved ledger one by one is still pending.

**Status:** operational skeleton (Phase 1) with multi-session simulation and an
automatic validation verdict. The included strategy is an unvalidated
reference, not a market advantage.

## Fast boot

```bash
python -m pip install -r requirements.txt
cd frontend ; npm install ; npm run build ; cd ..
python run.py --help        # flags and defaults, without starting the server
python run.py --profile profiles/demo
python run.py
```

With the operating profile (real data, paper execution) and its own startup
script:

```bash
start_paper.bat          # or: EZUR_PROFILE_DIR=profiles/okx python run.py
python -m server.paper --profile profiles/okx # the account, also with the bot stopped
```

The account lives in `profiles/okx/terminal.db`, not in the process. Stopping
and starting does not erase history, and each closed operation is inserted only
once even when the backfill sees it again.

The dashboard starts at `http://127.0.0.1:8765`. The engine starts **on its own**
(`auto_start`): it consumes the feed and evaluates the strategy without
intervention. With `"auto_start": false` in the profile it stays `idle` until
`POST /api/bot/start`.

### Boot on login (Windows)

Task `ezur-paper` launches `start_paper.bat` 30 s after you sign in. The server
runs under `pythonw` with no window, and the `.bat` console closes when it
exits; the engine starts only if the profile has `auto_start` enabled. The task
lives in Task Scheduler, outside the repo, so moving the folder or reinstalling
Windows loses it. Recreate it from the current copy without editing paths by
hand:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1
```

Add `-Borrar` to remove it. The windowless startup output stays in
`data\run\start_paper.log` (decisions) and `data\run\engine.log` (engine).

With synthetic data and the reference strategy:

```bash
EZUR_PROFILE_DIR=profiles/demo python run.py          # Windows: $env:EZUR_PROFILE_DIR="profiles/demo"
```

## Windows download

GitHub Releases carries `ezur.exe`, `SHA256SUMS.txt` and the release notes. It
is a single-file PyInstaller build: download `ezur.exe` and run it directly,
with no zip and no sidecar files. On first start it copies the dashboard, the
gates contract and the default profiles to `%LOCALAPPDATA%\ezur`; settings,
logs and the paper database stay there across upgrades. The app opens a local
WebView2 window and needs Windows 10 or 11 with WebView2 (included in current
Windows builds). It is unsigned, so SmartScreen may warn; verify the download
against `SHA256SUMS.txt`. The app is paper-only and never places real orders.

### Upgrade and rollback

The update check only checks and stays disabled without `EZUR_UPDATE_URL`; it
never downloads or replaces the executable. To upgrade, close the app, replace
`ezur.exe`, and keep `%LOCALAPPDATA%\ezur` (it holds the registry, paper state,
settings and logs). The embedded demo profile is only a first-run default; it
never overwrites an existing active profile. Check the release against
`SHA256SUMS.txt` before opening it.

To roll back, keep the previous `ezur.exe` or download the previous release;
both use the same per-user folder. Database migrations are one-way: if the
newer build changed the schema, restore the backup taken before the first
start. The maintainer's rollback is to mark the bad GitHub release as a
pre-release, restore the previous asset set, and keep the update manifest
(when one is configured) on the previous version.

## Desktop app (.exe)

A native WebView2 window over the same local server. The engine, risk and
strategies do not change: `desktop.py` starts the same `server.main:app`.

```bat
python -m pip install -r requirements.txt pyinstaller pywebview
cd frontend ; npm run build ; cd ..
python installer\make_icon.py
pyinstaller installer\ezur.spec --noconfirm --distpath dist_exe --workpath .build\pyi
dist_exe\ezur.exe
```

`desktop.py` starts `server.main:app` on a free loopback port, waits for
`/api/health`, and opens the window. Before importing the server it prepares
`%LOCALAPPDATA%\ezur` from the one-file bundle, so `frontend/dist`, `data/` and
`profiles/` resolve from the per-user folder rather than the temporary
PyInstaller directory.

| Piece | What it does |
|---|---|
| `desktop.py` | launcher: server thread + window; `--self-test`, `--no-window`, `--port` |
| `installer/ezur.spec` | PyInstaller **onefile**; embeds the UI, default profiles and gates contract |
| `installer/make_icon.py` | generates `ezur.ico` from the logo at 7 sizes |
| `installer/ezur.iss` | optional Inno Setup, per-user install in `%LOCALAPPDATA%\ezur` |

Logs live in `%LOCALAPPDATA%\ezur\logs\desktop.log`. A windowed build has no
console, so `sys.stdout` and `sys.stderr` are redirected there and a traceback
is not lost. UI preferences (theme, accent, chart type) persist in
`%LOCALAPPDATA%\ezur\webview` because the window starts with
`private_mode=False`.

The embedded default is the `demo` profile (reference strategy, simulated
data), so a first run starts with something to evaluate. Without it,
`strategy.id = "null"` would leave Resume with nothing to do.

Optional installer (requires Inno Setup 6):

```bat
winget install --id JRSoftware.InnoSetup -e
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\ezur.iss
```

`winget` installs Inno Setup per user under `%LOCALAPPDATA%\Programs`; a
machine-wide install uses `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`.
It leaves `dist_installer\ezur-setup-0.1.9.exe`. Neither the installer nor the
exe is signed: Windows SmartScreen may warn, and some antivirus products flag
the PyInstaller bootloader. Distributing outside your own machine needs a code
signing certificate.

## New version notice

`GET /api/update` compares the installed version with a JSON manifest and the UI
shows the result on a chip next to the theme selector. It checks and notifies;
**it does not download or execute anything**. Hot-replacing the `.exe` without a
signature is exactly what antivirus software should flag, so installing is
still your decision.

Without a configured channel it makes no network request: the chip only shows
the version. To enable it, publish this JSON where the app can read it (a GitHub
release, your server, a shared folder) and point the environment variable at it:

```json
{"version": "0.2.0", "url": "https://.../ezur-setup-0.2.0.exe", "notes": "fixes X"}
```

```bat
set EZUR_UPDATE_URL=https://updates.example.com/ezur/update.json
ezur.exe
```

`EZUR_UPDATE_CHECK=0` turns it off. The response is cached for six hours and
errors for two minutes, so reloading the page does not hammer the network. You
can also check without opening the window:

```bat
ezur.exe --check-update
```

## Multi-session simulation

```bash
python -m server.simulation --days 60 --bars 390 --out reports/backtest/simulation-60d.json
```

Run the real engine over deterministic synthetic sessions and write complete
statistics: global, by instrument, by hour, by day of the week, by month and the
equity curve. It verifies the infrastructure; synthetic data does not validate
profitability.

## Commands

| Command | What it does |
|---|---|
| `python -m pytest` | Backend suite |
| `python -m server.paper --profile profiles/okx` | Paper account: win or lose, without starting the server |
| `docs/ESTUDIO-2026-11-24.md` | What the evidence says about trading bots with LLM, own measurement and qualification |
| `docs/REVIEW-2026-11-26.md` | Comprehensive review: evidence, qualification, external comparison and prioritized improvements |
| `cd frontend && npm run test` | Component suite |
| `cd frontend && npm run build` | `tsc --noEmit` + Vite build |
| `python -m server.simulation --days 20` | Multi-session simulation |
| `python -m server.funnel` | Ledger evaluation funnel |
| `python -m server.walkforward` | Windows W1–W6 on a parameter grid |
| `python -m server.experiments` | Experiment ledger with verdicts |
| `python -m server.diagnostics` | SQLite diagnostics read-only; with `--profile` use `profiles/<profile>/terminal.db` and add drawdown and hard stop; `--strict` outputs 1 if something doesn't add up |
| `python -m server.reset --dry-run` | Previews the operational reset |
| `python -m server.reset --yes` | Archives state and leaves everything clean |
| `python -m server.promotion --evidence bt.json --stress bt2x.json --cycle ciclo.json` | Decides if a configuration can operate (exits 1 if not) |
| `python -m server.equity --profile profiles/okx` | Compare the saved curve with the book; `--apply` rebuilds it with previous copy; `--reset-peak` resumes after a hard stop, with copy and event |

## Structure

```text
server/
  engine.py candle cycle, session, control, recovery
  snapshot.py contract agnostic v1
  schemas.py       Pydantic contract for the snapshot
  risk.py authorization and sizing
  execution.py     fills, brackets, ambiguous bars
  db.py            Store SQLite WAL
  simulation.py multi-session simulation
  stats.py descriptive metrics
  gates.py validation gates as data + verdict
  stress.py G8 (costs ×2) and G2 (determinism) by re-execution
  integrity.py     G1/G3/G14: validator + reproducible hash
  confirmatory.py  holdout sealing (once only)
  experiments.py   JSONL experiment ledger
  diagnostics.py read-only SQLite inspection
  reset.py         operational reset with backup
  strategy/ ← only place with strategy logic
    base.py        BaseStrategy contract
    registry.py resolution by id
    null_strategy.py
    reference.py   unvalidated reference
    donchian.py    channel breakout (unvalidated)
    fade.py mean reversion (unvalidated)
    indicators.py  sma, stdev, atr, highest, lowest
  market/feeds, CSV, sessions, instruments, synthetic
frontend/src/      React 18 + TypeScript + Lightweight Charts
docs/ architecture, plugins, UI, protocol, operation, competition
```

## Rules that the code enforces

- No asset name in `server/` (except `server/market/`) or
  `frontend/src/`: checked by `tests/test_no_hardcoded_instruments.py`.
- The strategy knows nothing about the database, engine, API or execution.
- A signal is executed only once; there is no second entry with an open position.
- A closed operation is saved only once: partial unique index per signal.
- The equity curve is reconstructed from the book and matches the paper account.
- The stop is mandatory: without `stop_price` there is no valid signal.
- When a candle touches both stop and target, the stop wins, with an auditable diagnosis.
- LIVE requires an implemented adapter + `live_enabled` + explicit confirmation.
- A zone or marker with an unknown `kind` is discarded and logged.
- Hourly and daily breakdowns use the session time zone, not UTC.
- A finished replay leaves the engine at `stopped`; it does not pretend to keep running.
- The strategy timeframe (`strategy.timeframe`) comes from the engine, not the chart:
  it groups the 1 m feed into closed 5, 15 or 30 m candles before evaluating, the
  open candle does not count and the snapshot publishes the frame in use.

## The promotion gate

Winning a backtest proves nothing. Before operating, a configuration must pass
the same standards as the study:

| Criterion | Threshold |
|---|---|
| Out-of-sample PF | > 1 |
| Out-of-sample trades | >= 100 |
| Weighted cost per operation (total fees / total risk) | < 0.25 R |
| PF with double cost | > 1 |
| PBO of your selection cycle | <= 0.2 |

```bash
python -m server.promotion --config profiles/okx/config.json --evidence bt.json --stress bt-2x.json --cycle CYCLE-BOT-1D.json
```

The run must declare `strategy`, `candidate` and `inputs.dataset.dataset_id`;
the gate rejects an artifact from another strategy, another source, or with no
candidate, even if its PBO/DSR looks good. The cost is measured with the
commission and the `tick_value` of the profile that will operate: `--config` is
mandatory, and evidence that does not declare its execution model does not pass
that criterion. The number that decides is the **weighted** one (total fees /
total risk), measured on the same out-of-sample stretch as the PF. The simple
average per operation (fees/risk) is published as a distribution (median, p90,
p99) and approves nothing. The command exits 1 when the configuration is not
promoted. The cycle also publishes `random_entries` alongside PBO/DSR: a
comparison with random entries using the same stop, target, size, number of
trades and entry filters. It is informational, not a gate: it does not simulate
sequence-dependent counting brakes. In the profile, `"promotion": {"required": true,
"evidence": "...", "stress_evidence": "...", "cycle": "..."}` with
`"mode": "block"` prevents starting, both through `auto_start` and by hand;
with `"mode": "reduce"` the bot starts but multiplies effective risk by
`size_factor` and records an event with the criteria that failed. The reduction
is not written to `config.json`: the configured value is retained and Settings
shows the effective one. Off by default: turning it on is a decision for the
profile.

## Books that balance

- `python -m server.equity --profile profiles/okx` shows the difference between
  the saved curve and the book; `--apply` rewrites it with a previous copy. It is
  idempotent: two passes leave the same result.
- The day counter is rebuilt at startup from operations closed within the
  current session: a restart does not carry over yesterday's limit.
- With `soft_brakes` the brakes cut size instead of closing the door: 100%
  up to half the drawdown limit, 25% at the limit and at double the hard stop.
  The losing streak is halved; the daily limit is still a wall.

## What is measured and what is not

| Fact | Evidence |
|---|---|
| Deterministic engine | Same dataset ⇒ same backtest hash |
| Snapshot conforms to the contract | Backend and frontend suites, clean `tsc` and Vite build |
| Complete pipeline with real trades | `reports/backtest/simulation-180d.json` |
| No parameter grid is saved | `reports/backtest/walkforward-reference.json` (6 combinations × 3 windows, all negative) |
| Profitable reference strategy | **No.** Automatic verdict: REJECTED |
| Active 15 m profile (`reference`, stop 10 ATR) | 109 ops OOS, PF 1.068, cost 0.047 R; rejected by PBO 0.782, DSR 0.0006 and stress 0.7606 (`CYCLE-BOT-15M`) |
| Reproducible verdict | `GET /api/validation` evaluates G4–G13 and names what is not measurable |
| Costs, determinism and integrity measured | G8, G2 and G1/G3/G14 are re-executed, not estimated |
| Only open door in a backtest | H1-H5 (sealed holdout), by design |

See `docs/INVESTIGACION_COMPETENCIA.md` for the comparison measured with
Freqtrade, Nautilus, LEAN and others, `docs/UI.md` for the visual system,
`docs/ESTRATEGIA_REFERENCIA.md` for numbers and why it doesn't count as an
advantage, `docs/COMO_ESCRIBIR_UNA_ESTRATEGIA.md` for the plugin contract,
`docs/PROTOCOLO_BACKTEST.md` for the gates, `docs/OPERACION.md` for day-to-day
operation and `docs/DECISIONES.md` for what remains to be decided before Phase 4.
`docs/INFORME_NOCHE_2026-11-23.md` covers the session of November 22–23:
measured numbers, comparison of strategies and why none are approved.

## Next

1. Close the 7 ADRs in `docs/DECISIONES.md` (the code's default values are
   already documented there, so closing each ADR means confirming them).
2. Real data and cost reconciliation (Phase 2).
3. Write the candidate strategy in `server/strategy/` and validate it with the
   gate protocol before risking capital.

## Pieces taken from other projects

`docs/INVESTIGACION_IA_TRADING.md` compares 33 repositories with real data from
GitHub, papers and documentation. Two pieces already in the code came from
there, among others: the drawdown keeper over a capital spike (lesson from
Freqtrade) and the experiment ledger hash chain (lesson from ai-hedge-fund).

## Real data

```bash
EZUR_PROFILE_DIR=profiles/okx python run.py    # Windows: $env:EZUR_PROFILE_DIR="profiles/okx"
```

BTC-USDT 1 minute candles from the OKX public API, no keys and no broker:
paper trading with real prices, 4-hour backfill and polling every 5 seconds.
The chart redraws when a new candle arrives. See `docs/OPERACION.md`.

![Start with real data](docs/img/live-dashboard.png)
![Candlestick chart by OKX](docs/img/live-chart.png)

## Long data (Binance Vision)

The OKX API gives 600 candles; validating a daily trend takes years. Binance
Vision Builder downloads monthly files, always revalidates their `.CHECKSUM`,
writes the bot CSV and leaves a manifest with URLs, hashes and coverage. The
schema is in [`docs/ADR-0.2-MANIFIESTO.md`](docs/ADR-0.2-MANIFIESTO.md).

```bash
python -m server.market.vision_builder \
    --market spot --symbol BTCUSDT --start 2020-01 --end 2026-10 \
    --out data/vision/BTC-USDT.spot.1m.csv \
    --manifest data/vision/BTC-USDT.spot.1m.manifest.json \
    --cache data/vision
python -m server.backtest --dataset data/vision/BTC-USDT.spot.1m.1D.csv \
    --config config/okx-daily.json --strategy donchian \
    --params '{"channel":40,"atr_period":14,"stop_atr":1.5,"rr":2.0}' --gates
```

`data.provider=vision` only activates this builder; the live feed and the engine
do not change, and `simulated` remains the default. The manifest declares
`rolls: []` and the funding state (`not_included` for UM/quarterly,
`not_applicable` for spot): continuous quarterly and funding are later phases,
not simulated here.

`config/okx-daily.json` is the **validation** profile, not the operating one:
same instrument, capital 1 M so that 1% risk gives real units, `tick_value` 0.01
(the price of a tick; 1e-05 leaves the size capped at 300 units and closes
nothing), `max_stop_ticks` without a stop and the drawdown brake disabled. With
`profiles/okx/config.json` the same command returns **1 trade**: the 40,000 tick
stop rejects 180 of the 181 daily signals and the 5% brake stops the series
after the first loss. The operating profile is not touched; changing it would
change live sizing.

Measured on 2026-11-24: **3.591.915 1 m candles** (2020-01-01 → 2026-10-31) and
**2,496 daily candles**, with no missing day. Donchian over that history,
commission 5 bp per side, 1% risk:

| Channel | Ops | Win rate | PF | Expectancy | DD | Verdict |
|---|---|---|---|---|---|---|
| 20 | 117 | 37,6 % | 1,142 | +0,097 R | 7,84 % | REJECTED |
| 40 | 88 | 37,5 % | 1,138 | +0,096 R | 10,65 % | REJECTED |
| 60 | 70 | 40,0 % | 1,253 | +0,173 R | 6,04 % | REJECTED |

The trend exists (PF > 1.1 and positive P&L in all three channels), but it fails
G5/G6, G9/G10 (without the five best operations the result is negative) and G11
(the 80 % CI of expectancy touches zero). **Positive is not the same as
distinguishable from noise**, and it matches the laboratory: t = 1.66 versus 3.0.

A daily backtest with the operating profile as it stands measures the setup, not
the strategy: `max_stop_ticks` (40,000 ticks = $400) rejects every daily stop,
the 5% drawdown keeper stops the series after the first loss, and `tick_value`
(1e-05 with tick 0.01 and 1 unit = 1 BTC) caps size at 300 units. The validation
profile is in `config/okx-daily.json` and does not touch the operating profiles.

### 15 m and 1 h: how much does it cost to operate

Same window (2025-01 → 2026-10, 963,360 1 m candles), default parameters for
each strategy, one operation per day as a limit, 5 bp per side. In parentheses,
the same run with zero commission: the difference is the cost.

| Frame | reference | donchian | fade | cost per operation |
|---|---|---|---|---|
| 1 h | −0,139 (+0,059) | −0,046 (+0,061) | −0,222 (−0,091) | 0,08–0,13 R |
| 15 m | −0,232 (−0,036) | −0,367 (−0,111) | −0,364 (−0,067) | 0,20–0,30 R |
| 1 m | −1,548 (+0,061) | −2,379 (+0,058) | −2,491 (+0,027) | 1,6–2,5 R |

The cost drops twenty-fold from 1 m to 1 h, as expected: a fixed commission
weighs less the wider the stop. These figures are nominal (fees / operations /
budget), the unit of that measurement; the current gate uses real weighted risk,
which with tight stops can be several times larger. But **the signal does not
appear**: with no commission the three intraday frames sit between −0.11 and
+0.06 R, and the positive result at 1 m is an artifact of the cap: one operation
a day, the first. Only the daily frame gives positive net expectancy (+0.096 R
with the 2,496 candles).

Intraday, the problem is not only the cost: there is no margin to pay it. Moving
up a timeframe makes trading cheaper; it does not create signal.

### 15 m with a wide stop: the candidate that almost passed

Changing the frame to 15 m and leaving the stop at 10 ATR (target 1 R) on
`data/BTC_15m_2025.csv` (64,224 candles) gives the best result measured so far:
233 operations, 56.7% win rate, PF 1.204 and +0.092 R per operation. Out of
sample, 105 operations, PF 1.308, cost 0.049 R and PF 1.184 with double cost.

The gate rejects it in two places: G5 (PF < 1.25 and expectancy < 0.10 R) and
the PBO of its 15 m cycle (0.441 > 0.2). The histogram explains why: the whole
result is two bars, +0.95 R and −1.03 R, a 1:1 bet with 56.7% correct when the
break-even rate is 52.6%. With 233 trades that is z ≈ 1.4, not an advantage.
`config/okx-15m-paper-regime.json` preserves that historic run. The active
profile no longer uses that evidence: its 109 OOS run has PF 1.068 and remains
rejected by PBO 0.782, DSR 0.0006 and stress 0.7606. It is not blocked: use
`"mode": "reduce"` and start on paper at 25% risk (0.0625%).

The other new brake, `risk.min_stop_ticks`, rejects signals whose stop is too
close to the entry. At 1 m the PF rises from 0.476 to 0.512 and cuts the worst
streak from 27 to 11 consecutive losses, but the gross filter ($474) does not
pay its commissions ($140,209): the minimum does not rescue the 1 m frame. See
`docs/MEDICIONES.md`.

### Aggressive profile

`config/agresivo.json` (enable it with `cp config/agresivo.json
profiles/aggressive/config.json`): 5% per operation, stop 3×ATR, no drawdown or
streak brake, up to 50 operations per day and 1,000 units. Measured on the 2,496
daily candles with 5 bp per side:

| Stop | Risk | Ops | Win rate | PF | Expectancy | P&L | DD |
|---|---|---|---|---|---|---|---|
| 1,2 ATR | 5 % | 131 | 35,1 % | 0,96 | +0,02 R | −203.597 | 80,3 % |
| 3,0 ATR | 5 % | 45 | 51,1 % | 1,79 | +0,52 R | +1.793.957 | 42,9 % |
| 3,0 ATR | 2 % | 45 | 51,1 % | 1,88 | +0,52 R | +469.868 | 9,9 % |

The wide stop is what moves the result: Donchian goes from 35% to 51% correct
and from PF 0.96 to 1.79, because it lets the trend breathe instead of getting
stopped out by noise. But 45 operations do not reach the minimum of 80 (G4) and
5% risk takes drawdown to 43% (G6): the verdict is still REJECTED. At 2%,
drawdown falls to 10% without changing expectancy per operation.

With 25,000 capital the profile cannot open a single unit: a daily stop of 3 ATR
is worth about $2,000 and one unit is 1 BTC, so the profile uses 1 M. Operating
BTC with 25,000 would require fractional size, which the engine does not model.

### Judging a run: out of sample, rejections and JSON

```bash
python -m server.backtest --dataset data/BTC_1h_2025.csv \
    --config config/okx-daily.json --strategy donchian \
    --params '{"channel":20,"atr_period":14,"stop_atr":1.2,"rr":2.0}' \
    --split 2026-01-01 --gates --out .build/1h-donchian.json
```

`--split` closes on a date and measures in and out of sample separately, with
the degradation between them; without it, any PF is in-sample. `--from` and
`--to` narrow the window (ISO dates, `--to` excluded) without copying the CSV:
`--from 2025-01-01 --to 2026-01-01` measures only 2025. `--max-stop-ticks 0`
removes the profile's stop limit and `--max-trades-per-day 0` removes the daily
stop: the second run shows which signals the first one discarded. `--out` saves
the whole run (dataset identity, configuration hash, metrics, gates and
diagnosis) so two results can be compared without rerunning.

The `rechazos` line explains why a run gives few operations: for example, 688
signals were blocked by the daily limit and 340 because a position was already
open; the strategy did see opportunities. And `coste` translates commissions
into R per trade, the figure that decides whether a framework is viable.

## Thresholds: one file

`config/gates.json` is the only source. It is read by the bot (`server/gates.py`)
and the strategy engine (`runner/gates.py`), and each side has a test that fails
if its code stops reading it or if the document does not match what it expects.
Changing `min_profit_factor` once changes it in both, instead of letting a
verdict depend on which copy you remembered to update.

## Profile calendar

The engine decides the session with `server/timeutil.py` and, when the profile
declares a calendar, with `server/market/sessions.py`: holidays and early
closes are data, not code. Without a `calendar` block everything behaves as
before (this is what a 24/7 profile such as `profiles/okx` uses).

```json
"calendar": {
  "holidays": ["2026-12-25"],
  "early_closes": { "2026-11-27": "13:00" }
}
```

Dates and times are read in the `session_template` zone, and the date of each
entry is the day the session opens: in a night session, the holiday or early
close is declared on the opening date, not on the calendar day it ends. A
holiday does not open, and an early close brings forward the end of the session
and its summary; the engine does not wait for the normal closing time to close
the window. An early close anchors to the window (also in a night session); if
the time does not fall inside it, normal closing is used instead of inventing an
impossible window.

## Bot and engine, one control

The strategy engine stays in its own tree because it needs pandas and its own
venv; putting it in the .exe would multiply the installer and duplicate the
engine. What joins them is the command: a bot command discovers it, runs it and
saves each verdict in `data/research/runs.jsonl`.

```bash
python -m server.research --seeds     # families never measured
python -m server.research --generate  # variants of the seed specs
python -m server.research --list      # specs and status
python -m server.research --once      # the next pending one
python -m server.research --loop      # keep searching while the bot runs
python -m server.research --report # what it has found, by family and framework
python -m server.research --cycle # measures selection cycle (PBO, DSR, MinBTL, WFA)
python -m server.research --rank # which spec is closest to passing
python -m server.research --vault     # browsable Markdown memory
python -m server.research --vault-lint # broken links and orphaned notes
```

`--seeds` writes three new seeds inheriting risk, costs and validation from a
real engine spec, starting at `config/research_seeds.json`. No strategy is
named in `server/`, the same as with thresholds: z-score reversal at 1 h and
4 h, and opening range breakout at 5 m. The trend has six seeds and ninety-six
variants without passing the filter; trying the opposite side or another
pattern is not more of the same.

Two engine limits worth knowing before sowing: `orb_session` closes the session
at 96 fixed bars (at 1 hour that would be four days, so it is measured at 5 m
with the first time as the range) and pandas 3 rejects the `15m`/`30m` aliases
even though the schema supports them, so any minute frame except 5 m breaks when
resampling.

`--generate` sweeps the parameters each spec declares (`N` 20/40/60, `atr_k`
1,2/2,0/3,0 and `tp_r` 2/4) and writes the candidates to
`data/research/specs`. It only sweeps what is declared (a spec without `N` does
not get an invented one), discards the combination identical to the seed and
does not duplicate anything when the command is repeated. The six seeds produce
96 candidates.

Each spec is identified by its JSON fingerprint, so restarting the loop does not
repeat what has already been measured; one failure does not mark the spec as
measured, and three failures in a row stop the loop to avoid burning time. The
engine path comes from `EZUR_RESEARCH_HOME` (or the default location) and its
interpreter from `EZUR_RESEARCH_PYTHON` or the engine's own venv.

They share three contracts: the threshold file, the `data/*.csv` both read and
the verdict ledger.

`--report` reads that ledger and answers the only question that matters when the
loop runs for hours: how many specs were measured per family and framework, how
many passed and which ones. Without it, a hundred runs are a hundred lines.

`--cycle` attacks the root of that problem: PBO, DSR, MinBTL and WFA are not
properties of a backtest but of a **selection**, and the engine leaves them null
in a standalone run. Its `selection_cycle` calculates them over a universe of
neighbors and writes JSON the runner knows how to consume; the bot launches it
from `--cycle` (by default on the best spec in the ranking), saves it in
`data/research/cycles` and passes it explicitly with `--validation`, so one
family's cycle does not judge another just because it is the most recent file in
the directory.

`--rank` orders artifacts by proximity to passing: gates passed and, where
equal, how much the closest one missed as a fraction of its threshold. It is
triage, not a probability (each gate measures something else), and it avoids
rereading sixty-nine rejections by hand to decide what to inspect first.

Before ordering, audit the gates: one that gives the same value for every spec
distinguishes nothing and stays outside the margin (it is still shown, marked as
suspicious). In this engine, PBO, DSR, CPCV and WFA come from the selection
cycle (its own `note` says so), so they arrive identical for every spec and
cannot order any of them. `--rank` shows which ones it leaves out and why.

`--vault` goes one step further: every engine artifact becomes a linked Markdown
note with figures, failed gates and their values and thresholds, and provenance,
grouped by family, frame and day. The idea is a second Obsidian-like brain (the
pattern of [claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian): Markdown you own, links between notes and a
health check), applied to what this bot already measures. The vault is generated
from the engine's JSON, so it invents no figure, and `--vault-lint` warns about
broken links and orphaned notes before the wiki gets messy.

## Alerts

Alerts are always saved to `data/alerts.jsonl` and notified on Windows; if a URL
is configured they are **also** sent as JSON to a webhook, on a separate thread
and without blocking the engine. Deduplication does not apply to `system` and
`feed` transitions, so a repeated crash or recovery is not missed. They include
position openings and closings and a daily summary. They can be read at
`GET /api/alerts`. Off by default.

The watchdog can also send a **dead-man** heartbeat to an external endpoint: one
`GET` every `alerts.deadman_interval_s` (60 s by default) to
`alerts.deadman_url` (or `EZUR_DEADMAN_URL`). It is independent of
`alerts.enabled`: it exists so a downed computer or network does not go silent,
and the external service notifies you when pings stop arriving. No URL, no
traffic. The URL carries the token and is not published in the snapshot.

## Laboratory

```bash
python -m server.datasets pull --config profiles/okx/config.json --bars 600 --out data/BTC_1m.csv
```

In the panel: **Advanced → Laboratory**. Choose a dataset, run one strategy or
compare all; each row brings its verdict and the gates it fails. None of this
touches the engine that is operating.

## Interface

Dark HUD with a single accent, tabular figures and three custom meters: equity
curve, sparkline per KPI and limit usage arcs. Everything is hand-drawn in SVG
except the two candlestick charts (`lightweight-charts`). See `docs/UI.md`.

Two densities over the same snapshot: **Basic** (four views, phrases instead of
codes, money instead of R) and **Advanced** (the seven views, phases, metrics,
gates and console). The switch is on the HUD and is remembered.

| Basic | Layered graphic | Laboratory |
|---|---|---|
| ![Basic Home](docs/img/basic-home.png) | ![](docs/img/chart-layers.png)Chart | ![Laboratory](docs/img/lab.png) |

## Three strategies, one engine

The repository ships three plugins with incompatible logic. None of them is
touched outside `server/strategy/`: the engine, snapshot, API and interface do
not know which one is running.

| Strategy | Ops | WR % | PF | Exp R | Net P&L | DD | Worst streak | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `reference` | 180 | 40.0 | 0.372 | -0.558 | -1526.5 | 1570.62 | 10 | REJECTED |
| `donchian` | 180 | 27.8 | 0.271 | -0.776 | -1998.18 | 1998.18 | 12 | REJECTED |
| `fade` | 180 | 19.4 | 0.122 | -0.9 | -1910.5 | 1919.65 | 19 | REJECTED |

Simulation of 60 sessions × 390 synthetic candles, sized by risk (up to 5 units
per operation). Reproduce with
`python -m server.simulation --days 60 --bars 390 --strategy <id>`.

All three lose. On an unstructured random walk, any rule pays commissions and
leaves you without an edge: that is exactly what the harness should say. If any
had passed on synthetic data, the harness would be the problem.
