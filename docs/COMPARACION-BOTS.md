# Bot comparison: ezur-bot vs Freqtrade, Hummingbot, Jesse, OctoBot, Superalgos, backtesting.py and vectorbt.pro

Date: 2027-01-01. Round: 0.41.0.

This note compares ezur-bot with seven open tools a trader usually looks at
when choosing a bot or a backtest library. The comparison is about features
that matter for honest validation: real costs, funding, out-of-sample splits,
look-ahead checks and risk controls. Each cell is one of `yes`, `partial`,
`no` or a short note. The notes come from each project's public docs and
code at the end of 2026, plus the earlier review in
[INVESTIGACION_COMPETENCIA.md](INVESTIGACION_COMPETENCIA.md). Where a feature
is only a plugin or a manual recipe it is marked `partial`, not `yes`.

## 1. The matrix

| Capability | ezur-bot | Freqtrade | Hummingbot | Jesse | OctoBot | Superalgos | backtesting.py | vectorbt.pro |
|---|---|---|---|---|---|---|---|---|
| Backtest engine with fees | yes: taker/maker bps, slippage ticks, half spread | yes: fee + slippage per pair | partial: mostly live; backtest is not the focus | yes: fee per order | yes: simulated trading with fees | yes: backtesting engine | yes: fixed, relative or callable commission, spread, margin | yes: fees and slippage |
| Funding fee in backtest | yes: Binance funding CSV per coin (BTC, ETH, SOL, XRP and the 9 unseen holdout coins), applied to open swaps | yes: funding fee per pair | partial: live funding on swaps; backtest limited | partial: funding is not a first-class backtest input | no: not documented as a backtest input | no: not documented | no | no: fee model only |
| Walk-forward / train-test split | yes: pre-registered train 2020-2024, test 2024-2026, 3 yearly folds, grid chosen on train; nested walk-forward re-chooses the base params inside each rolling 2-year train window only and judges the frozen choice on the next unseen year | partial: `backtesting` per timerange; walk-forward is a manual recipe | no | yes: strict train/test optimize and walk-forward | partial: simulated trading over time, no strict split | partial: manual over data ranges | no: manual loops | yes: `Splitter.from_rolling` and time-series CV |
| Look-ahead bias check | yes: `python -m server.strategy_audit` replays the strategy on full and cut data, replays state and suffixes, checks 89 indicator probes and runs a full-engine order-path audit (real portfolio engine on full vs cut data, trades and equity before the cutoff must match, with canaries); the `strategy_audit` repo agent check runs it, and `oos_validation` and `nested_walk_forward` reject train/test overlap | yes: `lookahead-analysis` command | no | partial: train/test split helps, no analyzer | no | no | no | partial: splitter prevents leakage by construction |
| Recursive indicator analysis | yes: `python -m server.strategy_audit` compares the strategy and 89 indicator probes on the full history and shorter suffixes; canary bug caught | yes: `recursive-analysis` command | no | no | no | no | no | no |
| Monte Carlo | yes: bootstrap draws in the research gate and trade-shuffle stats in the paper goal | partial: via plotting/backtest helpers | no | yes: 1000 trade-shuffle scenarios | no | no | no | partial: custom with arrays |
| Parameter search | yes: `python -m server.param_search` grid, random or serial search (coarse random then one-parameter refine moves around the best coarse candidate) over train only, one frozen test judgment with the walk-forward rule (small, serial, no Optuna) | yes: hyperopt with Optuna | no | yes: optimize | partial: strategy settings | yes: data mining and optimizer | no | partial: custom with arrays |
| Regime filter (ADX/DI, BB width, ATR, MA separation) | yes: ADX/DI, Bollinger bandwidth, ATR percent, slope and SMA separation | partial: via custom filters | no | partial: via custom filters | partial: via strategies | partial: via visual blocks | no: strategy code | no: strategy code |
| ATR sizing | yes: ATR stop, fixed fractional, vol target and Kelly sizing | partial: stake amount and custom stake | no | partial: position sizing options | yes: risk 0-1 | partial: visual money management | no | partial: custom |
| Circuit breakers | yes: daily loss limit, loss-streak cooldown, soft drawdown brake, max drawdown halt | partial: `protections` (cooldowns, stop loss) | partial: kill switch | no: not built in | partial: risk settings | no | no | no |
| Trailing stop | yes: trailing target and chandelier | yes: trailing stop loss | yes: trailing stop executor | yes: trailing stop | yes | yes | partial: manual | partial: manual |
| Time limit on a trade | yes: `max_hold_bars` | partial: custom exit | yes: time limit in triple-barrier executor | no: not built in | no | no | no | no |
| Multi-exchange | no: OKX public candles and Binance funding CSV only | yes: ccxt, 100+ exchanges | yes: many exchanges | partial: a few exchanges | yes: several exchanges | partial: connectors | no | no |
| Multi-symbol portfolio | yes: 5 coins, `max_concurrent`, open risk cap, yearly coin list | yes: multi-pair | yes: many markets | yes: multiple routes | yes: portfolio | yes: many markets | no: one asset at a time | yes: portfolio arrays |
| Paper / dry run | yes: paper engine, forward test, replay and shadow | yes: dry run | yes: paper trade mode | yes: paper trading | yes: simulated trading | yes: paper trading | no: backtest only | no: backtest only |
| Live trading | no: never places real orders by design | yes | yes | yes | yes | yes | no | no |
| Dashboard | yes: local web dashboard | yes: FreqUI | partial: Hummingbot Dashboard | yes: Jesse UI | yes: web UI | yes: visual designer | no | no: notebooks |
| Data download | yes: OKX candles and funding CSVs with manifests | yes | yes | yes | yes | yes: data mining | no: you bring the data | partial: you bring the data |

