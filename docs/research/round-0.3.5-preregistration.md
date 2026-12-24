# Round 0.3.5 pre-registration: funding carry, cross-sectional momentum, volatility targeting, breakout filters, mean reversion on 4h/1d, more coins and timeframes

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from round 0.2.98, 0.2.99, 0.3.0 and 0.3.1):
  channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at
  1R, break-even at 1R, 1% risk, ADX 14 above 25, 200-bar trend filter;
  rule `year_pf16_n75_dd30_core` (yearly rebalance, min trades 75, min PF
  1.6, max drawdown 30%, core BTC, ETH, SOL, XRP), construction
  `corr0_vol048_short085` (max correlation 0, vol target 0.48, short weight
  0.85, 4 slots, 6% open risk, 1% risk), brake 20/100/125.
- Baseline (the shipped construction, 28 coins):
  - 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR
    53.23%, closed drawdown 16.91%, marked drawdown 17.24%, no losing year.
  - Without the best trade: net 363,688.05, 7-year CAGR 47.99%, same
    drawdowns, no losing year.
  - 2024-2026 fresh start: 501 trades, net 66,788.90, closed drawdown
    16.91%, marked drawdown 27.21%, no losing year.
- The strategy, the coin list and the single-symbol trades do not change in
  this round unless a variant passes every bar below. Every variant is a
  portfolio replay of its own single-symbol trades on one shared account;
  the real engine checks the final choice.

## What the web says (new ideas for this round)

- **Funding-rate carry.** A perpetual future pays funding every eight
  hours: when it trades above spot, longs pay shorts, so holding spot and
  shorting the same notional collects the fee with no directional exposure
  (quantmemo.com/strategies/crypto-funding-carry, updated 2026-07-13;
  unravel.finance/learn/crypto-carry-trade, updated 2026-12-08;
  abra.com/insights/funding-rate-carry-basis-trade, 2026-12-14). The same
  sources warn it is not a risk-free yield: funding can flip negative and
  you pay instead of collect, a sharp rally can liquidate the short leg,
  and exchange failure or withdrawal freezes have wiped out this trade.
  Research measured crypto carry averaging above 10% a year, but it varies
  (westernpips.com/crypto-arbitrage.html). The delta-neutral carry was
  already researched in November and filed for sample size and economy
  (`docs/ARCHIVO-H2.md`, `ARCHIVO-H5.md`, `ARCHIVO-H9.md`). The engine
  blocks longs above a funding limit and shorts below its negative; this
  round tests tighter and looser limits (5, 10, 20 and 30 bps per 8h) on
  the shipped construction.
- **Cross-sectional momentum.** A September 2026 net-of-costs replication
  on 832 Binance USD-M perpetuals (daily-close panel, 2020-01-01 to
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

## Hypotheses

Stage A (strategy variants: single-symbol backtests on the 8 coins that
ever pass the rule, BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; then the
baseline portfolio replay; a passing variant is re-run on all 28 coins and
on the 40-coin pool before it can ship):

- Breakout filters (channel_trend): `adx_20` (ADX minimum 20), `adx_30`
  (ADX minimum 30), `filter_150` (150-bar filter), `filter_250` (250-bar
  filter), `channel_25` (channel 25), `channel_40` (channel 40),
  `long_only` (long breakouts only), `trail_3` (trailing 3 ATR), `trail_5`
  (trailing 5 ATR), `rr_4` (target 4R), `rr_8` (target 8R), `stop_25`
  (stop 2.5 ATR), `stop_35` (stop 3.5 ATR), `min_breakout_025` (minimum
  breakout 0.25 ATR), `min_breakout_10` (minimum breakout 1.0 ATR),
  `atr_min_05` (ATR at least 0.5%), `atr_max_20` (ATR at most 2.0%),
  `atr_max_30` (ATR at most 3.0%).
- Mean reversion on 4h and 1d: `fade_1d_20_2` (1d bars, Bollinger fade
  period 20, 2.0 sigma, stop 1 ATR), `fade_1d_50_25` (1d, 50, 2.5 sigma,
  stop 1.5 ATR), `fade_4h_30_2` (4h, 30, 2.0 sigma, stop 1 ATR),
  `zscore_4h_20_2` (4h, z-score fade N 20, z 2.0, stop 1 ATR, target 2R),
  `zscore_4h_50_25` (4h, N 50, z 2.5, stop 1.5 ATR, target 2R),
  `zscore_1d_20_2` (1d, N 20, z 2.0), `zscore_1d_50_25` (1d, N 50, z 2.5).
- Funding-rate carry (funding filter on the baseline): `funding_5`,
  `funding_10`, `funding_20`, `funding_30` (longs blocked above the limit
  and shorts below its negative, in bps per 8h).

Stage B (timeframes: single-symbol backtests on the 8 active coins, then
the baseline portfolio replay):

- `tf_1d_filter_days_100` (1d bars, 100-day filter),
  `tf_1d_filter_days_200` (1d, 200-day filter), `tf_1d_channel_20` (1d,
  channel 20), `tf_1d_channel_50` (1d, channel 50),
  `tf_2d_filter_days_100` (2d bars, 100-day filter).

Stage C (more coins: 40-coin pool, baseline single-symbol trades, replay
only):

- `universe_40_mom30` (positive 30-day momentum), `universe_40_mom60`
  (positive 60-day momentum), `universe_40_top10_mom90` (top 10 by 90-day
  momentum), `universe_40_min_pf_18` (minimum profit factor 1.8),
  `universe_40_min_pf_20` (minimum profit factor 2.0),
  `universe_40_min_trades_100` (minimum 100 trades),
  `universe_40_core4_top4` (core four plus top four by 90-day momentum),
  `universe_40_beat_btc_180` (beating BTC over 180 days).

Stage D (volatility targeting: replay of the baseline trades with a
different volatility target):

- `vol_target_030`, `vol_target_040`, `vol_target_060`, `vol_target_080`.

Stage E (cross-sectional momentum book: 40-coin pool, 4h bars, weekly
rebalance every 7 days, rank by the past N-day return, equal notional per
coin, 5 bps taker per side plus one tick slippage, 25,000 USDT start):

- `xsmom_30_top5` (30-day rank, long top 5, short bottom 5),
  `xsmom_90_top5` (90-day rank, long top 5, short bottom 5),
  `xsmom_180_top5` (180-day rank, long top 5, short bottom 5),
  `xsmom_90_top10` (90-day rank, long top 10, short bottom 10),
  `xsmom_90_top5_long` (90-day rank, long top 5 only).

## Bars (same as rounds 0.3.0, 0.3.1 and 0.3.4)

A variant passes only when all of these hold:

- 7-year CAGR above 53.23%.
- Closed drawdown at most 16.91% and marked drawdown at most 17.24%.
- No losing year.
- At least 300 trades.
- Without the best trade: net above 363,688.05, same drawdowns, no losing
  year.
- 2024-2026 fresh start: net above 66,788.90, closed drawdown at most
  16.91%, marked drawdown at most 27.21%, no losing year.
- The real engine matches the replay within 5% (or the difference is
  explained).

The cross-sectional momentum book (Stage E) is a different book: it is
compared with the same bars (CAGR, drawdowns, losing years, trades) and
reported honestly; it cannot ship unless it passes every bar.

## What ships

Nothing changes unless a variant passes every bar: the strategy, the
profile, the 2027 coin list and the forward test stay as they are. The
round adds the research note, this pre-registration, the strategy note,
the report JSON and the script; the z-score fade plugin joins the registry
for research and backtests.
