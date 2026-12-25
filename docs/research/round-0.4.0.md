# Round 0.4.0: the native research agent, the enriched journal and the strict gate

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

This round adds a native research agent to the bot. It reads an enriched
trade journal, finds what worked and what went wrong with a deterministic
attribution engine, writes one or two hypotheses down before any test runs,
and sends them to the same strict gate the research rounds use. Only a
proposal that passes every bar is promoted; the rest is kept in memory so
the agent never repeats a failed idea.

## What the web says about LLM hypothesis generation, pre-registration and multiple testing

- **Hypothesis first, not data first.** LeetQuant, "Hypothesis-Driven
  Research" (https://leetquant.org/learn/qr08-backtesting/hypothesis-driven-research):
  start from a mechanism, write a pre-registration spec (universe, dates,
  signal, construction, statistic, fail rule) before touching the data, and
  keep a research log that counts every trial, including the ones that were
  thrown away. Four binary choices already make 16 variants, so the log is
  the only honest count.
- **Multiple testing is the tax on trying many ideas.** LeetQuant, "Multiple
  Testing in Strategy Research"
  (https://leetquant.org/learn/qr08-backtesting/multiple-testing-strategies):
  with 20 independent tests at a 5% level the chance of at least one false
  positive is 1 - 0.95^20 = 64%, and 92% for 50 tests. Bonferroni divides
  the level by the number of tests (p <= alpha / m); Holm and
  Benjamini-Hochberg are less strict; a Sharpe haircut and the probabilistic
  Sharpe ratio (PSR) adjust the effect size; the deflated Sharpe ratio (DSR)
  sets the null Sharpe to the expected maximum of N trials, so it needs an
  honest N and the dispersion of the trial Sharpes.
- **A trial protocol with a hashed registration.** SIROS, "5.09 The trial
  protocol" (https://siros-research.com/quant-path/lessons/5.09/): stages
  Idea -> Registration (hashed) -> Development -> Validation (walk-forward
  plus DSR with the full trial count) -> Lock-box -> Paper/live. A failed
  idea is not rescued with a new variant; the trial budget is finite.
- **An append-only hypothesis register.** Quanthedge, "The Hypothesis
  Register and the Stage-Gate Funnel"
  (https://www.quanthedgeai.com/blog/the-hypothesis-register-and-the-stage-gate-funnel/):
  write the hypothesis before the data, count the trials before the run and
  not after, gate G0 checks the mechanism, gate G1 is an admission
  checklist, and the catalog is a grid of mechanism x universe x regime.
- **Deflated Sharpe ratio.** Bailey and Lopez de Prado, "The Deflated Sharpe
  Ratio: Correcting for Selection Bias, Backtest Overfitting and
  Non-Normality" (Journal of Portfolio Management, 2014,
  https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf): the DSR
  discounts a Sharpe ratio by the number of trials, the skew and the
  kurtosis of the returns, and the variance of the trial Sharpes.
- **The expected maximum of N trials.** Bailey, Borwein, Lopez de Prado and
  Zhu, "Pseudo-Mathematics and Financial Charlatanism"
  (https://www.davidhbailey.com/dhbpapers/backtest-pseudo.pdf):
  E[max_N] is about (1 - gamma) Z^-1[1 - 1/N] + gamma Z^-1[1 - 1/(N e)],
  and the minimum backtest length grows like 2 ln(N) / SR^2. More trials
  need a longer test and a higher bar.
- **A t-statistic above 3.** Harvey, Liu and Zhu, "... and the Cross-Section
  of Expected Returns" (Review of Financial Studies, 2016): after counting
  the many factors that were tried, a new factor needs a t-statistic above
  3.0, not 2.0.
- **LLM idea agents with structure and originality.** AlphaAgent (KDD 2025,
  https://dl.acm.org/doi/10.1145/3711896.3736838): an idea agent writes each
  hypothesis with observations, knowledge, justification and specification;
  it measures originality with AST similarity, checks hypothesis-factor
  alignment and controls complexity. "Automate Strategy Finding with LLM in
  Quant Investment" (arXiv 2409.06289) and "Interpretable
  Hypothesis-Driven Trading" (arXiv 2512.12924) report the same lesson:
  the LLM proposes, the data decides, and the out-of-sample result must be
  reported even when it is weak (the latter reports a p-value of 0.34 over
  34 out-of-sample periods).
- **What survives honest testing.** "What Survives Honest Testing? A
  Pre-registered Test of Eleven Trading Signals" (SSRN 7553278): the rules
  were fixed before the run; only trend following survived, and it became
  borderline once all the trials were counted.

The design below follows those lessons: the agent only writes hypotheses
(never metrics), every proposal is pre-registered and hashed before the
gate, the gate counts every trial in the deflated Sharpe and the Bonferroni
p-value, and a failed idea stays in memory.

## What was built

### The enriched trade journal

`server/journal_features.py` reads the 4h candles at the entry bar and
writes one feature row per closed trade and per skipped signal:

- symbol, side, entry, exit, stop, target, R multiple, net PnL, exit reason,
  open and close time, hold time in hours and bars;
- MFE and MAE in R, the giveback (MFE minus the realized R) and the share of
  the best move the exit kept;
- weekday, hour and month of the entry;
- ATR(14) as a percent of the close, ADX(14), RSI(14), distance to the
  trend filter, breakout distance in ATR, channel side, volume against its
  20-bar average, close strength in the bar range, momentum;
- BTC against its SMA(200), BTC 30-day annualized volatility and the regime
  bucket (above/below x low/normal/high), the daily-return correlation with
  BTC, the funding rate at entry in bps, the tags and the note.

The engine saves the rows in `trade_features` (migration v8) for closed
trades and for skipped signals: outside the window, stale data, edge below
cost, funding too high or too low, a decision that was not approved, a
stale signal, a cooldown, the strategy's own confirmation filter (ADX, RSI,
volume, breakout, ATR, momentum, slope, weekday, month) and the other risk
rejections. The journal is only written in paper, live and dry-run modes.

### The deterministic attribution engine

`server/attribution.py` groups the saved rows by symbol, side, exit reason,
weekday, hour, month, regime, BTC trend, BTC volatility, ATR, ADX, RSI,
funding, correlation, breakout, trend distance, hold time, channel side,
volume, close strength, tag and note. Every bucket reports trades, wins,
losses, win rate, expectancy in R, profit factor, net, average MFE and MAE,
what was left on the table and the share of the best move the exit kept.
A bucket needs at least 5 trades to be named a lesson. The top three wins
and the top three mistakes are named; the skipped signals are counted by
reason. There is no AI in this step: plain counts and averages.

### The native research agent

`server/agent.py` runs one round at a time:

1. Reads the attribution and the memory (every proposal ever tested).
2. Looks for a negative bucket (expectancy at or below -0.05 R and net
   below zero) and maps it to one engine-supported strategy parameter:
   weekday or month exclusion, ADX floor or cap, RSI floor, cap or band,
   ATR floor or cap, breakout floor or cap, trailing stop, initial stop,
   channel length, trend filter, long only, volume filter, close strength.
3. Writes each hypothesis as plain JSON: name, rule, params, why, expected
   effect and the bars it must pass. The expected effect is written before
   the gate runs.
4. Never proposes a signature already in memory, and leaves a family alone
   after two failures.
5. Runs the strict gate on every proposal and keeps the result in memory.
6. Promotes only a proposal that passes every bar, as a new strategy
   version (`agent-<round id>`). The promotion changes strategy params only;
   risk settings are never touched.
7. Can roll back to any earlier version (`rollback-<version>`).

The agent never computes a metric. The attribution engine counts, the gate
backtests, and the agent only writes hypotheses. The schedule is weekly
(Sunday 06:00 UTC) by default, can be set to daily or off with
`EZUR_AGENT_SCHEDULE`, and only runs in paper mode with at least 5 closed
trades.

### The strict gate

`server/agent_gate.py` runs the same pipeline as the research rounds:

1. Strategy backtest with the real engine on the 8 active coins (BTC, ETH,
   SOL, XRP, AVAX, ETC, FIL, NEAR).
2. Portfolio replay with the shipped construction and brake.
3. Bars: 7-year CAGR above 53.79%; closed drawdown at most 14.97%; marked
   drawdown at most 15.74%; no losing year; at least 300 trades; net
   without the best trade above 373,596.56; 2024-2026 fresh net above
   73,235.50 with closed drawdown at most 14.97% and marked drawdown at
   most 26.21%; no fresh losing year.
4. Re-run on the 28 base coins and on the 40-coin pool with the same bars.
5. Real engine check on 2026 only and 2024-2026: the engine matches the
   replay within 5% or the difference is explained by the live engine's
   slot cap (the same rule the research rounds use).
6. Monte Carlo: 2000 one-year draws, seed 1; chance of ruin at most 5%,
   chance of a losing year at most 10%, median return above 0, p95
   drawdown at most 20%.
7. Walk-forward: 5 expanding folds over the last 70% of the window; at
   least 4 of 5 folds positive and the out-of-sample profit factor at
   least 1.3.
8. Multiple testing: deflated Sharpe at least 0.95 against the baseline,
   every proposal tested and the 28 ideas of round 0.3.9 (30 or more
   trials); Bonferroni p below 0.05 / trials.

### The dashboard card

The "AI research" card is in Simple and Advanced. It shows what the bot
learned (the top wins and the top mistakes from the journal), the last
round's proposals with the rule, the why, the expected effect and the gate
verdict, the memory count, the schedule and the active strategy version.
Advanced adds the run button and the rollback rows.

## What was tested

- Pre-registration: `docs/research/round-0.4.0-preregistration.md` (sha256
  `fa57a44696dd025b...`, written before the gate ran).
- Strategy note with every number: `docs/research/round-0.4.0-strategy.md`.
- Raw report: `docs/research/round-0.4.0-report.json`.
- Script: `tools/run_400_agent.py`.

### Baseline

The 0.3.9 shipped construction on the 7-year window: 922 trades, profit
factor 2.225, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%,
marked drawdown 15.74%, no losing year. Without the best trade the net is
391,498.50 by trade sum and 373,596.56 by replay. The 2024-2026 fresh
window: 475 trades, net 73,235.50, closed drawdown 14.97%, marked drawdown
26.21%. Daily Sharpe of the baseline replay: 0.130133 over 600 days.

### What the attribution found

Over the 922 closed trades the top mistakes were:

- RSI mid (40-60): 87 trades, 20% wins, -0.41 R each, PF 0.38, net -36,642.56.
- coin FIL: 71 trades, 20% wins, -0.39 R each, PF 0.59, net -391.21.
- regime below_high (BTC below its SMA(200) with high volatility): 95
  trades, 20% wins, -0.38 R each, PF 0.39, net -10,962.76.

The top wins were:

- month November: 68 trades, 37% wins, +0.41 R each, PF 10.66, net +189,424.88.
- month January: 72 trades, 46% wins, +0.34 R each, PF 6.74, net +96,644.48.
- channel side above: 139 trades, 37% wins, +0.17 R each, PF 2.96, net +81,423.41.

The exits left 1.23 R on the table on average and kept -6% of the best
move (the mean R multiple is slightly negative while the dollar net is
positive: the 0.2.76 rows size positions by volatility, so the winners
carry a larger initial risk than the losers; the R multiple is the true
`pnl / initial risk` the engine records, not the budget return).

### The memory

The agent started with 12 ideas from round 0.3.9 already tested and failed:
6 strategy variants (ADX cap 35 and 40, breakout cap 1.5 and 2.0, RSI bands
40-70 and 50-80) and 6 month filters (August, December, June, May to
September, the third quarter, September). The families `adx_max`,
`max_breakout_atr`, `rsi_band` and `month_exclude` are blocked after two
or more failures.

### The proposals and the gate

| Proposal | Family | Result | 7-year CAGR | Trades | Net | Closed DD | Marked DD |
|---|---|---|---|---|---|---|---|
| Trailing stop 3 ATR | trail_atr_k | failed | 28.68% | 1071 | 121,025.74 | 19.49% | 20.29% |
| RSI floor 60 | rsi_min | failed | 44.18% | 405 | 298,772.11 | 19.45% | 19.75% |
| Skip Saturday entries | weekday_exclude | failed | 42.34% | 860 | 270,954.92 | 14.43% | 14.82% |

Every proposal failed at the first gate stage (the 8 active coins) on the
7-year CAGR bar. The RSI floor also had a losing year (2022). The gate did
not need to run the 28-coin, 40-coin, engine, Monte Carlo, walk-forward or
multiple-testing stages.

### Decision

No proposal passed every bar. The strategy, the profile and the coin list
stay as in round 0.3.9. The three failed ideas are now in the agent's
memory, so the next round will not propose them again and will look at
other families (the initial stop, the channel length, the trend filter,
volume and close strength).

## Honest notes

- The gate is strict on purpose: a proposal must beat the baseline's
  without-best replay net (373,596.56) and keep the 7-year CAGR above
  53.79% with drawdowns at or below 14.97% / 15.74%. A tighter trail or a
  filter that cuts trades lowers the CAGR, so most ideas will fail. That is
  the point: the bar is the shipped strategy, not a weak null.
- The engine match bar accepts a difference within 5% or one explained by
  the live engine's slot cap, the same rule the research rounds use. The
  baseline itself is 10.61% off on 2024-2026 (engine 66,308.63 against
  replay 74,182.58) and 1.02% off on 2026 only; a strict 5% on both would
  fail the baseline.
- A round is not free: the first stage backtests 8 coins (about 4 minutes),
  and a proposal that passes it runs 20 more coins and then 12 more (about
  18 minutes in total). The in-app round runs in a background thread and
  the card shows the progress. The default is weekly, at most 2 proposals
  per round.
- The agent only proposes strategy parameters the engine already supports.
  It never touches risk settings, the coin list, the timeframe or real
  money.
- The attribution uses the true R multiple (`pnl / initial risk`), the same
  number the engine's edge and risk sizing labs use. The 0.2.76 rows size
  positions by volatility, so the mean R can be slightly negative while the
  dollar net is positive; the bucket comparisons are still apples to apples.

## Files

- `server/journal_features.py` — the feature row for closed trades and
  skipped signals.
- `server/attribution.py` — the deterministic attribution engine.
- `server/agent.py` — the native research agent, memory, promotion and
  rollback.
- `server/agent_gate.py` — the strict gate.
- `server/migrations.py` — migration v8: `trade_features`, `agent_rounds`,
  `agent_proposals`, `strategy_versions`.
- `server/db.py` — the store methods for the journal, the memory and the
  versions.
- `server/engine.py` — saves the features on close and on every skip.
- `server/api.py` — `GET /api/agent`, `GET /api/attribution`,
  `POST /api/agent/run`, `POST /api/agent/rollback`.
- `server/main.py` — the weekly agent loop.
- `frontend/src/agent.ts`, `frontend/src/pages/SimpleDashboard.tsx`,
  `frontend/src/pages/AutoTrading.tsx` — the "AI research" card.
- `tools/run_400_agent.py` — the offline round that wrote the report.
- `tests/test_round400.py`, `frontend/src/__tests__/agent-400.test.tsx`.
