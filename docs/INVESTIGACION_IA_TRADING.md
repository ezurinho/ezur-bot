# What the best do, and what we copy

Research done on **November 23, 2026**. Star data, forks,
license and last push read live from the GitHub API that day; the rest leaves
from the READMEs, from the official documentation and from the cited papers. Nothing of
memoria.

The question “what is the best trading bot or AI bot for trading now?”
same?" does not have a single answer, and whoever gives it without nuances is selling
something. What does have an answer is **better in what**: better engine, better
validation, better execution, better research, better interface. This note
He orders the market by those dimensions and ends with what ezur must copy.

---

## 1. Real data (GitHub API, 2026-11-23)

| Repository | ★ | Forks | Language | License | Last push | Created |
|---|---:|---:|---|---|---|---|
| TauricResearch/TradingAgents | 123.521 | 23.659 | Python | Apache-2.0 | 2026-11-17 | 2024-12-28 |
| OpenBB-finance/OpenBB | 75.651 | 7.894 | Python | AGPL/otra | 2026-11-18 | 2020-12-20 |
| virattt/ai-hedge-fund | 64.820 | 11.386 | Python | MIT | 2026-11-09 | 2024-11-29 |
| freqtrade/freqtrade | 57.171 | 11.802 | Python | GPL-3.0 | 2026-11-23 | 2017-05-17 |
| microsoft/qlib | 50.506 | 7.962 | Python | MIT | 2026-11-04 | 2020-08-14 |
| vnpy/vnpy | 46.461 | 12.614 | Python | MIT | 2026-11-11 | 2015-03-02 |
| ccxt/ccxt | 44.961 | 8.995 | Python | MIT | 2026-11-22 | 2017-05-14 |
| HKUDS/Vibe-Trading | 38.711 | 6.314 | Python | MIT | 2026-11-22 | 2026-04-01 |
| hsliuping/TradingAgents-CN | 33.047 | 6.870 | Python | — | 2026-11-14 | 2025-06-26 |
| nautechsystems/nautilus_trader | 31.752 | 4.338 | Rust | LGPL-3.0 | 2026-11-23 | 2018-06-25 |
| mementum/backtrader | 23.783 | 5.330 | Python | GPL-3.0 | 2024-08-19 | 2015-01-10 |
| QuantConnect/Lean | 22.659 | 5.444 | C# | Apache-2.0 | 2026-11-20 | 2014-11-28 |
| AI4Finance-Foundation/FinGPT | 21.685 | 3.073 | Jupyter | MIT | 2026-11-18 | 2023-02-11 |
| hummingbot/hummingbot | 21.357 | 5.169 | Python | Apache-2.0 | 2026-11-20 | 2019-04-02 |
| AI4Finance-Foundation/FinRL | 17.172 | 3.666 | Jupyter | MIT | 2026-11-18 | 2020-07-26 |
| OpenByteInc/QuantDinger | 13.918 | 2.831 | Python | Apache-2.0 | 2026-11-22 | 2025-12-28 |
| StockSharp/StockSharp | 11.150 | 2.319 | C# | — | 2026-11-22 | 2014-12-08 |
| polakowo/vectorbt | 9.917 | 1.324 | Python | — | 2026-11-11 | 2017-11-14 |
| kernc/backtesting.py | 9.281 | 1.594 | Python | AGPL-3.0 | 2026-08-05 | 2019-01-02 |
| jesse-ai/jesse | 8.828 | 1.295 | Python | MIT | 2026-11-17 | 2018-11-09 |
| AI4Finance-Foundation/FinRobot | 8.467 | 1.432 | Python | Apache-2.0 | 2026-10-24 | 2024-02-27 |
| tensortrade-org/tensortrade | 7.273 | 1.341 | Python | Apache-2.0 | 2026-02-19 | 2019-07-30 |
| Drakkar-Software/OctoBot | 6.973 | 1.330 | Python | GPL-3.0 | 2026-11-21 | 2018-02-23 |
| ricequant/rqalpha | 6.890 | 1.803 | Python | — | 2026-10-28 | 2016-07-20 |
| Superalgos/Superalgos | 5.816 | 5.991 | JavaScript | Apache-2.0 | 2026-11-14 | 2019-08-12 |
| edtechre/pybroker | 3.726 | 465 | Python | — | 2026-11-21 | 2023-01-16 |
| TradeMaster-NTU/TradeMaster | 3.136 | 571 | Jupyter | Apache-2.0 | 2025-06-04 | 2022-08-23 |
| wquguru/nof0 | 2.753 | 427 | Go | — | 2025-12-07 | 2025-10-22 |
| ginlix-ai/LangAlpha | 2.340 | 392 | Python | Apache-2.0 | 2026-11-23 | 2026-01-18 |
| coding-kitties/investing-algorithm-framework | 2.252 | 321 | Python | Apache-2.0 | 2026-11-17 | 2019-12-18 |
| stefan-jansen/zipline-reloaded | 2.021 | 354 | Python | Apache-2.0 | 2026-11-02 | 2021-02-25 |
| pipiku915/FinMem-LLM-StockTrading | 974 | 194 | Python | MIT | 2024-08-18 | 2023-12-01 |
| gbeced/basana | 878 | 112 | Python | — | 2026-11-06 | 2023-03-04 |

