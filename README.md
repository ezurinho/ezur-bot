# Delivery — “Elite Quant V3” prompt audit + corrected version

## English summary

A research handoff on BTC signals: a deterministic runner validates a strategy
spec, hashes the frozen data, applies 12 approval gates and writes a result
with the seed and code hash. The audit found 20 errors in the original prompt,
and 0 of the 23 studied strategies pass every gate. The original Spanish report is the
reference; this summary is only a map.

## Files

|Archive|What is|
|---|---|
|`INFORME_AUDITORIA.md`|Complete audit: 20 errors, verdict table, actual results, approval gates, formulas and 36 sources with URLs.|
|`PROMPT_V4.md`|System prompt corrected, ready to use. Spec-first, contract with deterministic runner, numerical gates, dry-run with statistical criteria.|
|`resumen.html`|Page with the graphics and the gate table (rendered in the chat).|
|`research/load_data.py`|Download and validate BTCUSDT 5m from `data.binance.vision`.|
|`research/study_costs.py`|Engine + 17 configurations in 5m, cost scenarios, PBO/DSR.|
|`research/funding_study.py`|4h/1d with real funding, PBO/DSR/MinBTL, walk-forward, annual breakdown.|
|`research/export_charts.py`|Monthly curves and IC of the PF by block bootstrap.|
|`research/build_registry_seed.py`|Generates the log seed (`registry_seed.json`) from the actual runs.|
|`research/cache/*.json`|Results of all runs (evidence cited in report).|
|`runner/strategy_spec.schema.json`|JSON Schema (2020-12) from `strategy_spec` of `PROMPT_V4` §1.1.|
|`runner/run_strategy.py`|Deterministic runner: validates the spec, runs the backtest, evaluates the 12 gates and writes `result.json`.|
|`runner/selection_cycle.py`|Selection cycle: PBO (CSCV), DSR, MinBTL and walk-forward on a universe of specs.|
|`runner/verify_registry.py`|Re-executes each recorded run from its parameters and compares with what was stored.|
|`runner/verify_all.py`|Single gate: syntax, tests, playback, gates and cycle coherence.|
|`runner/validation/*.json`|Cycle measurements, citable; the runner consumes them.|
|`runner/validation/sensitivity/`|Try the 19 runs as a universe; documentary, not canonical.|
|`runner/test_runner.py`|80 deterministic tests of the engine, metrics, cycle and verifier.|
|`runner/specs/*.json`|Reference executable specs (1d/4h Donchian, 5m EMA) that reproduce the recorded runs.|
|`runner/out/*.json`|`result.json` per spec, citable with paths (`result.json#/metrics/oos/...`).|
|`app/server.py`|Graphical interface: HTTP server + SQLite append-only, stdlib only.|
|`app/ui/`|Vanilla frontend (`index.html`, `app.js`, `style.css`), no build.|
|`app/registry.db`|Local registration; It is planted only in the first start.|

## Reproduce

For a clean checkout, the synthetic fixture runs the full 5m engine without
the market cache:

```bash
python runner/run_strategy.py --spec runner/specs/btc-mom-5m-ema-12-48.json --sample
```

It is a seeded random walk, not BTC and not a market observation. Use it to
prove that the runner executes; its numbers are a plumbing smoke test, never
evidence. Its result goes to a temporary folder, so the command does not dirty
the checkout, and `--sample` refuses `--register`: the registry accepts market
runs only and rejects any payload marked synthetic.


```bash
cd research
python load_data.py         # ~82 monthly files, 718,848 bars, 0 gaps
python study_costs.py       # tabla 5m + PBO/DSR (taker, maker, stress)
python funding_study.py     # 4h/1d neto de fees + funding, WFA
python export_charts.py     # data for the summary page
```

Requires `numpy`, `pandas` (tested with 2.5.5/3.1.1, Python 3.14). Seed 7 in the simulations.

## Deterministic runner (AI does not calculate metrics)

