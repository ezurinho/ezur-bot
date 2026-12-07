# Interface and Laboratory Research — 11/23/2026

GitHub data taken on 2026-11-23 from the API (`stargazers_count`,
`pushed_at`, license). Nothing in this table is from memory.

| Project | ★ | Last push | License | Language | What does it contribute to ezur |
|---|---:|---|---|---|---|
| freqtrade/freqtrade | 57 173 | 2026-11-23 | GPL-3.0 | Python | Block backtest report, *enter/exit tag stats*, summary with Sharpe/Sortino/Calmar/SQN |
| OpenBB-finance/OpenBB | 75 651 | 2026-11-18 | NOASSERTION | Python | Consistency of data providers and “research” layer separate from trading |
| microsoft/qlib | 50 506 | 2026-11-04 | MIT | Python | Strict separation between dataset, model and evaluation |
| nautechsystems/nautilus_trader | 31 752 | 2026-11-23 | LGPL-3.0 | Rust | Research↔live parity with the same strategy implementation |
| mementum/backtrader | 23 783 | 2024-08-19 | GPL-3.0 | Python | Historical reference; frozen since 2024, not copied |
| hummingbot/hummingbot | 21 357 | 2026-11-20 | Apache-2.0 | Python | Market making multi-venue; backtesting nativo limitado |
| quantopian/zipline | 20 264 | 2024-02-13 | Apache-2.0 | Python | Frozen; your lesson is the *pipeline* of data, not the code |
| tradingview/lightweight-charts | 17 946 | 2026-11-18 | Apache-2.0 | TypeScript | What we already use for candles |
| polakowo/vectorbt | 9 917 | 2026-11-11 | NOASSERTION | Python | Vectorized parameter sweep; useful outside tick loop |
| ghostfolio/ghostfolio | 9 763 | 2026-11-22 | AGPL-3.0 | TypeScript | Portfolio UI: Benchmark, Allocation, Exposure X-ray |
| jesse-ai/jesse | 8 828 | 2026-11-17 | MIT | Python | Benchmark batch, *rule significance testing*, Monte Carlo |
| ranaroussi/quantstats | 7 906 | 2026-11-02 | Apache-2.0 | Python | Metrics report with benchmark and drawdown |
| Drakkar-Software/OctoBot | 6 973 | 2026-11-21 | GPL-3.0 | Python | Multi-device visual interface and backtesting from the UI |
| Superalgos/Superalgos | 5 816 | 2026-11-14 | Apache-2.0 | JavaScript | Strategy visualization as a graph |
| hudson-and-thames/mlfinlab | 4 973 | 2023-10-02 | NOASSERTION | Python | Purged CV; congelado, se cita el concepto |

## Hallazgos que cambian decisiones

### 1. Batch comparison is the pattern, not the exception

Jesse documenta *Benchmark* como «run batch backtests, compare across
timeframes, symbols, and strategies. Filter and sort results by key performance
metrics” (`README`, Benchmark section). vectorbt exists integer for that. ezur
I only knew how to run one strategy at a time from the CLI: the
laboratory with comparative table is not an ornament, it is the function that these
herramientas consideran central.

**Adoptado:** `POST /api/backtest/compare` + vista Laboratorio. **No adoptado:**
parameter optimization by brute force within the server (vectorbt lo
hace mejor y fuera del bucle de ticks).

### 2. The verdict is separated from the metrics

Freqtrade imprime un bloque `SUMMARY METRICS` con Sharpe, Sortino, Calmar y SQN
(`docs/backtesting.md`), and still leaves the decision to the operator. Jesse adds
significance tests and Monte Carlo **before** paper trading. The lesson
for ezur: gates G1–G14 are already that verdict; what was missing was
Show them along with the result, not in another document.

**Adopted:** doors with ✓/✗ and motif on the same backtest card, and
`verdict` in the history row. **Not adopted:** Monte Carlo and *rule
own significance* (requires N runs; the harness can launch them, but today
There is no candidate strategy that deserves that expense — it is declared).

### 3. Trazabilidad de la corrida

Nautilus insiste en «identical strategy implementations between research and
live deployment»; To be able to affirm it, it is necessary to identify the bullfight. In
ezur `run_id` was the prefix of the dataset hash: two strategies on the
same CSV shared identifier.

**Adopted:** Unique `run_id` per run, `dataset_id` as content hash,
`config_hash` of the effective settings and `run_group` for comparisons.
**Not adopted:** state persistence in Redis (Nautilus) — here the state is
SQLite y ya sobrevive reinicios.

### 4. Portfolio interface teaches exposure, not just profitability

Ghostfolio (9,763 ★) organizes the screen around mapping, benchmark, and
"X-ray" exposure. ezur teaches P&L but not *how much of the result comes from a
single instrument or single day*. `stats.by_side` and `top5_share` already exist in
the backend and they were not seen.

**Adopted:** R histogram for real buckets and visible concentration in
Statistics. **Not adopted:** benchmark against index — current profile is a
only crypto pair 24/7 and comparing it against SPY would be a made up comparison.

### 5. Lo congelado no se copia

backtrader (last push 2024-08-19), zipline (2024-02-13) and mlfinlab (2023-10-02)
They still have stars and they still appear on lists. They do not enter: the criterion
It is activity, not popularity.

## What is being implemented tonight (and why)

| Function | Origin of the idea | Destination file |
|---|---|---|
| single `run_id` + `config_hash` + `run_group` | Nautilus / audit | `server/backtest.py`, `server/experiments.py` |
| Comparar N estrategias en un dataset | Jesse Benchmark, vectorbt | `server/api.py`, vista `Lab` |
| Puertas junto al resultado | Freqtrade summary + ezur G1–G14 | vista `Lab` |
| Histogram of R and concentration | Ghostfolio/QuantStats | `pages/Stats.tsx` |
| Shortcuts and palette help with actions | terminal pattern | `components/Shortcuts.tsx` |
| Test alert from UI | real operation | `POST /api/alerts/test` |

## Lo que se decide no hacer

- Copy the QuantStats HTML report: it is a disguised PDF and cannot be
  filtrar. Se prefieren tablas vivas.
- Copy the Superalgos strategy graph: nice, but a Python plugin
  with tests it is more honest than a canvas that has to be interpreted.
- Copy Jesse's MCP assistant: there is already an agent in this terminal; double
  the AI ​​layer within the product does not improve the measure.