Quick read: stars measure attention, not money earned. Four of the
five most popular repositories are **research** or
**infrastructure**; none publishes an audited capital curve. Both
projects with the most new activity (`Vibe-Trading`, `QuantDinger`) were born in
the last twelve months and are LLM agents with optional real execution.

---

## 2. Verdict by category

There is no “best bot.” There is a best in every axis, and choosing the wrong axis is how you
pierde dinero.

| If what you want is… | Choose | Why |
|---|---|---|
| Serious execution engine, identical backtest and live | **NautilusTrader** | Rust core, deterministic, same code in research and production, multi-venue and multi-instrument with nanosecond resolution |
| Institutional market realism | **QuantConnect LEAN** | Models fill, slippage, commissions, liquidation, buying power, margin calls, short availability and dividends as separate model families |
| Automate crypto in production tomorrow | **Freqtrade** | 57k★, GPL, maintained daily, *protections*, dry-run, FreqAI, Telegram/REST |
| Market making and liquidity in CEX/DEX | **Hummingbot** | Connectors, *controllers*, order and inventory management designed for market making |
| Search alpha with real ML | **Qlib** (+ RD-Agent) | Data pipeline → features → model → backtest → serving, decoupled modules, model zoo with papers |
| Research with RL | **FinRL** / **TradeMaster** | Standardized trading environments and reproducible *papers* |
| LLM agent framework with more traction | **TradingAgents** | 123k★, team of analysts + debate + risk manager, decision memory, own backtest |
| Agent-native architecture with provenance | **Vibe-Trading** (arXiv 2611.24845) | Each result preserves source, temporal scope, configuration, and execution; explicit authority door to operate |
| Orders governed by an agent | **LangAlpha** | Per-connection consent, per-order approval, one-time execution token tied to arguments, non-sandbox credentials |
| Learn by looking at small code | **backtesting.py**, **vectorbt**, **Jesse** | Minimal API, clear examples, no enterprise scaffolding |
| Interface for non-programmers | **OctoBot**, **Superalgos** | Visual UI, block strategies |
| Data and research terminal | **OpenBB** | Supplier and workspace aggregation |
| Mercados chinos y futuros | **vnpy**, **rqalpha**, **StockSharp** | Gateways y reglas de mercado locales |

And those that are de facto frozen: `backtrader` (last push August 2024),
`zipline` original (sustituido por `zipline-reloaded`), `gekko` (2020),
`zenbot` (2022), `FinMem` (2024). They are still useful for reading, not for choosing.

---

## 3. Worksheets: what each one does and what is learned

### NautilusTrader — the “single runtime” pattern

Rust kernel with Python bindings (PyO3), message bus and cache as
Assembleable parts, optional persistence in Redis, nanosecond resolution.
His thesis: *research* in vectorized Python and *production* in a compiled language
They are two worlds, and the jump between them is where the edge is lost.

**Lesson for ezur:** `TradingEngine` itself already runs replay and simulation, but
There is no test that requires **parity** between the same day in backtest and in paper.
That test is the cheap version of the Nautilus promise.

### QuantConnect LEAN — el realismo, descompuesto

Your *reality modeling* documentation separates model families: padding
(immediate, latest price, equity, future, future option), slippage, comisiones,
liquidation, buying power, margin calls, short availability, free rate
risk, dividends and margin interest. Each one is replaced separately.

**Lesson for ezur:** our `ExecutionConfig` mixes filling, commission and
slippage on a single object. The three fill models that we just added are
in that direction; The next step is to separate them into objects with their own
contrato.

### Freqtrade — *protections* as first-class citizens