## 2. What each tool is good at

- **Freqtrade** is the most complete crypto bot: many exchanges, dry run,
  live, a web UI and a real hyperopt. Its weak spot is statistical
  discipline: hyperopt fits in-sample and the look-ahead and recursive
  analyzers warn but do not block a deploy.
- **Hummingbot** is an execution tool. Its executors (triple barrier:
  stop, take, time, trailing) are a good idea for any strategy, but its
  backtester is thin.
- **Jesse** has the cleanest research workflow of the group: strict
  train/test optimize, Monte Carlo trade shuffling and walk-forward. It
  is crypto only and live is limited to a few exchanges.
- **OctoBot** is a user-friendly live and simulated bot with a risk score
  from 0 to 1 and a portfolio view. Validation tools are basic.
- **Superalgos** is a visual designer with data mining, backtesting and
  paper trading. It is heavy to automate from code.
- **backtesting.py** is a small and correct backtest library: commission,
  spread and margin are first class, but it has no funding, no live and
  no validation tools.
- **vectorbt.pro** is the strongest for vectorized research: rolling
  walk-forward splitters and time-series CV are built in. It has no live
  trading and no funding model.

## 3. What ezur-bot has and lacks

ezur-bot has the validation side that most bots leave to the user: real
fees, funding (including the 9 unseen holdout coins), a pre-registered
out-of-sample window, yearly folds, an unseen-coin holdout, a nested
walk-forward that re-chooses the base params inside each train window only,
a look-ahead analyzer, a recursive-indicator analyzer, a full-engine
order-path audit, a general train-only parameter search (grid, random or
serial), result checks that reject look-ahead and inconsistent verdicts, a
paper forward test with a 40-trade gate, and a repo agent that fails a
cycle when the saved walk-forward result, the holdout, the nested
walk-forward or the strategy audit is missing or broken. It also has the
risk controls (daily loss limit, loss-streak cooldown, soft drawdown brake,
trailing stop, time limit) and the regime filter that the 0.39.0 round
tested out of sample.

What ezur-bot lacks, compared with the tools above:

- **Live trading and exchange adapters.** ezur-bot is a paper terminal by
  design. Freqtrade, Hummingbot, Jesse, OctoBot and Superalgos can send
  real orders.
- **Many exchanges.** Data comes from OKX candles and Binance funding
  CSVs; there is no ccxt layer and no per-exchange fee table.
- **A hyperopt-scale optimizer.** `server/param_search.py` does a general
  grid, random or serial search (coarse random then one-parameter refine
  moves) on train only with one frozen test judgment, but it is small and
  serial: no Optuna-style adaptive search, and the light-mode runner caps a
  search at a few candidates (a two-year train window takes about a minute
  per candidate on 5 coins).
- **A vectorized research engine.** backtesting.py and vectorbt.pro run
  thousands of parameter sets faster than the event engine here.

## 4. What this round entered and what it rejected

The 0.39.0 walk-forward tested five ideas on the shipped 4h profile
(train 2020-2024, test 2024-2026, real taker fees, slippage and funding):

