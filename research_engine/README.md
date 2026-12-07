# Delivery — “Elite Quant V3” prompt audit + corrected version

## Archivos

| Archive | What is it |
|---|---|
| `INFORME_AUDITORIA.md` | Complete audit: 20 errors, verdict table, actual results, approval gates, formulas and 36 sources with URLs. |
| `PROMPT_V4.md` | System prompt corrected, ready to use. Spec-first, contract with deterministic runner, numerical gates, dry-run with statistical criteria. |
| `resumen.html` | Page with the graphics and the door table (rendered in the chat). |
| `research/load_data.py` | Descarga y valida BTCUSDT 5m desde `data.binance.vision`. |
| `research/study_costs.py` | Motor + 17 configuraciones en 5m, escenarios de coste, PBO/DSR. |
| `research/funding_study.py` | 4h/1d con funding real, PBO/DSR/MinBTL, walk-forward, desglose anual. |
| `research/export_charts.py` | Monthly curves and IC of the PF by block bootstrap. |
| `research/build_registry_seed.py` | Generates the log seed (`registry_seed.json`) from the actual runs. |
| `research/cache/*.json` | Results of all runs (evidence cited in report). |
| `runner/strategy_spec.schema.json` | JSON Schema (2020-12) del `strategy_spec` de `PROMPT_V4` §1.1. |
| `runner/run_strategy.py` | Deterministic runner: validates the spec, runs the backtest, evaluates the 12 gates and writes `result.json`. |
| `runner/selection_cycle.py` | Selection cycle: PBO (CSCV), DSR, MinBTL and walk-forward on a universe of specs. |
| `runner/verify_registry.py` | Re-executes each recorded run from its parameters and compares with what was stored. |
| `runner/verify_all.py` | Single gate: syntax, tests, playback, gates and cycle coherence. |
| `runner/validation/*.json` | Cycle measurements, citable; the runner consumes them. |
| `runner/validation/sensitivity/` | Try the 19 runs as a universe; documentary, not canonical. |
| `runner/test_runner.py` | 66 deterministic tests of the engine, metrics, cycle and verifier. |
| `runner/specs/*.json` | Specs ejecutables de referencia (1d/4h Donchian, 5m EMA) que reproducen las corridas registradas. |
| `runner/out/*.json` | `result.json` per spec, citable with paths (`result.json#/metrics/oos/...`). |
| `app/server.py` | Graphical interface: HTTP server + SQLite append-only, stdlib only. |
| `app/ui/` | Frontend vanilla (`index.html`, `app.js`, `style.css`), sin build. |
| `app/registry.db` | Local registration; It is planted only in the first start. |

## Reproducir

```bash
cd research
python load_data.py         # ~82 ficheros mensuales, 718.848 barras, 0 gaps
python study_costs.py       # tabla 5m + PBO/DSR (taker, maker, stress)
python funding_study.py     # 4h/1d neto de fees + funding, WFA
python export_charts.py     # datos de la página resumen
```

Requires `numpy`, `pandas` (tested with 2.5.5/3.1.1, Python 3.14). Seed 7 in the simulations.

## Deterministic runner (AI does not calculate metrics)

`PROMPT_V4` prohibits the model from producing numbers: they are produced by the runner and the AI ​​only quotes them.
Este runner implementa ese contrato.

```bash
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json --dry-run
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json \
    --register http://127.0.0.1:8787     # además hace POST /api/runs
```

What it does, in order:

1. Validate the spec against `runner/strategy_spec.schema.json` (types, enums, patterns, required fields).
2. Check the integrity of the frozen dataset and note `data_hash` (5m sha256).
3. Resamples to `timeframe_signal` (never uses data that is not in the original).
4. Generate signals with closed bars and apply the execution model of §3: fill in `open[t+1]`,
   stop-first intrabar, gap al `open`, time stop, coste y funding en R.
5. Calculates metrics by section (all / IS 60% / OOS 20% / reserve 20%), CI95% of the PF per
   bootstrap de bloques, stress 2×, break-even de coste, plateau ±10/±20% y alpha vs BTC.
6. Evaluate the 12 doors of §6. Those that need the complete selection cycle (PBO, DSR,
   MinBTL, WFA) quedan en `null` y se listan en `missing_artifacts`: el veredicto baja a
   `INCONCLUSIVE`, the number is never invented.