Four protections with lookback window: `StoplossGuard` (N stops in one
periodo → parar), `MaxDrawdown` (con dos modos: *ratios* heredado y *equity*
real), `LowProfitPairs` (pair with profit below threshold → block) and
`CooldownPeriod` (wait after exit). All with `only_per_pair`, `only_per_side`
y desbloqueo por tiempo.

Detail that is worth gold: its own document warns that the `ratios` mode **is not**
the drawdown of the capital curve. A drawdown protection that does not measure the
drawdown es un adorno.

**Lesson for ezur:** we have a losing streak and cooldown, but no keeper
of drawdown on peak capital. It is the protection that is most lacking.

### Hummingbot — connectors and commands, not signals

Market making multi-exchange: conectores estandarizados, *controllers* con
inventory logic, order tracking and inventory budgeting.

**Lesson for ezur:** when the real adapter arrives, the job is not "send
an order", is to reconcile orders and positions against the broker.

### Qlib — decoupled modules and online serving

Data, features, models, strategies, execution and reports as pieces
interchangeable; the same pipeline works in *offline* (research) and *online*
(production) without rewriting. RD-Agent adds LLM agents that propose factors and
They evaluate them in a loop.

**Lesson for ezur:** separating “signal investigation” from “execution” is what
allows the same artifact to be validated and then operated.

### Vibe-Trading — procedencia y puerta de autoridad

Three central ideas, textual from the paper (arXiv 2611.24845, Nov 18, 2026): each
result preserves **source, temporal scope, configuration and execution that
produced**; shared evidence *grounding* allows verification; and one
**explicit authority gate** separates research from actual execution.
In practice: 28 data sources with deterministic *fallback* chains,
19 broker connectors with read/sim/live profiles, 478 alphas compared between
five libraries, “Shadow” accounts to replicate your own rules.

**Lesson for ezur:** our ledger records configuration hashes and
metrics, but not the **dataset hash** nor a `run_id` that groups the execution
complete. Without that, a result is not reproducible, only repeatable.

### TradingAgents — the multi-agent pattern and its fine print

Analysts (fundamental, sentiment, news, technical) in parallel, researchers
bull/bear debating, *trader*, risk team and portfolio manager approving or
rejects. Memory in `trading_memory.md` that **settles** each decision when it expires
your horizon, calculate return and alpha against the regional index, and write a
reflection that the manager reads in the next round. Checkpoint by ticker for
resume interrupted executions.

Its reproducibility section is honest and deserves to be copied in its entirety: LLMs do not
They are neither deterministic nor at a fixed temperature; live data switches between
executions; That is why today's result does not reproduce yesterday's. Your backtest
(paper, §5.1) covers **Jan 1 to Mar 29, 2024**, five technological, against five
baselines (buy & hold, MACD, KDJ+RSI, ZMR, SMA), with the first entry rule
post-decision closing to not use post-closing news.

**Lesson for ezur:** the memory that is settled against the real result is a
cheap and verifiable learning mechanism. And its evaluation window—three
months, five active—is exactly the type of sample that our G4 doors
(minimum 80 operations) would reject.

### ai-hedge-fund — ledger encadenado y mandatos sin tickers

It is explicitly declared “educational”, “the system does not actually make any
trades", but its product engineering is the most mature of the LLM projects:
paper trading with **hash-chained ledger** per fund, approval of the
exact decision before executing, *kill switch*, backtest against benchmark and
mandates that define strategy and capital **without** setting tickers (the universe is
choose by execution).

**Lesson for ezur:** chain the experiment ledger with the previous hash
turns a list of lines into proof that no one inserted a result into
the middle. It's cheap and it's exactly our problem.

### LangAlpha — governed orders

Consent by connection (skill groups), approval by order,
single-use execution token tied to the intent, tool, and hash
the arguments; broker credentials outside the sandbox; *reconcile* that
matches the orders with the broker's records; ledger of each attempt.

**Lesson for ezur:** is the design that our ADR 0.3 should have when
implemente el adaptador. Hoy `LiveConfig` exige `adapter_implemented` y
explicit confirmation: the door exists, but the internal mechanism does not.

### QuantDinger — filtro pre-trade y agentes por MCP

Self-hosted platform: idea → Python code → backtest → paper/live →
monitoring, with an optional **pre-trade decision filter** and via agents
MCP. His advice is prudent: real orders only if they are enabled, start on paper,
claves restringidas.