`PROMPT_V4` prohibits the model from producing numbers: they are produced by the runner and the AI ​​only quotes them.
This runner implements that contract.

```bash
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json --dry-run
# validates the spec and admission cost without the 5m cache (data_hash null)
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json \
    --register http://127.0.0.1:8787     # also POSTs /api/runs
```

What it does, in order:

1. Validates the spec against `runner/strategy_spec.schema.json` (types, enums, patterns, required fields).
2. Check the integrity of the frozen dataset and note `data_hash` (5m sha256).
3. Resamples to `timeframe_signal` (never uses data that is not in the original).
4. Generates signals with closed bars and applies the execution model of §3: fill in `open[t+1]`,
stop-first intrabar, gap to `open`, time stop, cost and funding in R.
5. Calculates metrics by section (all / IS 60% / OOS 20% / reserve 20%), CI95% of the PF per
block bootstrap, 2× stress, cost break-even, plateau ±10/±20% and alpha vs BTC.
6. Evaluate the 12 gates of §6. Those that need the complete selection cycle (PBO, DSR,
MinBTL, WFA) remain in `null` and are listed in `missing_artifacts`: the verdict drops to
`INCONCLUSIVE`, the number is never invented.
7. Write `runner/out/<id>-v<version>.json` with `spec_hash`, `data_hash`, `code_sha`, `seed`.

Rules supported by the engine: `donchian_breakout`, `ema_state`, `zscore_fade`, `orb_session`.
Adding a rule is a code change and therefore a version bump.

### Verified reproducibility

The three reference specs exactly reproduce the runs already recorded in SQLite
(number of trades and net PF to the third decimal place):

|Spec|Trades|net PF|IC95% PF|MDD|Verified against|
|---|---|---|---|---|---|
|`btc-trend-1d-donchian-40`|58|1,683|0.912–2.685|−4.6%|`BTC-TREND-1D-v1.0.0-1d_40`|
|`btc-trend-4h-donchian-24`|524|1,055|0.843–1.276|−15.3%|`BTC-TREND-4H-v1.0.0-4h_24`|
|`btc-mom-5m-ema-12-48`| 15.102|0.490|0.472–0.509|−100.0%|`BTC-MOM-5M-v1.0.0-ema_12_48`|

### Verification Finding

When playing the runs, the runner detected that the registry declares `params.atr_k = 2.0` for
the 4h/1d variants, but the `sc.run_trades` motor takes the stop distance from the input e
**ignore** `Exit.k_atr`: All runs in the study used **1.5 × ATR(14)**. The metrics
of the registry are correct (they are 1.5); the metadata was the one that did not match. Corrected in
`build_registry_seed.py` and noted in the registry log.

### Registry and runner verdict

The runner evaluates 12 gates; the registry can only evaluate those in table `runs`
(PF, IC, t, trades, 2× cost, MDD, funding). When `POST /api/runs` receives `alpha_annual` and
`plateau_pass`, the server adds those two gates and recalculates the verdict with the same rule
than the runner, so they both coincide.

If the verdict sent (`runner_verdict`) differs from the recalculated one, the server **does not hide it**:
responds with `conflict` and writes an event `audit` to the log. The three historic bullfights
previous to the runner retain their original verdict (append-only record) and the Runner view
marks the discrepancy — today only in `BTC-TREND-1D-v1.0.0-1d_40`, which the registry left in
`INCONCLUSIVE` because I couldn't see the alpha of −72.8%.

### Selection cycle (PBO / DSR / MinBTL / WFA)

These four gates cannot be calculated with a single spec: they describe a **selection**. The
produces `runner/selection_cycle.py`, which runs a declared universe of configurations and
write `runner/validation/<CYCLE>.json`.

```bash
python runner/selection_cycle.py                       # default universe (15 configs)
python runner/selection_cycle.py --register http://127.0.0.1:8787   # also POST /api/cycles
python runner/selection_cycle.py --spec runner/specs/btc-trend-1d-donchian-40.json --param N
```

Method:

|gate|How to calculate|
|---|---|
|PBO|CSCV (Bailey, Borwein, López de Prado, Zhu 2015): daily returns matrix, 10 contiguous blocks, the 252 5+5 partitions, in-sample winning config and its out-of-sample range. PBO = fraction with logit ≤ 0.|
|DSR|Deflated Sharpe (Bailey & López de Prado 2014) against the maximum expected Sharpe of N trials, adjusted for skew and kurtosis. It is calculated **within the group of variants of each hypothesis**, which is the real search space.|
|MinBTL|`2·ln(N)/SR²` in years, compared to the dataset coverage.|
|WFA|5 folds with 30% warm-up, expanding window: in each fold the config with the best in-sample PF is chosen and its PF and its number of out-of-sample trades are measured.|

The runner automatically consumes them from the most recent artifact (`--validation` to set
a specific one) and publishes them in `result.json#/validation`. If the artifact was calculated with another
dataset (different `data_hash`), the runner discards it instead of merging.

Recorded cycle result (`CYCLE-2026-11-selection`):

|gate|Worth|Threshold|Result|
|---|---|---|---|
|PBO|0.238|≤ 0.20|failure|
|DSR|0.792|≥ 0.95|failure|
|MinBTL|14.6 years|≤ 6.8 available|failure|
|Trades/fold (WFA)|6|≥ 30|failure|

With the 12 gates already evaluated, the three specs go from `INCONCLUSIVE` to `REJECTED` with reasons
measures. The best Sharpe in the universe (1d Donchian 40, 0.61 annually) takes 14.6 years to
be distinguished from the noise of 15 configurations, and there are only 6.8.

## The entire record is played

The log stores metrics; the engine produces them. They are two independent pieces, and nothing
guarantees that they match. `verify_registry.py` closes that gap: rebuilds every run from
its own `params`, re-executes it and compares it.

```bash
python runner/verify_registry.py                 # the 19 runs
python runner/verify_registry.py --id BTC-MR     # a subset
python runner/verify_registry.py --json out.json # machine-readable report
python runner/verify_registry.py --record http://127.0.0.1:8787   # appends the measurement to the log
```

```
19/19 runs reproduce exactly
```

|Family|Cumshots|net PF|
|---|---|---|
|Donchian|10|0.643 – 1.683|
|EMA|3|0.490 – 0.530|
|Reversal z=2|3|0.478 – 0.537|
|ORB|3|0.624 – 0.746|

Exact trade count; PF, MDD and t-stat with tolerance of 0.0015 (the record rounds to three
decimals). The verifier **does not** read `runner/out/` nor the cycle artifact: part of the database
data and engine, which is what makes the check meaningful.

Incidentally confirms the E15 diagnosis: the engine always executed `1.5·ATR`, although the metadata of
4h/1d declare `2.0`. The verifier uses the executed value and makes it explicit in the report
(`atr_k_executed`).

### Any bats to buy and keep?

No. The verifier measures the excess out-of-sample return against buy & hold:

```
0 beat · 6 inconclusive · 13 lose
at equal risk: 0 beat · 7 inconclusive · 12 lose
```

|Configuration|annual α|α with equal vol|
|---|---|---|
|1d Donchian 55|−63.1%|−28.6% (×17.5)|
|1d Donchian 40|−72.8%|−71.0%|
|4h Donchian 24|−76.8%|−64.7%|
|EMA 12/48|−558.4%|−652.4%|

The second column scales the daily series by σ(B&H)/σ(strategy): answers the honest question
—at the same risk, does the rule beat the asset?— instead of punishing the strategy for risking 0.5%
per operation. Even so, there is none that approves.

## Universe Sensitivity Test

What if the search space was not 15 neighborhoods but the 19 registered runs? Can
measure:

```bash
python runner/selection_cycle.py --from-registry --cycle CYCLE-2026-11-full \
  --out runner/validation/sensitivity
```

|gate|Canonical (15)|Registration (19)|
|---|---|---|
|PBO|0.238|0.000|
|DSR|0.792|0.843|
|Annual SR₀|0.34|0.28|
|MinBTL|14.6 years|15.8 years|

