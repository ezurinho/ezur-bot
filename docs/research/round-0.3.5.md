# Round 0.3.5: funding carry, cross-sectional momentum, volatility targeting, breakout filters, mean reversion on 4h/1d, more coins and timeframes

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about the new families

- **Funding-rate carry.** A perpetual future pays funding every eight hours:
  when it trades above spot, longs pay shorts, so holding spot and shorting
  the same notional collects the fee with no directional exposure
  (quantmemo.com/strategies/crypto-funding-carry, updated 2026-07-13;
  unravel.finance/learn/crypto-carry-trade, updated 2026-12-08;
  abra.com/insights/funding-rate-carry-basis-trade, 2026-12-14). The same
  sources warn it is not a risk-free yield: funding can flip negative and
  you pay instead of collect, a sharp rally can liquidate the short leg, and
  exchange failure or withdrawal freezes have wiped out this trade. Research
  measured crypto carry averaging above 10% a year, but it varies
  (westernpips.com/crypto-arbitrage.html). The delta-neutral carry was
  already researched in November and filed for sample size and economy
  (`docs/ARCHIVO-H2.md`, `ARCHIVO-H5.md`, `ARCHIVO-H9.md`). The engine
  blocks longs above a funding limit and shorts below its negative; the
  round tests tighter and looser limits (5, 10, 20 and 30 bps per 8h) on the
  shipped construction.
- **Cross-sectional momentum.** A September 2026 net-of-costs replication on
  832 Binance USD-M perpetuals (daily-close panel, 2020-01-01 to
  2026-07-31, pre-committed J/K parameters, explicit survivorship handling
  and three significance tests) finds that neither of the two
  literature-backed specifications (J=1/K=1 and J=2/K=2) yields a
  net-of-costs spread distinguishable from zero under any of the three
  tests: the gross J=1/K=1 spread is +0.573% a week, the same order as
  realistic costs of 0.40 pp a week, and the J=2/K=2 net spread flips sign
  with the rebalancing phase
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=7404139). Earlier work
  reports a short-term momentum anomaly in blockchain assets (the best and
  worst 30-day performers tend to continue,
  papers.ssrn.com/sol3/papers.cfm?abstract_id=4322637) and a comparative
  study that buys the three winners and shorts the three weakest
  (journals.vu.lt/BATP/en/article/download/44540/42590/138419). The round
  adds a cross-sectional momentum book simulator on the 40 coins (weekly
  rebalance, long the top N and short the bottom N or long only the top N,
  equal notional, costs included).
- **Volatility targeting.** A February 2026 paper (AdaptiveTrend: 6-hour
  trend following on 150+ pairs, 2022-2024) reports an annualized Sharpe
  of 2.41, a maximum drawdown of -12.7% and a Calmar of 3.18; its
  out-of-sample table shows a volatility-scaled time-series momentum
  variant at 22.8% annual return and 10.0% annual volatility
  (arxiv.org/html/2602.11708). A volatility-adaptive trend-following study
  on 8-hour data from 2020 to 2025 reports an ETH Sharpe near 1.80 with a
  CAGR near 24.3% (papers.ssrn.com/sol3/papers.cfm?abstract_id=5821842). A
  Moreira-Muir style volatility-targeting wrapper on a long-only crypto
  trend with an SMA(200) gate does not uniformly improve risk-adjusted
  return (github.com/gistrec/trade-lab/blob/main/findings/vol_targeting_regime_gate.md).
  The engine already scales risk by a volatility target (0.48); the round
  tests 0.30, 0.40, 0.60 and 0.80.
- **Breakout filters.** A test of 100 filter conditions across 615 Bitcoin
  breakout strategies on 60-minute data, split in-sample and out-of-sample,
  ranks volatility filters (ATR and standard deviation) first in both
  periods and oscillators like RSI last
  (breakoutos.com/blog/crypto-breakout-filters). An ADX above 20 filter
  improved a Donchian system on BTC from a 1.34 to a 1.52 profit factor
  (stratbase.ai/en/blog/donchian-channel-breakout), and volume above its
  20-period average on the breakout bar is a common confirmation
  (stratbase.ai/en/blog/breakout-volume-confirmation). The round tests
  ADX 20 and 30, filter 150 and 250 bars, channel 25 and 40, long only,
  trailing 3 and 5 ATR, target 4R and 8R, stop 2.5 and 3.5 ATR, minimum
  breakout 0.25 and 1.0 ATR, ATR at least 0.5% and ATR at most 2.0% and
  3.0%.