7. Escribe `runner/out/<id>-v<version>.json` con `spec_hash`, `data_hash`, `code_sha`, `seed`.

Rules supported by the engine: `donchian_breakout`, `ema_state`, `zscore_fade`, `orb_session`.
Adding a rule is a code change and therefore a version bump.

### Reproducibilidad verificada

The three reference specs exactly reproduce the runs already recorded in SQLite
(nº de trades y PF neto al tercer decimal):

| Spec | Trades | PF neto | IC95% PF | MDD | Verificado contra |
|---|---|---|---|---|---|
| `btc-trend-1d-donchian-40` | 58 | 1,683 | 0,912–2,685 | −4,6% | `BTC-TREND-1D-v1.0.0-1d_40` |
| `btc-trend-4h-donchian-24` | 524 | 1,055 | 0,843–1,276 | −15,3% | `BTC-TREND-4H-v1.0.0-4h_24` |
| `btc-mom-5m-ema-12-48` | 15.102 | 0,490 | 0,472–0,509 | −100,0% | `BTC-MOM-5M-v1.0.0-ema_12_48` |

### Verification Finding

When playing the runs, the runner detected that the registry declares `params.atr_k = 2.0` for
the 4h/1d variants, but the `sc.run_trades` motor takes the stop distance from the input e
**ignores** `Exit.k_atr`: All runs in the study used **1.5 × ATR(14)**. The metrics
of the registry are correct (they are 1.5); the metadata was the one that did not match. Corrected in
`build_registry_seed.py` and noted in the registry log.

### Registry and runner verdict

The runner evaluates 12 doors; the registry can only evaluate those that are in table `runs`
(PF, IC, t, trades, coste 2×, MDD, funding). Cuando `POST /api/runs` recibe `alpha_annual` y
`plateau_pass`, the server adds those two doors and recalculates the verdict with the same rule
que el runner, de modo que ambos coinciden.

If the verdict sent (`runner_verdict`) differs from the recalculated one, the server **does not hide it**:
responds with `conflict` and writes an event `audit` to the log. The three historic bullfights
previous to the runner retain their original verdict (append-only record) and the Runner view
marks the discrepancy — today only in `BTC-TREND-1D-v1.0.0-1d_40`, which the registry left in
`INCONCLUSIVE` because I couldn't see the alpha of −72.8%.

### Selection cycle (PBO / DSR / MinBTL / WFA)

These four gates cannot be calculated with a single spec: they describe a **selection**. The
produce `runner/selection_cycle.py`, que ejecuta un universo declarado de configuraciones y
escribe `runner/validation/<CYCLE>.json`.

```bash
python runner/selection_cycle.py                       # universo por defecto (15 configs)
python runner/selection_cycle.py --register http://127.0.0.1:8787   # además POST /api/cycles
python runner/selection_cycle.py --spec runner/specs/btc-trend-1d-donchian-40.json --param N
```

Method:

| Door | How to calculate |
|---|---|
| PBO | CSCV (Bailey, Borwein, López de Prado, Zhu 2015): daily returns matrix, 10 contiguous blocks, the 252 5+5 partitions, in-sample winning config and its out-of-sample range. PBO = fraction with logit ≤ 0. |
| DSR | Deflated Sharpe (Bailey & López de Prado 2014) against the maximum expected Sharpe of N trials, adjusted for skew and kurtosis. It is calculated **within the group of variants of each hypothesis**, which is the real search space. |
| MinBTL | `2·ln(N)/SR²` in years, compared to the dataset coverage. |
| WFA | 5 folds with 30% warm-up, expanding window: in each fold the config with the best in-sample PF is chosen and its PF and its number of out-of-sample trades are measured. |

The runner automatically consumes them from the most recent artifact (`--validation` to set
a specific one) and publishes them in `result.json#/validation`. If the artifact was calculated with another
dataset (`data_hash` distinto), el runner lo descarta en vez de mezclar.

Resultado del ciclo registrado (`CYCLE-2026-11-selection`):

| Puerta | Valor | Umbral | Resultado |
|---|---|---|---|
| PBO | 0,238 | ≤ 0,20 | falla |
| DSR | 0,792 | ≥ 0,95 | falla |
| MinBTL | 14.6 years | ≤ 6.8 available | fails |
| Trades/fold (WFA) | 6 | ≥ 30 | falla |