**The PBO of 0.000 is an artifact, not robustness.** Nine of the 19 configurations lose in all
the blocks, so the in-sample winner also wins out of sample by elimination. The CSCV
it needs a homogeneous universe to inform; That is why the canonical cycle maintains neighborhoods
parametrics and this artifact lives in `runner/validation/sensitivity/`, outside the glob that consumes
the runner

What it does provide is the DSR per group, which orders the time frames: 1d 0.843 · 4h 0.573 ·
5m 0.000 with negative annual Sharpe in all its families.

## A command that checks everything

Before quoting any figures:

```bash
python runner/verify_all.py            # todo (~2 min)
python runner/verify_all.py --quick    # without re-running the 19 runs
```

In CI the step uses `--quick`: `research/cache/btc_5m.pkl` is generated from
the data and is not versioned, so the 19 runs are not re-executed there. In a
checkout with that cache, `verify_all.py` reproduces and compares them; `--quick`
checks syntax, tests, gates and loop consistency.

```
  ok   sintaxis  12 py · 1 js
  ok   tests     80 tests, 7.0s OK
  ok   registro  19/19 runs reproduce exactly
  ok   gates      8 artifacts · 96 gates evaluated
  ok   ciclo     CYCLE-2026-11-selection · data 80d6a6014eb92b23 · PBO 0.2381 · DSR 0.7917

5 de 5 comprobaciones pasan          # exit 0
```

Check: that all the Python and JS compile, that the tests pass, that the 19 runs
reproduced, that no artifact has unevaluated gates, and that the cycle cited by the
artifacts is the same as the one measured and on the same `data_hash`.

In its first run it found three defects that the tests could not see: a project script
that did not compile, artifacts that named a cycle other than the one that judged them, and an endpoint that
It demoted audits to notes when the `type` field was misspelled. All three are corrected and
noted as E19 in the report.

## Tests

```bash
cd runner && python test_runner.py      # 80 tests, no network and no database
```

They cover the pieces that produce the published numbers: normal quantile, Sharpe from sums,
profit factor, fill model (`open[t+1]`, stop-first, gap at open, no overlaps), PBO by CSCV
(0 with a dominant config, high with pure noise, 252 partitions with 10 blocks), DSR (low with
more trials, rises with more signal, limited to [0,1]), MinBTL (monotonic in N and in SR, contrasted with
the seed cycle), walk-forward (no empty folds, consistent totals), spec neighborhoods
(without mutating the original), segmentation by regimes (the sections must add up to the trades) and the
verifier (family → rule mapping, `atr_k` executed vs declared, comparator tolerances).

The regime test exists because a real bug overlooked the count: the third section used
`>= q1` instead of `>= q2` and took two thirds of the sample.

## Graphical interface (project log)

```bash
python app/server.py --port 8787        # http://127.0.0.1:8787
```

Requirements: Python 3.10+ and nothing else (stdlib). The DB is created in `app/registry.db` and the
first time since `research/cache/registry_seed.json`; From there the DB is the source of truth.

|View|Content|
|---|---|
|Summary|KPIs, current cycle with its gates, 12-step pipeline, families and last runs.|
|Strategies|Hypotheses, rules, risks and all the runs of each strategy.|
|Cumshots|Filterable table; detail with gates, metrics, parameters, costs, artifacts and capital curve.|
|Compare|Multiple versions of a strategy on a single normalized chart, with BTC buy & hold and cross metrics table.|
|Runner|Selection cycle (PBO/DSR/MinBTL/WFA with its universe and folds) and the `runner/out` artifacts: §6 gates, IS/OOS/reserve sections, stress, break-even, plateau and alpha.|
|Auditable log|Events with timestamp; They are only attached.|
|Project|Dataset, governance, artifact hashes and API contract.|

API: `GET /api/state`, `GET /api/health`, `GET /api/export`, `GET /api/results`, `POST /api/runs`, `POST /api/events`, `POST /api/cycles`.