- **Accepted**: the regime filter (Bollinger bandwidth above 3%, ATR above
  0.5% of close, trend slope over 10 bars, SMA(50) separation 0.5%; out-of-sample
  profit factor 2.605 over 223 trades against the baseline 2.453 over 370), the
  30% volatility target (2.674 over 373 trades) and the circuit breakers (2
  losses in a row pause 240 minutes and a 1% daily loss cap; 2.493 over 368
  trades). The three together passed the same rule with profit factor 2.634
  over 223 trades and a 7.17% max drawdown (baseline 29.19%) and now ship in
  `profiles/okx/config.json`.
- **Rejected**: the fee-aware minimum edge (`max_cost_r` 0.02: out-of-sample
  profit factor 2.164 over 268 trades) and the 84-bar time limit
  (`max_hold_bars` 84: 2.313 over 373 trades), both below the baseline 2.453.

The exact numbers, the chosen grid value and the accept or reject reason for
each idea are in [research/round-0.39.0.md](research/round-0.39.0.md) and in
`config/walk-forward.json`. A rejected idea stays documented, not silently
dropped.

The 0.40.0 round entered no profile change and rejected the shipped profile
on unseen coins:

- **Unseen-coin holdout** (`config/walk-forward-holdout.json`): the shipped
  combined profile and the frozen baseline on the 9 other OKX 4h coins (ADA,
  AVAX, BNB, DOGE, DOT, ETC, LINK, LTC, NEAR) over 2024-2026, three yearly
  folds. Shipped: profit factor 1.197 over 341 trades, net 2,413.97, max
  drawdown 8.0%, fees 506.97, funding 0.00. Baseline: profit factor 1.174 over
  518 trades, net 4,946.29, max drawdown 21.75%, fees 1,170.34. Verdict:
  **weak** (profit factor below the 1.335 gate bar); the shipped profile beats
  the baseline on profit factor, drawdown and fees but not on the gate bar.
- **Entered**: the look-ahead analyzer, the recursive-indicator analyzer (with
  two honest library findings: `price_volume_trend` and `klinger` depend on
  the start of the history), the `strategy_audit` repo agent check and the
  general train-only parameter search.

The details are in [research/round-0.40.0.md](research/round-0.40.0.md).

The 0.41.0 round entered no profile change and rejected the nested walk-forward
on profit factor:

- **Unseen-coin holdout with real funding** (`config/walk-forward-holdout.json`):
  the same 9 coins and window with real Binance funding CSVs for all 9 coins
  and a per-coin diagnostic block. Shipped: profit factor 1.421 over 328
  trades, net 5,179.61, max drawdown 7.97%, fees 507.79, funding -306.09.
  Baseline: profit factor 1.313 over 506 trades, net 9,154.48, max drawdown
  21.76%, fees 1,203.04, funding -710.11. Verdict: **confirmed** (above 1.335
  and above the baseline); the 2025 fold is still below the bar (1.105) and the
  coin spread is wide (AVAX 0.326 to DOGE 3.164), so the verdict is a
  validation only and no profile changes.
- **Nested walk-forward** (`config/walk-forward-nested.json`): 4 pre-registered
  base-param candidates chosen on each two-year train window only and judged on
  the next unseen period. All three folds chose the shipped base params on
  train; test PF 3.898 (2024, rejected), 1.586 (2025, accepted against the
  baseline 1.314) and 2.711 (2026, rejected); combined nested OOS PF 2.780 over
  222 trades, net 16,160.09, max drawdown 4.91% against the baseline 2.813 over
  372 trades, net 49,396.40, max drawdown 13.11%. Verdict: **rejected** (below
  the baseline on profit factor, though with a third of the drawdown).
- **Entered**: the full-engine look-ahead audit (`engine_lookahead_analysis`
  with an engine canary, inside `strategy_audit`), the serial refine mode of
  the parameter search, the 23rd repo agent check (`nested_walk_forward`) with
  its flag action and a fourteenth verify action, the nested block and holdout
  funding/per-coin rows in `GET /api/gate` and the Simple home gate card.
- **Rejected**: the nested walk-forward as a profile change (PF 2.780 against
  the baseline 2.813) and the serial search run (PF 3.556 against the 2024
  fold baseline 4.258; tool test only, the fold is inside the used window).

The details are in [research/round-0.41.0.md](research/round-0.41.0.md).