With the 12 doors already evaluated, the three specs go from `INCONCLUSIVE` to `REJECTED` with reasons
measures. The best Sharpe in the universe (1d Donchian 40, 0.61 annually) takes 14.6 years to
be distinguished from the noise of 15 configurations, and there are only 6.8.

## The entire record is played

The log stores metrics; the engine produces them. They are two independent pieces, and nothing
guarantees that they match. `verify_registry.py` closes that gap: rebuilds every run from
its own `params`, re-executes it and compares.

```bash
python runner/verify_registry.py                 # las 19 corridas
python runner/verify_registry.py --id BTC-MR     # un subconjunto
python runner/verify_registry.py --json out.json # informe para máquinas
python runner/verify_registry.py --record http://127.0.0.1:8787   # anexa la medición al log
```

```
19/19 corridas reproducen al dígito
```

| Familia | Corridas | PF neto |
|---|---|---|
| Donchian | 10 | 0,643 – 1,683 |
| EMA | 3 | 0,490 – 0,530 |
| Reversal z=2 | 3 | 0.478 – 0.537 |
| ORB | 3 | 0,624 – 0,746 |

Exact trade count; PF, MDD and t-stat with tolerance of 0.0015 (the record rounds to three
decimals). The verifier **does not** read `runner/out/` nor the cycle artifact: part of the database
data and engine, which is what makes the check meaningful.

Incidentally confirms the E15 diagnosis: the engine always executed `1.5·ATR`, although the metadata of
4h/1d declare `2.0`. The verifier uses the executed value and makes it explicit in the report
(`atr_k_executed`).

### Any bats to buy and hold?

No. The verifier measures the excess out-of-sample return against buy & hold:

```
0 baten · 6 sin concluir · 13 pierden
a igual riesgo: 0 baten · 7 sin concluir · 12 pierden
```

| Settings | annual α | α with equal vol |
|---|---|---|
| 1d Donchian 55 | −63,1% | −28,6% (×17,5) |
| 1d Donchian 40 | −72,8% | −71,0% |
| 4h Donchian 24 | −76,8% | −64,7% |
| EMA 12/48 | −558,4% | −652,4% |

The second column scales the daily series by σ(B&H)/σ(strategy): answers the honest question
—at the same risk, does the rule beat the asset?— instead of punishing the strategy for risking 0.5%
per operation. Even so, there is none that approves.

## Universe Sensitivity Test

What if the search space was not 15 neighborhoods but the 19 registered runs? Can
medir:

```bash
python runner/selection_cycle.py --from-registry --cycle CYCLE-2026-11-full \
  --out runner/validation/sensitivity
```

| Door | Canonical (15) | Registration (19) |
|---|---|---|
| PBO | 0,238 | 0,000 |
| DSR | 0,792 | 0,843 |
| SR₀ anual | 0,34 | 0,28 |
| MinBTL | 14.6 years | 15.8 years |

**The PBO of 0.000 is an artifact, not robustness.** Nine of the 19 configurations lose in all
the blocks, so the in-sample winner also wins out of sample by elimination. The CSCV
it needs a homogeneous universe to inform; That is why the canonical cycle maintains neighborhoods
parametrics and this artifact lives in `runner/validation/sensitivity/`, outside the glob that consumes
el runner.

What it does provide is the DSR per group, which orders the time frames: 1d 0.843 · 4h 0.573 ·
5m 0.000 with negative annual Sharpe in all its families.

## Un comando que comprueba todo

Antes de citar cualquier cifra:

```bash
python runner/verify_all.py            # todo (~2 min)
python runner/verify_all.py --quick    # sin re-ejecutar las 19 corridas
```

```
  ok   sintaxis  9 py · 1 js
  ok   tests     66 tests, 1.964s OK
  ok   registro  19/19 corridas reproducen al dígito
  ok   puertas   3 artefactos · 36 puertas evaluadas
  ok   ciclo     CYCLE-2026-11-selection · data 80d6a6014eb92b23 · PBO 0.2381 · DSR 0.7917

5 de 5 comprobaciones pasan          # exit 0
```

Check: that all the Python and JS compile, that the tests pass, that the 19 runs
reproduced, that no artifact has unevaluated doors, and that the cycle cited by the
artifacts is the same as the one measured and on the same `data_hash`.

In its first run it found three defects that the tests could not see: a project script
that did not compile, artifacts that named a cycle other than the one that judged them, and an endpoint that
It demoted audits to notes when the `type` field was misspelled. All three are corrected and
noted as E19 in the report.

