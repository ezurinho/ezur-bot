# Round 0.5.0: hour-of-day entry filters, 30-day momentum filter, trend filter in days and agent memory

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

This round adds one new strategy knob (hour-of-day entry filter), one new
journal feature (30-day momentum), two new agent rules (hour filter and
momentum filter) and a clearer memory (blocked families and the closest
failed idea). It then tests 12 hour filters, 16 strategy variants and 6
combinations against the same pre-registered bars as rounds 0.3.9 and 0.4.0.

## What the web says about intraday patterns, funding hours and agent memory

- **Crypto trades at tea time.** Brauneis, Mestel and Theissen, "The crypto
  world trades at tea time: intraday evidence from centralized exchanges
  across the globe" (Review of Quantitative Finance and Accounting 64,
  275-304, 2025; published 10 June 2024,
  https://link.springer.com/article/10.1007/s11156-024-01304-1): 1,940
  currency pairs on 38 exchanges on five continents, 24 hours a day and
  seven days a week. Time-of-day patterns in trading activity, volatility
  and liquidity are pronounced and remarkably similar across exchanges, time
  zones and pairs; activity, volatility and illiquidity all peak between
  16:00 and 17:00 UTC.
- **The ETF fixing window.** "Trading to the fixing: Bitcoin's intraday
  volume and the New York benchmark window after the spot ETFs" (Finance
  Research Letters 113, 110932, December 2026; SSRN 7384239): five-minute
  data 2020-2026; intraday activity concentrates around the 15:00-16:00 New
  York window that US spot Bitcoin ETFs use to value their holdings, and the
  concentration is stronger after the funds launched in January 2024. The
  paper is explicit: "Hour of day predicts trading volume and volatility,
  but not return direction." An hour filter is therefore a cost and noise
  filter, not a directional edge.
- **Quarter-hour bursts.** Kim and Hansen, "The Quarter-Hour Effect:
  Periodic Algorithmic Trading and Return Predictability in Cryptocurrency
  Futures" (arXiv 2607.09426, 10 July 2026): six Binance perpetual
  contracts; periodic bursts in volatility and volume at one-, five- and
  quarter-hour marks; order imbalance at quarter-hour openings forecasts
  4-to-12-hour returns, weaker at finer marks. The 4h fill bars sit on
  these boundaries, so the fill hour is where the noise concentrates.
- **Funding hours.** Memon, Anklesaria-Dalal and Mishra, "Extreme Perpetual
  Futures Funding and Subsequent Bitcoin Returns: Intraday Evidence from
  Binance" (AIJMR 4(4), 2026, doi 10.62127/aijmr.2026.v04i04.1493): Binance
  BTCUSDT funding from 10 September 2019 to 10 August 2026, 15-minute spot
  prices; extreme funding is classified ex ante by its 180-day percentile.
  Extreme negative funding is followed by an average 24-hour return of
  0.506% (significant under t, Wilcoxon and directional tests); extreme
  positive funding has no comparable effect. The relation is nonlinear,
  asymmetric and horizon dependent. The 4h fill hours 00, 08 and 16 UTC are
  the funding settlement hours.
- **Dynamic trailing stops and trend following.** Nguyen, "Systematic
  Trend-Following with Adaptive Portfolio Construction: Enhancing
  Risk-Adjusted Alpha in Cryptocurrency Markets" (arXiv 2602.11708, 12
  February 2026): AdaptiveTrend on 6-hour bars over 150+ pairs, 2022-2024,
  Sharpe 2.41, max drawdown -12.7%, Calmar 3.18; a dynamic trailing stop
  calibrated to intraday volatility regimes, monthly adaptive selection and
  a 70/30 long-short split. Rozario, Holt, West and Ng, "A Decade of
  Evidence of Trend Following Investing in Cryptocurrencies" (arXiv
  2009.12155): 255% walk-forward annualized returns and strong bear-market
  diversification. "Robust Edge or Backtest Illusion? Out-of-Sample Evidence
  on Trend-Following Strategies for Bitcoin" (doi
  10.61996/economy.v4i1.133): daily BTC 2013-2026, 4,944 observations, 15
  bps per side and funding; the ensemble adds value through drawdown
  control, not raw alpha.
- **Agent memory must be gated, not accumulated.** Heil, Pramov and Gong,
  "On the Role of Tools in Agentic LLM-Based Trading Systems" (CEUR-WS
  Vol-4283, paper 196, FinMMEval Lab at CLEF 2026): tool quality materially
  affects results, while short-term reflective memory over past decisions
  consistently deteriorates them, suggesting naive memory amplifies recency
  bias and market noise. Chen et al., "A Lesson Is a Hypothesis: Gated
  Counterfactual Memory for Co-Evolving LLM Game Agents" (arXiv 2612.36782):
  a lesson is kept only when a counterfactual re-simulation shows it adds
  value. Yin et al., "From Reflection to Co-Evolution: Self-Evolving Agents
  with Locally Verified Memory" (arXiv 2611.10382): Anchor tests the shift
  magnitude and the source-role alignment before retaining a memory, with up
  to 19.9% higher success rate and 41% fewer memory cards. The lesson for
  this bot: keep only ideas the gate actually tested, never repeat a failed
  signature, leave a family alone after two failures, and show the closest
  failed idea so the memory teaches something.

## What was built

### The hour-of-day entry filter

