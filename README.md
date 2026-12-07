<img src="frontend/public/logo.svg" width="56" height="56" alt="ezur bot" align="left" hspace="12" vspace="2" />

# ezur bot

[![CI](https://github.com/ezurinho/ezur-bot/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/ezurinho/ezur-bot/actions/workflows/ci.yml)

**Local algorithmic trading terminal.** Deterministic engine, explicit risk,
versioned validation gates and paper execution. The display name is
**ezurbot**; the technical prefix `EZUR_*` is maintained so as not to break profiles,
variables de entorno ni tareas instaladas.

**English summary.** A local algorithmic trading terminal with a deterministic
engine, explicit risk, versioned validation gates and a paper execution path.
The bundled strategy is a reference, not a validated edge; every report says so.

The state is saved in SQLite in WAL mode; a web dashboard shows it. The logic
strategy is an interchangeable plugin: the infrastructure does not know assets
ni reglas de entrada.

- **Rejection counterfactual (CLI):** repeat the run with `--max-trades-per-day 0`
  or `--max-stop-ticks 0` and compare the `--out`: this is how you can see what the
  signals that the daily stop or stop width blocked. Still pending
  replay each blocked signal from the saved ledger one by one.

**Status:** operational skeleton (Phase 1) with multi-session simulation and
automatic validation verdict. The included strategy is a reference without
validate, not a market advantage.

## Fast boot

```bash
python -m pip install -r requirements.txt
cd frontend ; npm install ; npm run build ; cd ..
python run.py --help        # flags and defaults, without starting the server
python run.py --profile profiles/demo
python run.py
```

With the operating profile (real data, paper execution) and its own startup:

```bash
start_paper.bat          # o: EZUR_PROFILE_DIR=profiles/okx python run.py
python -m server.paper --profile profiles/okx   # la cuenta, también con el bot parado
```

The account lives in `profiles/okx/terminal.db`, not in the process: stop and start
does not delete the history, and each closed operation is inserted only once although
the backfill will see it again.

Panel in `ZPH0Z El motor arranca **solo** (`auto_start`):
consume the feed and evaluate the strategy without intervention. With
`"auto_start": false` in the profile is `idle` to `POST /api/bot/start`.

### Boot on login (Windows)

Task `ezur-paper` launches `start_paper.bat` 30 s after entering the session.
The server runs with `pythonw`, without a window, and the `.bat` console closes in
how much it ends; the motor starts only with the `auto_start` of the profile. The task lives in the
Task scheduler, out of repo: if you move the folder or reinstall Windows
is lost, and recreated from the current copy without touching routes by hand:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1
```

It is removed by adding `-Borrar` at the end. The windowless boot output remains at
`data\run\start_paper.log` (decisiones) y `data\run\engine.log` (motor).

With synthetic data and the reference strategy:

```bash
EZUR_PROFILE_DIR=profiles/demo python run.py          # Windows: $env:EZUR_PROFILE_DIR="profiles/demo"
```

## Windows download

GitHub Releases carries `ezur.exe`, `SHA256SUMS.txt` and the release notes. It
is a single-file PyInstaller build: download `ezur.exe` and run it directly,
with no zip and no sidecar files. On first start it copies the dashboard,
the gates contract and the default profiles to `%LOCALAPPDATA%\ezur`; settings,
logs and the paper database stay there across upgrades. The app opens a local
WebView2 window and needs Windows 10 or 11 with WebView2 (included in current
Windows builds). It is unsigned, so SmartScreen may warn; verify the download
against `SHA256SUMS.txt`. The app is paper-only and never places real orders.

### Upgrade and rollback

The update check is check-only and disabled without `EZUR_UPDATE_URL`; it never
downloads or replaces the executable. To upgrade, close the app, replace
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
`profiles/` are resolved from the per-user folder rather than the temporary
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
data): a first run starts with something to evaluate. Without it,
`strategy.id = "null"` would leave Resume with nothing to do.

Optional installer (requires Inno Setup 6):

```bat
winget install --id JRSoftware.InnoSetup -e
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\ezur.iss
```

`winget` installs Inno Setup per user under `%LOCALAPPDATA%\Programs`; a
machine-wide install uses `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`.
It leaves `dist_installer\ezur-setup-0.1.7.exe`. Neither the installer nor the
exe is signed: Windows SmartScreen may warn, and some antivirus products flag
the PyInstaller bootloader. Distributing outside your own machine needs a code
signing certificate.

## New version notice

`GET /api/update` compares the installed version with a JSON manifest and the UI
It shows on a chip next to the theme selector. Check and notify; **does not download or
executes nothing**. Without signature, hot replacing the `.exe` is just what a
antivirus brands rightly, so installing is still up to you.

Without a configured channel, it is not output to the network: the chip only says the version. For
activate it, publish this JSON where the app can read it (a GitHub release, you
server, a shared folder) and point to the environment variable:

```json
{"version": "0.2.0", "url": "https://.../ezur-setup-0.2.0.exe", "notes": "arregla X"}
```

```bat
set EZUR_UPDATE_URL=https://mi-servidor/ezur/update.json
ezur.exe
```

`EZUR_UPDATE_CHECK=0` turns it off. The response is cached for six hours and the errors
two minutes, so as not to hit the net with each reload. You can also consult
without opening the window:

```bat
ezur.exe --check-update
```

## Multi-session simulation

```bash
python -m server.simulation --days 60 --bars 390 --out reports/backtest/simulation-60d.json
```

Run the real engine over deterministic synthetic sessions and write
Complete statistics: global, by address, by hour, by day of the week,
per month and equity curve. It is used to verify the infrastructure; the data
Synthetics do not validate profitability.

## Comandos

| Command | What does it do |
|---|---|
| `python -m pytest` | Suite del backend |
| `python -m server.paper --profile profiles/okx` | Paper account: win or lose, without starting the server |
| `docs/ESTUDIO-2026-11-24.md` | What the evidence says about trading bots with LLM, own measurement and qualification |
| `docs/REVIEW-2026-11-26.md` | Comprehensive review: evidence, qualification, external comparison and prioritized improvements |
| `cd frontend && npm run test` | Suite de componentes |
| `cd frontend && npm run build` | `tsc --noEmit` + build de Vite |
| `python -m server.simulation --days 20` | Multi-session simulation |
| `python -m server.funnel` | Ledger evaluation funnel |
| `python -m server.walkforward` | Windows W1–W6 on a parameter grid |
| `python -m server.experiments` | Ledger de experimentos con veredictos |
| `python -m server.diagnostics` | SQLite diagnostics read-only; with `--profile` use `<perfil>/terminal.db` and add drawdown and hard stop; `--strict` outputs 1 if something doesn't add up |
| `python -m server.reset --dry-run` | Previsualiza el reinicio operativo |
| `python -m server.reset --yes` | Archiva estado y deja todo limpio |
| `python -m server.promotion --evidence bt.json --stress bt2x.json --cycle ciclo.json` | Decides if a configuration can operate (exits 1 if not) |
| `python -m server.equity --profile profiles/okx` | Compare the saved curve with the book; `--apply` rebuilds it with previous copy; `--reset-peak` resumes after a hard stop, with copy and event |

## Estructura

```text
server/
  engine.py        ciclo de vela, sesión, control, recuperación
  snapshot.py      contrato v1 agnóstico
  schemas.py       contrato Pydantic del snapshot
  risk.py          autorización y dimensionado
  execution.py     fills, brackets, barras ambiguas
  db.py            Store SQLite WAL
  simulation.py    simulación multi-sesión
  stats.py         métricas descriptivas
  gates.py         puertas de validación como datos + veredicto
  stress.py        G8 (costes ×2) y G2 (determinismo) por re-ejecución
  integrity.py     G1/G3/G14: validador + hash reproducible
  confirmatory.py  sellado del holdout (una sola vez)
  experiments.py   ledger JSONL de experimentos
  diagnostics.py   inspección SQLite de solo lectura
  reset.py         reinicio operativo con backup
  strategy/        ← único lugar con lógica de estrategia
    base.py        contrato BaseStrategy
    registry.py    resolución por id
    null_strategy.py
    reference.py   referencia sin validar
    donchian.py    ruptura de canal (sin validar)
    fade.py        reversión a la media (sin validar)
    indicators.py  sma, stdev, atr, highest, lowest
  market/          feeds, CSV, sesiones, instrumentos, sintético
frontend/src/      React 18 + TypeScript + Lightweight Charts
docs/              arquitectura, plugins, UI, protocolo, operación, competencia
```

## Rules that the code enforces

- No asset name in `server/` (except `server/market/`) or
  `frontend/src/`: lo verifica `tests/test_no_hardcoded_instruments.py`.
- The strategy does not matter database, engine, API or execution.
- A signal is executed only once; there is no second entry with an open position.
- A closed operation is saved only once: partial unique index per signal.
- The equity curve is reconstructed from the book and coincides with the paper account.
- The stop is mandatory: without `stop_price` there is no valid signal.
- When faced with a candle that touches stop and target, the stop wins, with an auditable diagnosis.
- LIVE requires implemented adapter + `live_enabled` + explicit confirmation.
- Un `kind` de zona o marcador desconocido se descarta y se registra.
- Hourly and daily breakdowns use the session time zone, not UTC.
- A finished replay leaves the engine at `stopped`; He doesn't pretend to keep running.
- The strategy framework (`strategy.timeframe`) is from the engine and not from the chart:
  groups the 1 m feed into closed 5, 15 or 30 m sails before evaluating, the
  open candle does not count and the snapshot publishes the frame in use.

## The promotion gate

Winning a backtest proves nothing. Before operating, a configuration passes
by the same standards as the study:

| criterio | umbral |
|---|---|
| PF fuera de muestra | > 1 |
| operaciones fuera de muestra | >= 100 |
| weighted cost per operation (total fees / total risk) | < 0.25 R |
| PF with double cost | > 1 |
| PBO of your selection cycle | <= 0.2 |

```bash
python -m server.promotion --config profiles/okx/config.json --evidence bt.json --stress bt-2x.json --cycle CYCLE-BOT-1D.json
```

The loop must declare `strategy`, `candidate` and `inputs.dataset.dataset_id`; the gate rejects an artifact from another strategy, another source, or no candidate, even if its PBO/DSR looks good. The cost is measured with the commission and the `tick_value` of the profile that is going to operate: `--config` is mandatory, and evidence that does not declare its execution model does not pass that criterion. The number that you decide is the **weighted** (total fees / total risk) and is measured on the same out-of-sample stretch as the PF; The simple average per operation (fees/risk) is published as a distribution (median, p90, p99) and does not approve anything. Comes out with 1 if she is not promoted. The cycle also publishes `random_entries` together with PBO/DSR: a contrast of random entries with the same stop, target, size, number of trades and entry filters. It is informational, not a gate: it does not simulate sequence-dependent counting brakes. In the profile, `"promotion": {"required": true,
"evidence": "...", "stress_evidence": "...", "cycle": "..."}` con
`"mode": "block"` prevents starting, both by `auto_start` and by hand; with
`"mode": "reduce"` starts, but multiplies the effective risk by `size_factor`
and leaves an event with the criteria that failed. The reduction is not
writes to `config.json`: the configured value is retained and Settings and
Settings show cash. Off by default: turning it on is a decision
del perfil.

## Libros que cuadran

- `python -m server.equity --profile profiles/okx` teaches the difference between
  saved curve and the book; `--apply` rewrites it with a previous copy. Is
  idempotente: dos pasadas dejan lo mismo.
- The day counter is rebuilt at startup with operations closed
  within the current session: a restart does not carry over yesterday's limit.
- With `soft_brakes` the brakes cut size instead of closing the door: 100%
  up to half limit drawdown, 25% limit and double hard stop. The
  losing streak halved; the daily limit is still a wall.

## What is measured and what is not

| Hecho | Evidencia |
|---|---|
| Deterministic engine | Same dataset ⇒ same backtest hash |
| Snapshot conforme al contrato | Suites de backend y frontend, `tsc` limpio y build de Vite |
| Complete pipeline with real trades | `reports/backtest/simulation-180d.json` |
| No parameter grid is saved | `reports/backtest/walkforward-reference.json` (6 combinations × 3 windows, all negative) |
| Profitable referral strategy | **No.** Automatic verdict: REJECTED |
| Profile 15 m active (`reference`, stop 10 ATR) | 109 ops OOS, PF 1.068, cost 0.047 R; rejected by PBO 0.782, DSR 0.0006 and stress 0.7606 (`CYCLE-BOT-15M`) |
| Reproducible verdict | `GET /api/validation` evaluates G4–G13 and names what is not measurable |
| Costes, determinismo e integridad medidos | G8, G2 y G1/G3/G14 se re-ejecutan, no se estiman |
| Only open door in a backtest | H1-H5 (sealed holdout), by design |

See `docs/INVESTIGACION_COMPETENCIA.md` for comparison measured with Freqtrade,
Nautilus, LEAN and company, `docs/UI.md` for the visual system,
`docs/ESTRATEGIA_REFERENCIA.md` for numbers and why it doesn't count as
advantage, `docs/COMO_ESCRIBIR_UNA_ESTRATEGIA.md` for plugin contract,
`docs/PROTOCOLO_BACKTEST.md` for doors, `docs/OPERACION.md` for day to day
day and `docs/DECISIONES.md` for what remains to be decided before Phase 4.
`docs/INFORME_NOCHE_2026-11-23.md` picks up the actual session from November 22–23:
numbers measured, comparison of strategies and why none are approved.

## Siguiente

1. Close the 7 ADRs of `docs/DECISIONES.md` (the default values ​​of the code
   They are already documented there so that closing each ADR is confirming them).
2. Actual data and cost reconciliation (Phase 2).
3. Write the candidate strategy in `server/strategy/` and validate it with the
   protocolo de puertas antes de arriesgar capital.

## Piezas tomadas de otros proyectos

`docs/INVESTIGACION_IA_TRADING.md` compares 33 repositories with real data from
GitHub, papers and documentation. From there came, among others, two pieces already in
the code: the drawdown keeper over capital spike (lesson
Freqtrade) and the experiment ledger hash chain (lesson
ai-hedge-fund).

## Actual data

```bash
EZUR_PROFILE_DIR=profiles/okx python run.py    # Windows: $env:EZUR_PROFILE_DIR="profiles/okx"
```

BTC-USDT 1 minute candles from OKX public API, no keys and no
broker: paper trading with real prices, 4-hour backfill and polling every 5 seconds.
The chart is redrawn when a new candle arrives. See `docs/OPERACION.md`.

![Start with real data](docs/img/live-dashboard.png)
![Candlestick chart by OKX](docs/img/live-chart.png)

## Long Data (Binance Vision)

OKX API gives 600 candles; It takes years to validate a daily trend.
Binance Vision Builder downloads monthly files, revalidates
always its `.CHECKSUM`, write the CSV of the bot and leave a manifest with URLs,
hashes and coverage. The scheme is in
[`docs/ADR-0.2-MANIFIESTO.md`](docs/ADR-0.2-MANIFIESTO.md).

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

`data.provider=vision` only activates this constructor; the live feed and the engine
they do not change, and `simulated` remains the default value. The manifesto
declara `rolls: []` y el estado de funding (`not_included` en UM/trimestral,
`not_applicable` in spot): continuous quarterly and funding are phases
later, they are not simulated here.

`config/okx-daily.json` is the **validation** profile, not the one that operates: same
instrument, capital 1 M so that 1% risk gives real units,
`tick_value` 0.01 (the price of a tick; 1e-05 leaves the size capped at 300
units and does not close anything), `max_stop_ticks` without stop and the drawdown brake
disabled. With `profiles/okx/config.json` the same command returns **1
trade**: the 40,000 tick stop rejects 180 of the 181 daily signals and the
5% brake stops the series after the first loss. The operating profile is not
plays; changing it would change the live sizing.

Medido el 2026-11-24: **3.591.915 velas de 1 m** (2020-01-01 → 2026-10-31) y
**2,496 candles daily**, without a single day absent. Donchian about that historical,
commission 5 bp per side, 1% risk:

| Canal | Ops | Acierto | PF | Esperanza | DD | Veredicto |
|---|---|---|---|---|---|---|
| 20 | 117 | 37,6 % | 1,142 | +0,097 R | 7,84 % | RECHAZADA |
| 40 | 88 | 37,5 % | 1,138 | +0,096 R | 10,65 % | RECHAZADA |
| 60 | 70 | 40,0 % | 1,253 | +0,173 R | 6,04 % | RECHAZADA |

The trend exists—PF > 1.1 and positive P&L in all three channels—but it fails
G5/G6, G9/G10 (without the five best operations the result is negative) and G11
(the IC80 of hope touches zero). **Positive is not the same as distinguishable
of noise**, and coincides with the laboratory: t = 1.66 versus 3.0.

A daily backtest with the profile as is does not measure the strategy, it measures the
setup: `max_stop_ticks` (40,000 ticks = $400) rejects all daily stops,
the 5% drawdown keeper stops the series after the first loss, and
`tick_value` (1e-05 with tick 0.01 and 1 unit = 1 BTC) makes the size come out
at the limit of 300 units. The validation profile is in `config/okx-daily.json`
y no toca los perfiles que operan.

### 15 m and 1 h: how much does it cost to operate

Same window (2025-01 → 2026-10, 963,360 1 m candles), default parameters
of each strategy, a daily operation as a limit, 5 bp per side. Between
parentheses, the same run with zero commission: the difference is the cost.

| Frame | reference | donchian | fade | cost per operation |
|---|---|---|---|---|
| 1 h | −0,139 (+0,059) | −0,046 (+0,061) | −0,222 (−0,091) | 0,08–0,13 R |
| 15 m | −0,232 (−0,036) | −0,367 (−0,111) | −0,364 (−0,067) | 0,20–0,30 R |
| 1 m | −1,548 (+0,061) | −2,379 (+0,058) | −2,491 (+0,027) | 1,6–2,5 R |

The cost drops twenty-fold from 1 m to 1 h, as expected: a fixed commission
It weighs less the wider the stop. These figures are nominal
(fees / operations / budget), the unit of that measurement; the door
current uses real risk weighted, which with tight stops can be
several times larger. But **the signal does not appear**: no
commission the three intraday frames are between −0.11 and +0.06 R, and the positive of
1 m is the artifact of the cap — one operation a day, the first. Just the diary
gives positive net hope (+0.096 R with the 2,496 candles).

In intraday the problem is not only the cost: it is that there is no margin to pay for it.
Going up the mark makes it cheaper to operate; does not create signal.

### 15 m with wide stop: the candidate who almost passed

Change the frame to 15 m and leave the stop at 10 ATR (target 1 R) on
`data/BTC_15m_2025.csv` (64,224 candles) gives the best result measured to date:
233 operations, 56.7% success rate, PF 1.204 and +0.092 R per operation. Outside
sample, 105 operations, PF 1.308, cost 0.049 R and PF 1.184 with the cost
duplicado.

The door rejects it in two places: G5 (PF < 1.25 and expectation < 0.10 R) and the
PBO of its cycle in 15 m (0.441 > 0.2). The histogram explains it: all the
The result is two bars, +0.95 R and −1.03 R, that is, a 1:1 bet with 56.7%
correct when the tie is 52.6%. With 233 rolls that is z ≈ 1.4, not a
advantage. `config/okx-15m-paper-regime.json` saves that historic run. He
active profile no longer uses that evidence: his 109 OOS run has PF 1.068 and
remains rejected by PBO 0.782, DSR 0.0006 and stress 0.7606. Not blocked:
use `"mode": "reduce"` and start on paper at 25% risk (0.0625%).

The other new brake, `risk.min_stop_ticks`, rejects signals with the stop attached to
the entrance. In 1 m the PF increases from 0.476 to 0.512 and cuts the worst streak from 27 to
11 losses in a row, but the filter gross ($474) does not pay its commissions
($140,209): the minimum does not rescue the 1 m frame. See `docs/MEDICIONES.md`.

### Perfil agresivo

`config/agresivo.json` (activarlo es `cp config/agresivo.json
profiles/aggressive/config.json`): 5% per operation, stop 3×ATR, no brake
drawdown or streak, up to 50 operations per day and 1,000 units. Measured on
the 2,496 daily candles with 5 bp per side:

| Stop | Riesgo | Ops | Acierto | PF | Esperanza | P&L | DD |
|---|---|---|---|---|---|---|---|
| 1,2 ATR | 5 % | 131 | 35,1 % | 0,96 | +0,02 R | −203.597 | 80,3 % |
| 3,0 ATR | 5 % | 45 | 51,1 % | 1,79 | +0,52 R | +1.793.957 | 42,9 % |
| 3,0 ATR | 2 % | 45 | 51,1 % | 1,88 | +0,52 R | +469.868 | 9,9 % |

The wide stop is what moves the result: Donchian himself goes from 35% to
51% correct and PF 0.96 to 1.79, because it allows the trend to breathe instead of
take it out due to noise. But 45 operations do not reach the minimum of 80 (G4) and 5% of
risk takes the drawdown to 43% (G6): the verdict is still REJECTED. To the
2% the drawdown falls to 10% without touching the hope per operation.

With 25,000 capital the profile cannot open a single unit: a daily stop of
3 ATR is worth about $2,000 and one unit is 1 BTC, so the profile uses 1 M. For
operating BTC with 25,000 would require fractional size, which the engine does not model.

### Juzgar una corrida: fuera de muestra, rechazos y JSON

```bash
python -m server.backtest --dataset data/BTC_1h_2025.csv \
    --config config/okx-daily.json --strategy donchian \
    --params '{"channel":20,"atr_period":14,"stop_atr":1.2,"rr":2.0}' \
    --split 2026-01-01 --gates --out .build/1h-donchian.json
```

`--split` starts by closing date and measures in and out of sample by
separately, with the degradation between both: without that, any PF is in-sample.
`--from` and `--to` narrow the window (ISO, `--to` excluded) without copying the CSV:
`--from 2025-01-01 --to 2026-01-01` measures only 2025. `--max-stop-ticks 0` removes the
stop limit of the profile and `--max-trades-per-day 0` the daily stop: the second
bullfight shows that they would have made the signals that the first one discards.
`--out` saves the entire run—dataset identity, configuration hash,
metrics, gates, and cast—to compare two results without rerunning.

The `rechazos` line explains why a run gives few operations: in the
For example, 688 signals fell due to the daily limit and 340 because there was already a position
open; It's not that the strategy didn't see opportunities. And `coste` translates the
commissions at R per trade, which is the figure that decides whether a framework is viable.

## Umbrales: un solo fichero

`config/gates.json` is the sole source. It is read by the bot (`server/gates.py`) and the
strategy engine (`runner/gates.py`), and each side has a test that fails if
your code stops reading it or if the document does not match what you expect. Change
`min_profit_factor` once changes it in both, instead of letting one
verdict depends on which copy you agree to update.

## Calendario del perfil

The engine decides the session with `server/timeutil.py` and, if the profile declares a
calendar, with `server/market/sessions.py`: holidays and closures
Early is data, not code. Without `calendar` block everything behaves like
before (this is what a 24/7 profile like `profiles/okx` uses).

```json
"calendar": {
  "holidays": ["2026-12-25"],
  "early_closes": { "2026-11-27": "13:00" }
}
```

The dates and time are read in the `session_template` zone, and the date of
each entry is that of the day on which the session opens: in a night session, the
holiday or closure is declared on the opening date, not on the day of
natural en que termina. Un festivo no
opens, and an early closing brings forward the end of the session and its summary; the engine
it does not wait for the normal closing time to close the window. Early closing
anchors to the window (also in a night session); If the hour does not fall within,
Normal closing is used instead of inventing an impossible window.

## Bot and motor, a single control

The strategy engine is still in its tree because it needs pandas and its own
venv; Putting it in the .exe would multiply the installer and duplicate the engine. It
that joins is the command: a command from the bot discovers it, executes it and saves each
veredicto en `data/research/runs.jsonl`.

```bash
python -m server.research --seeds     # familias que nunca se han medido
python -m server.research --generate  # variantes de las specs semilla
python -m server.research --list      # specs y estado
python -m server.research --once      # la siguiente pendiente
python -m server.research --loop      # sigue buscando mientras el bot corre
python -m server.research --report    # qué ha encontrado, por familia y marco
python -m server.research --cycle     # mide el ciclo de selección (PBO, DSR, MinBTL, WFA)
python -m server.research --rank      # qué spec está más cerca de pasar
python -m server.research --vault     # memoria navegable en Markdown
python -m server.research --vault-lint  # enlaces rotos y notas huérfanas
```

`--seeds` writes three new seeds inheriting risk, costs and validation of
a real engine spec, starting at `config/research_seeds.json` — at `server/`
no strategy is named, the same as with the thresholds: z-score reversal at 1 h and 4 h, and opening range
breakout in 5 m. The trend has six seeds and ninety-six variants without
pass the filter; try the opposite side and another pattern is not more of the same.

Two motor limits that should be known before sowing: `orb_session` closes
the session at 96 fixed bars (in 1 hour it would be four days, so it is measured in 5 m
with the first time as range) and pandas 3 rejects the `15m`/`30m` aliases even though
the scheme supports them, so any minute frame except 5 m bursts
al resamplear.

`--generate` sweeps the parameters that each spec declares —`N` 20/40/60, `atr_k`
1,2/2,0/3,0 y `tp_r` 2/4— y escribe las candidatas en `data/research/specs`.
Only what is declared is swept away (a spec without `N` does not receive an invented one), the
combination identical to the seed is discarded and repeating the command does not duplicate
nada. De las seis semillas salen 96 candidatas.

Each spec is identified by its JSON fingerprint, so restarting the loop does not
repeat what has already been measured; one failure does not mark the spec as a measure and three failures in a row
They stop the loop so as not to burn time. The motor route is taken from
`EZUR_RESEARCH_HOME` (or default location) and its interpreter
`EZUR_RESEARCH_PYTHON` or the venv of the engine itself.

The three shared contracts: the threshold file, the
`data/*.csv` que ambos leen y el ledger de veredictos.

`--report` reads that ledger and answers the only question that matters when the
loop takes hours: how many specs were measured per family and framework, how many
they passed and which ones. Without it, one hundred runs are one hundred lines.

`--cycle` attacks the root of the above problem: PBO, DSR, MinBTL and WFA are not
properties of a backtest but of a **selection**, and the engine leaves them null
in a loose run. Your `selection_cycle` calculates them on a universe of
neighbors and writes a JSON that the runner knows how to consume; the bot launches it from
`--cycle` (by default on the best spec in the ranking), saves it in
`data/research/cycles` and passes it explicitly with `--validation`, so that the
cycle of one family do not judge another for being the most recent in the directory.

`--rank` orders the artifacts by proximity to pass: passed doors and,
equality, how much the closest one lacked in fraction of its threshold. It's triage,
not a probability—each door measures something else—and avoid rereading sixty-nine
rejections by hand to decide what to look at first.

Before ordering, audit the doors: one that gives the same value in all
specs does not distinguish anything and stays outside the margin (it is still displayed, like
suspicious). In this engine, PBO, DSR, CPCV and WFA come from the selection cycle
—its own `note` says so— so they arrive identical to each spec and cannot
order none. `--rank` shows which ones it leaves out and why.

`--vault` takes that one step further: every engine artifact becomes
a linked Markdown note—figures, doors that failed with their value and their
threshold, and provenance—grouped by family, by frame and by day. The idea is
of a second Obsidian-like brain (the pattern of [claude-obsidian](ZPH0Z):
Markdown that you have, links between notes and a health check), applied to
what this bot already measures. The vault is generated from the engine's JSON, so it is not
invents not a single figure, and `--vault-lint` warns of broken links and orphaned notes
before the wiki gets messed up.

## Alertas

The alerts are always saved in `data/alerts.jsonl` and notified in Windows; Yeah
URLs are **also** sent as JSON to a webhook, in a separate thread and without
block the engine. Deduplication does not apply to transitions `system` and
`feed`, so as not to miss a repeated crash or recovery. include
position openings and closings and a daily summary. Accountants in
`GET /api/alerts`. Apagadas por defecto.

Additionally, the watchdog can send a **dead-man** heartbeat to an external endpoint:
one `GET` each `alerts.deadman_interval_s` (60 s by default) to
`alerts.deadman_url` (o `EZUR_DEADMAN_URL`). Es independiente de
`alerts.enabled`: serves to ensure that a downed computer or network is not left in
silence, and the external service notifies when pings stop arriving. No URL no
there is traffic. The URL carries the token and is not published in the snapshot.

## Laboratorio

```bash
python -m server.datasets pull --config profiles/okx/config.json --bars 600 --out data/BTC_1m.csv
```

In the panel: **Advanced → Laboratory**. Choose dataset, run a strategy or
compare all; each row brings its verdict and the doors it fails. Nothing of the sort
touches the engine that is operating.

## Interfaz

Dark HUD with a single accent, tabular figures and three own meters: curve
equity, sparkline by KPI and limit usage arcs. All hand drawn on
SVG except the two candlestick charts (`lightweight-charts`). See `docs/UI.md`.

Two densities on the same snapshot: **Basic** (four views, phrases instead
of codes, money instead of R) and **Advanced** (the seven views, phases,
metric, doors and console). The switch is on the HUD and is remembered.

| Basic | Layered graphic | Laboratory |
|---|---|---|
| ![Basic Home](docs/img/basic-home.png) | ![](docs/img/chart-layers.png)Chart | ![Laboratory](docs/img/lab.png) |

## Tres estrategias, un motor

The repository brings three plugins with incompatible logics. No one
touched outside of `server/strategy/`: the engine, snapshot, API and interface do not
They know which one is running.

| Estrategia | Ops | WR % | PF | Exp R | P&L neto | DD | Peor racha | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `reference` | 180 | 40.0 | 0.372 | -0.558 | -1526.5 | 1570.62 | 10 | RECHAZADA |
| `donchian` | 180 | 27.8 | 0.271 | -0.776 | -1998.18 | 1998.18 | 12 | RECHAZADA |
| `fade` | 180 | 19.4 | 0.122 | -0.9 | -1910.5 | 1919.65 | 19 | RECHAZADA |

Simulation of 60 sessions × 390 synthetic candles, sized by risk
(up to 5 units per operation).
Repetible con `python -m server.simulation --days 60 --bars 390 --strategy <id>`.

All three lose. On an unstructured random walk, any rule pays
commissions and you are left without advantage: that is exactly what the harness should say.
If any had passed on synthetic data, the problem would be the harness.