`/api/health` not only says that the process lives: it reports whether the record is still playing. No
launches no backtest — reads already written artifacts, so it can be polled for free.

```json
{
  "ok": true, "runs": 19,
  "integrity": {
    "verified": 19, "failures": 0,
    "data_hash": "80d6a6014eb92b23",
    "artifacts_unknown_gates": 0,
    "cycle_matches_artifacts": true,
    "cycle": "CYCLE-2026-11-selection"
  }
}
```

`POST /api/runs` recalculate gates and verdict on server: client cannot declare
`APPROVED`. If the cycle fails PBO or DSR, no run can be approved. A `run_id`
repeated returns `409` (append-only record). Incomplete metrics return `400`. When the
payload brings `alpha_annual`, `plateau_pass`, `pbo`, `dsr` and `wfa_min_trades`, the server adds
those gates and applies the same rejection rule as the runner; if the verdict sent differs,
responds with `conflict` and writes a `audit` event.

`POST /api/cycles` records a cycle measurement and **don't believe the numbers**: demands the
`validation_ref` of the device and rejects the registration with `409` if any number does not match the
cited file.

```bash
curl -X POST http://127.0.0.1:8787/api/runs   -H "Content-Type: application/json" -d @run.json
```

## Verified output of `load_data.py`

```
rows=718,848  span=2020-01-01 00:00:00+00:00 -> 2026-10-31 23:55:00+00:00  dupes=0
expected_bars=718,848  missing_bars=0
gaps>5m: []
price_last=77,522.60  price_min=3,621.81  price_max=126,208.50
```

## Key figures (all from own study)

|Metrics|Worth|
|---|---|
|5m, gross expectation of the 4 families|≈ 0 R|
|5m, net PF with taker 10.14 bp RT|0.49–0.75|
|Cost per trade in 5m (stop ATR 1.5×)|0.18–0.36 R|
|1d Donchian 40, gross PF → fees → fees+funding|1,877 → 1,833 → 1,683|
|1d Donchian 40, trades / Sharpe / t-stat|58 / 0.61 / 1.60|
|PBO (8 configurations)|0.50|
|DSR of the best|0.58 (threshold 0.95)|
|MinBTL vs. history|11.2 years vs. 6.8|
|Trades OOS in walk-forward|11 in 2 folds|
|Funding: average / positive % / annual maximum|0.0106% for 8h / 86% / +30.6% (2021)|
|BTC buy & hold|CAGR 41.7% Sharpe 0.89 MDD −76.7%|

## Warnings

- Nothing was executed live: `fapi.binance.com` returns HTTP 451 from this environment. The data is from the public archive.
- The study is a testbed of costs and statistical power, not a recommended strategy.
- The slippage per fill was not measured (there is no complete L2 of the history); It was modeled with tick, half spread and square root law.
- Results are not extrapolated to other assets, exchanges or periods.

## Download for Windows

GitHub Releases carries `MotorIA-Registry.exe` and
`MotorIA-<version>-windows-x64.zip`, plus `SHA256SUMS.txt`. It is an unsigned
one-file preview of the local registry and dashboard, not the strategy runner.
Run `MotorIA-Registry.exe` from the unzipped folder; it starts the local
dashboard at `http://127.0.0.1:8787`. It writes `registry.db` beside the
executable, or under `%LOCALAPPDATA%\MotorIA` when that folder is read-only.

`MotorIA-Registry.exe --version` prints the packaged release version. The
release workflow compares it with `.github/version` before publishing.

### Upgrade and rollback

Keep `registry.db` when replacing the executable; the database is append-only
and is never rebuilt on start. Copy it beside the new executable (or leave it
in `%LOCALAPPDATA%\MotorIA`) and open the dashboard once to confirm the runs are
listed. To roll back, keep the previous executable or download the previous
release, stop the server, put the old executable back and reuse the same
database. A database written by a newer build may use a newer schema, so keep a
copy of `registry.db` before the first start of a new version.