`server/strategy/channel_trend.py` gets `excluded_entry_hours` (UTC hours
0..23 of the fill bar, default empty, validated and sorted). The check runs
on the fill bar like the weekday and month filters: with 4h bars the fill
hours are 00, 04, 08, 12, 16 and 20 UTC. The confirm note adds
"no 16:00 UTC entries" when set. The snapshot strategy block and the Simple
home's channel watch line carry the list, so the home says "No new entries
at 16:00 UTC." when the next fill falls on an excluded hour.

### The 30-day momentum feature

`server/journal_features.py` now always computes `momentum_30d_pct` (the
30-day return at the entry bar, 180 bars on 4h) next to the strategy's own
momentum filter. `server/attribution.py` groups it into `momentum_bucket`
(down below -5%, flat, up above 5%).

### The agent

- Two new rules: `rule_hour` maps a negative hour bucket ("12-18 UTC") to
  `excluded_entry_hours` for those hours; `rule_momentum` maps a negative
  30-day momentum bucket to `momentum_days 30` with `momentum_min 10` or
  `20`.
- The default is now 3 proposals per round (hard cap 3), from 2.
- The payload memory carries `blocked_families` (families with two
  failures) and `closest` (the failed idea with the highest evidence
  score). Both cards show them: "Blocked families: ..." and "Closest idea:
  ...".
- The gate summary keeps the candidate score so the memory can rank the
  failed ideas.

## What was tested

- Stage A: 12 hour-of-day entry filters on the baseline 28-coin trades
  (skip 00, 04, 08, 12, 16, 20; skip the funding hours 00/08/16; skip
  00+16; skip 04+20; skip Asia 00/04/08; skip US 12/16/20; skip 12+16).
- Stage B: 16 strategy variants on the 8 active coins: 30-day momentum
  filter at 5, 10 and 20%, 90-day momentum at 10 and 20%, trend filter in
  days 30, 45 and 60, stop 3.25 and 3.5 ATR, trailing 3.5 ATR, channel 26
  and 34, filter 250 bars, ADX floor 28 and 30.
- Stage C: 6 pre-registered combinations of an hour filter and a strategy
  variant.
- Bars: the same as rounds 0.3.9 and 0.4.0 (7-year CAGR above 53.79%,
  closed drawdown at most 14.97%, marked drawdown at most 15.74%, no losing
  year, at least 300 trades, net without the best trade above 373,596.56,
  2024-2026 fresh net above 73,235.50 with drawdowns 14.97% / 26.21%, real
  engine match within 5%, Monte Carlo 2,000 draws, 5 walk-forward folds,
  deflated Sharpe at least 0.95 and Bonferroni p below 0.05 / n_trials).

## Results

No idea passed every bar. The strategy, the profile and the 2027 coin list
stay as in round 0.3.9.

- Baseline (0.3.9 shipped construction, 7 years): 922 trades, profit factor
  2.23, win rate 30.1%, net 483,584.25, 7-year CAGR 53.79%, closed drawdown
  14.97%, marked drawdown 15.74%, no losing year. Without the best trade:
  net 373,596.56, CAGR 48.52%. 2024-2026 fresh start: 475 trades, net
  73,235.50, closed drawdown 14.97%, marked drawdown 26.21%, no losing year.
- Stage A (12 hour filters): all 12 failed the CAGR bar. The closest was
  skip_12 (no 12:00 UTC entries): 808 trades, net 465,305.55, CAGR 52.98%,
  closed drawdown 14.80%, marked drawdown 15.28%. Skipping the funding hours
  (00, 08, 16 UTC) cut the CAGR to 23.34%; skipping the US hours (12, 16,
  20) cut it to 23.89%. The 12:00 UTC fill hour is the weakest of the six
  (705 trades, net -5,792.49, win rate 26.5%), but removing it still does
  not beat the baseline.
- Stage B (16 strategy variants): all 16 failed the CAGR bar. The closest
  were filter_250 (48.99%), channel_26 (48.29%), filter_days_45 (47.09%)
  and filter_days_30 (46.50%). The 30-day momentum filter hurt the most:
  5% gave 29.59%, 10% gave 13.90%, 20% gave 11.77%.
- Stage C (6 combinations): all 6 failed. The closest was
  skip_12_channel_26 (49.70%).
- The baseline itself passes the later bars: real engine match accepted on
  2026 only (replay 21,105.46 / 135 trades against engine 20,889.85 / 137)
  and on 2024-2026 (replay 74,182.58 / 419 against engine 66,308.63 / 430);
  Monte Carlo 2,000 draws: median +52.29%, p5 +2.43%, p95 +196.74%, median
  max drawdown 7.27% (p95 13.23%), 3.4% chance of a losing year, 0.0% ruin;
  walk-forward 5 of 5 folds positive, out-of-sample profit factor 2.199;
  deflated Sharpe 1.0 (bar 0.95), Bonferroni p 0.0 (bar 0.05), 64 trials
  counted (the gate counts the baseline, the 34 tested ideas, the candidate
  and the 28 prior trials).
- Decision: ship = false. The strategy, the profile and the 2027 coin list
  stay as in round 0.3.9. The new hour filter stays as an optional knob
  (default empty) and the agent memory learns from the 34 failed ideas.

See `docs/research/round-0.5.0-strategy.md` and
`docs/research/round-0.5.0-report.json` for every number.

## Limits

- The 7-year window is in-sample research, not a promise.
- The hour filter is a cost and noise filter: the literature says hour of
  day predicts volume and volatility, not return direction.
- The forward test stays the gate: 40 closed paper trades with a profit
  factor above 1.335. Paper only, no real money until the forward test
  passes.
