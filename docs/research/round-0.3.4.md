# Round 0.3.4: strategy families, more coins and timeframe combos

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about more strategies, more coins and timeframes

- **Time-series momentum.** A 2026 study of a fixed 30-day long/cash
  time-series momentum sleeve on liquid crypto majors (BTC, ETH, BNB, XRP,
  ADA, SOL, DOGE) reports a net-of-25bps Sharpe of 1.41 against 0.70 for
  buy-and-hold, with the maximum drawdown cut roughly in half (-44.6%
  against -84.4%); a drawdown-state de-risk overlay (half size when the
  market is more than 15% off its peak) took the drawdown to about -28% and
  lifted Calmar from 1.56 to 1.98. The authors say the result is
  risk-managed beta, not alpha, and that volatility targeting on top of the
  sleeve was settled null (papers.ssrn.com/sol3/papers.cfm?abstract_id=7115459).
  A volume-weighted time-series momentum test on 3,192 coins from 2014 to
  2023 reports 0.94%, 0.87% and 0.67% a day for 1, 7 and 14-day formation
  with Sharpe 2.17, 2.66 and 1.86, before costs
  (paperswithbacktest.com/strategies/cryptocurrency-volume-weighted-time-series-momentum).
  A 2026 comparative study of time-series and cross-sectional momentum in
  crypto notes that its returns are gross: no costs, slippage or funding
  (doi.org/10.15388/batp.2026.1). The engine had no pure momentum entry; the
  round adds one (return over N bars in the direction of the trend).
- **Mean reversion.** A study of 78 mean-reversion backtests (Bollinger
  z-score, two-period RSI and distance from a moving average on BTC and ETH
  at 15m, 1h, 4h and 1d) finds the result is driven by the regime, not the
  signal: average +16.3% in bull regimes against -40.6% in bear regimes, a
  57-point spread from the same logic; a high win rate does not mean a
  profit; and faster timeframes erode the return through costs
  (coinquant.ai/blog/building-a-mean-reversion-strategy-in-cryptocurrency-markets-evidence-from-78-backtests).
  A Hyperliquid guide describes the same Bollinger and RSI fade rules on
  perpetuals (hyperfolio.fun/en/blog/hyperliquid-mean-reversion-strategy-guide).
  The engine has a Bollinger fade plugin; the round tests it on 4h bars.
- **Volatility breakout and the ATR filter.** A Bitcoin Donchian 20 daily
  test from 2021 to 2026 finds the unfiltered breakout made +118.33% with
  profit factor 1.45 and 48.60% drawdown, while the same breakout gated by
  ATR(14) above its 20-day average made +19.74% with profit factor 1.21 and
  46.00% drawdown: the filter removed 8 of 24 trades and the removed trades
  were the early entries into quiet phases that became the strongest trends
  (coinquant.ai/blog/atr-strategy-backtest-on-bitcoin-does-volatility-filtering-improve-entries).
  The engine had no volatility-expansion entry; the round adds one (a bar
  that moves more than its own ATR) and tests the ATR filters the engine
  already has.
- **Multi-timeframe trend.** A Bitcoin multi-timeframe test (hourly MACD
  4.61% a year, Sharpe 0.33; adding a daily filter 6.60% a year, Sharpe
  0.80, drawdown -12.44%; adding a trailing exit 14.82% a year, Sharpe
  1.07) shows the daily filter and the trailing exit do most of the work,
  with no costs and no out-of-sample test
  (paperswithbacktest.com/strategies/how-to-design-a-simple-multi-timeframe-trend-strategy-on-bitcoin).
  A triple moving-average trend on BTC and ETH with a funding filter (30,
  60 and 120-day averages must agree; longs only when the 3-day funding is
  40% a year or less, shorts only when it is 0% or more; 30% volatility
  target) reports $10,000 to about $28,800 from April 2023 to November 2026
  (alphapilot.tech/playbooks/triple-ma-trend-on-btc-and-eth-with-a-funding-filter-188-backtest-8616ed).
  The round tests the 4h rules with a 50, 100 and 200-day filter and the
  same rules on 8h and 12h bars with a 200-day filter.
- **More coins.** A 2026 study of long-only diversified crypto trend
  portfolios across universe sizes (2015 to March 2025, 10 bps cost, 20%
  rebalance threshold, top-B by liquidity each month) reports the
  performance by universe size
  (concretumgroup.com/wp-content/uploads/2026/02/Catching-Crypto-Trends.pdf);
  Man Group finds the diversification benefit peaks around 10 to 15 coins
  and liquidity falls after the top 15 (man.com/insights/in-crypto-we-trend);
  Zarattini et al. use the top 20 most liquid coins
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907). The round tests the
  40-coin pool (28 base plus 12 new) with the baseline rule and with
  momentum and core rules.
- **Funding.** Positive funding means longs pay shorts and shows crowded
  longs; extreme funding often comes before sharp reversals
  (metamask.com/news/perpetual-futures-funding-frequency-strategies,
  allium.so/blog/perp-funding-rate-the-fee-that-anchors-crypto/). The
  engine blocks longs above a funding limit and shorts below its negative;
  the round tests a tighter (2 bps) and a looser (15 bps) limit.

## What was tested

- Pre-registration: `docs/research/round-0.3.4-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.4-strategy.md`.
- Raw report: `docs/research/round-0.3.4-report.json`.
- Script: `tools/run_304_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Stage A: 6 strategy families, 24 variants on the 8 coins that ever pass
  the rule (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): trend (moving-average
  cross), mean reversion (Bollinger fade), breakout (Donchian and new
  channel_trend settings), momentum (new `momentum` plugin), volatility
  (new `volbreak` plugin and the ATR filters) and funding (2 and 15 bps).
- Stage B: 4 timeframe combos: 4h bars with a 50 or 100-day filter, 8h and
  12h bars with a 200-day filter.
- Stage C: 7 coin rules on the 40-coin pool: the baseline rule, core all 8
  active coins, top 8 by prior profit factor, positive 90-day momentum,
  positive 180-day momentum, top 5 by 90-day momentum and beating BTC over
  90 days.
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- No strategy change: no variant passed the pre-registered bars, so the
  strategy, the profile, the 2027 coin list and the forward test stay as
  they are. The closest results were volatility breakout at 1.5 ATR
  (53.49% a year, closed drawdown 21.09%), the 40-coin pool with positive
  180-day momentum (54.88%, closed drawdown 18.99%), the 40-coin pool with
  positive 90-day momentum (54.28%, closed drawdown 18.99%), the 40-coin
  pool beating BTC over 90 days (53.49%, closed drawdown 18.99%) and 4h
  candles with a 50-day filter (48.08%, closed drawdown 15.71%).
- Two new research strategy plugins in the registry: `momentum`
  (`server/strategy/momentum.py`: time-series momentum with a trend filter,
  ATR stop and trailing stop) and `volbreak` (`server/strategy/volbreak.py`:
  a bar that moves more than its own ATR in the direction of the trend).
  They are not the default strategy; the profile stays on `channel_trend`.
- The round's research note, pre-registration, strategy note, report JSON
  and script; the report JSON is bundled in the exe and the research lab
  card reads it.