## Tests

```bash
cd runner && python test_runner.py      # 66 tests, sin red y sin base de datos
```

They cover the pieces that produce the published numbers: normal quantile, Sharpe from sums,
profit factor, fill model (`open[t+1]`, stop-first, gap at open, no overlaps), PBO per CSCV
(0 with a dominant config, high with pure noise, 252 partitions with 10 blocks), DSR (low with
more trials, rises with more signal, limited to [0,1]), MinBTL (monotonic in N and in SR, contrasted with
the seed cycle), walk-forward (no empty folds, consistent totals), spec neighborhoods
(without mutating the original), segmentation by regimes (the sections must add up to the trades) and the
verificador (mapeo familia → regla, `atr_k` ejecutado vs declarado, tolerancias del comparador).

The regime test exists because a real bug overlooked the count: the third section used
`>= q1` en vez de `>= q2` y se llevaba dos tercios de la muestra.

## Graphical interface (project log)

```bash
python app/server.py --port 8787        # http://127.0.0.1:8787
```

Requirements: Python 3.10+ and nothing else (stdlib). The DB is created in `app/registry.db` and the
first time since `research/cache/registry_seed.json`; From there the DB is the source of truth.

| Vista | Contenido |
|---|---|
| Summary | KPIs, current cycle with its doors, 12-step pipeline, families and last runs. |
| Strategies | Hypotheses, rules, risks and all the runs of each strategy. |
| Cumshots | Filterable table; detail with gates, metrics, parameters, costs, artifacts and capital curve. |
| Runner | Selection cycle (PBO/DSR/MinBTL/WFA with its universe and folds) and the `runner/out` artifacts: §6 gates, IS/OOS/reserve sections, stress, break-even, plateau and alpha. |
| Auditable log | Events with timestamp; They are only attached. |
| Project | Dataset, governance, artifact hashes and API contract. |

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

`POST /api/runs` recalculates gates and verdict on server: client cannot declare
`APPROVED`. If the cycle fails PBO or DSR, no run can be approved. A `run_id`
repeated returns `409` (append-only record). Incomplete metrics return `400`. When the
payload brings `alpha_annual`, `plateau_pass`, `pbo`, `dsr` and `wfa_min_trades`, the server adds
those doors and applies the same rejection rule as the runner; if the verdict sent differs,
responde con `conflict` y escribe un evento `audit`.

`POST /api/cycles` records a cycle measurement and **don't believe the numbers**: it requires the
`validation_ref` of the device and rejects registration with `409` if any number does not match the
fichero citado.

```bash
curl -X POST http://127.0.0.1:8787/api/runs   -H "Content-Type: application/json" -d @run.json
```

## Salida verificada de `load_data.py`

```
rows=718,848  span=2020-01-01 00:00:00+00:00 -> 2026-10-31 23:55:00+00:00  dupes=0
expected_bars=718,848  missing_bars=0
gaps>5m: []
price_last=77,522.60  price_min=3,621.81  price_max=126,208.50
```

## Cifras clave (todas del estudio propio)

| Metric | Value |
|---|---|
| 5m, expectativa bruta de las 4 familias | ≈ 0 R |
| 5m, PF neto con taker 10,14 bp RT | 0,49–0,75 |
| Coste por trade en 5m (stop ATR 1,5×) | 0,18–0,36 R |
| 1d Donchian 40, PF bruto → fees → fees+funding | 1,877 → 1,833 → 1,683 |
| 1d Donchian 40, trades / Sharpe / t-stat | 58 / 0,61 / 1,60 |
| PBO (8 configuraciones) | 0,50 |
| DSR del mejor | 0,58 (umbral 0,95) |
| MinBTL vs. history | 11.2 years vs. 6.8 |
| Trades OOS en walk-forward | 11 en 2 folds |
| Funding: average / positive % / annual maximum | 0.0106% for 8h / 86% / +30.6% (2021) |
| BTC buy & hold | CAGR 41,7% · Sharpe 0,89 · MDD −76,7% |

## Advertencias

- Nothing was run live: `fapi.binance.com` returns HTTP 451 from this environment. The data is from the public archive.
- The study is a testbed of costs and statistical power, not a recommended strategy.
- The slippage per fill was not measured (there is no complete L2 of the history); It was modeled with tick, half spread and square root law.
- The results are not extrapolated to other assets, exchanges or periods.