**Lesson for ezur:** our `RiskManager` is already that filter; what is missing is
expose it with a stable contract (MCP or HTTP) for an agent to query without
be able to skip it.

### The rest, in one line

`OpenBB` agrega datos; `vnpy`, `rqalpha` y `StockSharp` cubren mercados y brokers
that the West ignores; `OctoBot` and `Superalgos` teach that the UI sells; `Jesse`
It is the cleanest crypto backtest to read; `vectorbt` and `backtesting.py` are the
mejor forma de entender equity curves sin infraestructura; `tensortrade`,
`FinRL`, `TradeMaster`, `FinGPT` and `FinRobot` are research material, not
productos.

---

## 4. The “AI trading agent” wave: what is real

**Real:**
- Role decomposition works to *produce reports* and to force
  debate; It is a reasoning technique, not a source of edge.
- The memory settled against results (TradingAgents) and the chained ledger
  (ai-hedge-fund) are verifiable process improvement mechanisms.
- Authority gate and governed orders (Vibe-Trading, LangAlpha) are
  the right answer to the risk of leaving an LLM with a live account.
- The provenance (source, date, configuration, run) is what separates a
  reproducible result of an anecdote.

**No real (o no demostrado):**
- That an LLM predicts prices with a stable advantage. The frameworks themselves
  admit: they recommend research, warn of non-determinism and evaluate on
  ventanas de meses.
- Que las estrellas indiquen rentabilidad. `ai-hedge-fund` dice literalmente que
  does not operate; `TradingAgents` warns that performance varies with model,
  temperatura y el periodo.
- Than a three-month backtest on five technology companies in a bull market
  demuestre algo. Con nuestras puertas, ese experimento ni se registra.

**Honest conclusion:** today the “best AI bot” is the one that **does not let the AI
touch the capital**. AI provides research, hypothesis generation,
explanation and operation; execution must remain deterministic, with
hard limits and audit.

---

## 5. What ezur copies, in order of value

| # | Idea | Origin | Where is it going | How to check |
|---|---|---|---|---|
| 1 | Drawdown Guardian on Capital Peak | Freqtrade (`MaxDrawdown` in equity mode) | `server/risk.py`, `RiskConfig.max_drawdown_pct` | test: equity drops 5% from peak → entry rejected |
| 2 | Hash Chained Ledger | ai-hedge-fund | `server/experiments.py` (`prev_hash`, `chain_hash`, `verify_chain`) | test: editing a middle line breaks the chain |
| 3 | `dataset_hash` + `run_id` per run | Vibe-Trading | `build_record`, simulation reports | test: same dataset and config → same `run_id` |
| 4 | Decision report settled against the result | TradingAgents | table `decisions` + settlement job | test: overdue decision calculates return and alpha |
| 5 | Governed Orders (single-use token, hash args) | LangAlpha | `server/broker/` (future) | double submission test rejected |
| 6 | Same day backtest/live parity | Nautilus | `tests/test_parity.py` | same day, same fills, deviation 0 |
| 7 | Decomposed realism in model families | LEAN | `ExecutionConfig` refactor | tests per family |
| 8 | Supplier chains with `local:` without fallback | Vibe-Trading | `server/market/` | test: `local:` never goes online |
| 9 | Filtro pre-trade expuesto por contrato | QuantDinger | `server/api.py` | test de contrato |
| 10 | Run directory with strategy, trades and equity | Vibe-Trading | `reports/runs/<run_id>/` | test: artifacts present and hashed |

Lo que **no** copiamos: personas de inversores famosos como sustituto de un
model (ai-hedge-fund), multi-agent debate as capital decision layer
(TradingAgents), infinite UI telemetry (Superalgos), or frameworks that are not
actualizan desde 2024.

---

## 6. Cierre

The open source market is mature in **infrastructure** and young in
**validation**. The best engines (Nautilus, LEAN) hardly talk about
profitability; the most popular AI projects (TradingAgents, ai-hedge-fund) are
They declare research and admit not operating or not being deterministic. That asymmetry
It is ezur's opportunity: not to compete in stars or agents, but in the
The only thing that nobody publishes, **a reproducible result with its verdict and its
cadena de custodia**.

Sources: GitHub API (2026-11-23), READMEs and documentation for each project,
arXiv 2412.20138 (TradingAgents) and arXiv 2611.24845 (Vibe-Trading), documentation
de *reality modeling* de QuantConnect y de *protections* de Freqtrade.