- **Mean reversion on 4h and 1d.** An ETH RSI(14) plus Bollinger(20, 2)
  mean-reversion backtest on 4-hour bars reports a -43.95% return with a
  57.61% win rate, a 56.57% maximum drawdown, a -0.17 Sharpe and a 0.79
  profit factor over 92 trades: a high win rate does not mean a profit
  (coinquant.ai/strategies/eth-mean-reversion-4h-backtest). The 78-backtest
  study from round 0.3.4 found the regime drives the result and faster
  timeframes erode the return through costs
  (coinquant.ai/blog/building-a-mean-reversion-strategy-in-cryptocurrency-markets-evidence-from-78-backtests).
  The round tests the Bollinger fade and the z-score fade on 4h and 1d
  bars.
- **More coins and timeframes.** The round tests the 40-coin pool with
  momentum 30 and 60 days, the top 10 by 90-day momentum, minimum profit
  factor 1.8 and 2.0, minimum 100 trades, core four plus top four by
  90-day momentum and beating BTC over 180 days; and 1d and 2d bars with a
  100 or 200-day filter and channel 20 or 50.

## What was tested

- Pre-registration: `docs/research/round-0.3.5-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.5-strategy.md`.
- Raw report: `docs/research/round-0.3.5-report.json`.
- Script: `tools/run_305_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Stage A: 29 strategy variants on the 8 coins that ever pass the rule
  (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): 18 breakout filters on
  `channel_trend`, 7 mean-reversion variants on 4h and 1d bars (Bollinger
  fade and the new `zscore_fade` plugin) and 4 funding-rate carry filters.
- Stage B: 5 timeframe variants on 1d and 2d bars (filter 100 or 200 days,
  channel 20 or 50).
- Stage C: 8 coin rules on the 40-coin pool: positive 30-day and 60-day
  momentum, top 10 by 90-day momentum, minimum profit factor 1.8 and 2.0,
  minimum 100 trades, core four plus top four by 90-day momentum and
  beating BTC over 180 days.
- Stage D: 4 volatility target variants (0.30, 0.40, 0.60, 0.80) on the
  baseline trades.
- Stage E: 5 cross-sectional momentum book variants on the 40 coins
  (weekly rebalance, 30/90/180-day rank, top 5 or 10, long/short or long
  only).
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- No strategy change: no variant passed the pre-registered bars, so the
  strategy, the profile, the 2027 coin list and the forward test stay as
  they are. The closest results were volatility target 0.60 (60.43% a year,
  closed drawdown 20.85%), the 40-coin pool beating BTC over 180 days
  (54.09%, closed drawdown 18.99%), the 40-coin pool with positive 60-day
  momentum (54.28%, closed drawdown 18.99%), the 40-coin pool with minimum
  100 trades (54.07%, fresh marked drawdown 31.23%) and the 40-coin pool
  with minimum profit factor 2.0 (53.81%, fresh net 63,274.82 against
  66,788.90).
- One new research strategy plugin in the registry: `zscore_fade`
  (`server/strategy/zscore.py`: fade a stretch of N standard deviations from
  the rolling mean, ATR stop and R target). It is not the default strategy;
  the profile stays on `channel_trend`.
- The round's research note, pre-registration, strategy note, report JSON
  and script; the report JSON is bundled in the exe and the research lab
  card reads it.
- The Ledger identity for the UI: warm ink and paper themes, a vermilion
  stamp, a serif hand for the titles, a tilted ledger seal logo, the
  "paper only" stamp in the top bar and the hero, ruled lines and a short
  ink motion that respects reduced motion.
