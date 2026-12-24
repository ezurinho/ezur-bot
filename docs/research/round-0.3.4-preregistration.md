# Round 0.3.4 pre-registration: strategy families, more coins and timeframe combos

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

- **Time-series momentum.** A 2026 study of a fixed 30-day long/cash
  time-series momentum sleeve on liquid crypto majors (BTC, ETH, BNB, XRP,
  ADA, SOL, DOGE) reports a net-of-25bps Sharpe of 1.41 against 0.70 for
  buy-and-hold, with the maximum drawdown cut roughly in half (-44.6%
  against -84.4%) and a drawdown-state de-risk overlay taking it to about
  -28% (papers.ssrn.com/sol3/papers.cfm?abstract_id=7115459). A
  volume-weighted time-series momentum test on 3,192 coins from 2014 to
  2023 reports 0.94%, 0.87% and 0.67% a day for 1, 7 and 14-day formation
  with Sharpe 2.17, 2.66 and 1.86, before costs
  (paperswithbacktest.com/strategies/cryptocurrency-volume-weighted-time-series-momentum).
  A 2026 comparative study of time-series and cross-sectional momentum in
  crypto notes that its returns are gross: no costs, slippage or funding
  (doi.org/10.15388/batp.2026.1). The engine has no pure momentum entry; the
  round adds one (return over N bars in the direction of the trend).
- **Mean reversion.** A study of 78 mean-reversion backtests (Bollinger
  z-score, two-period RSI and distance from a moving average on BTC and ETH
  at 15m, 1h, 4h and 1d) finds the result is driven by the regime, not the
  signal: average +16.3% in bull regimes against -40.6% in bear regimes,
  a high win rate does not mean a profit, and faster timeframes erode the
  return through costs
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
  The engine has no volatility-expansion entry; the round adds one (a bar
  that moves more than its own ATR) and tests the ATR filters the engine
  already has.
- **Multi-timeframe trend.** A Bitcoin multi-timeframe test (hourly MACD
  4.61% a year, Sharpe 0.33; adding a daily filter 6.60% a year, Sharpe
  0.80, drawdown -12.44%; adding a trailing exit 14.82% a year, Sharpe
  1.07) shows the daily filter and the trailing exit do most of the work,
  with no costs and no out-of-sample test
  (paperswithbacktest.com/strategies/how-to-design-a-simple-multi-timeframe-trend-strategy-on-bitcoin).
  A triple moving-average trend on BTC and ETH with a funding filter
  (30, 60 and 120-day averages must agree; longs only when the 3-day
  funding is 40% a year or less, shorts only when it is 0% or more; 30%
  volatility target) reports $10,000 to about $28,800 from April 2023 to
  November 2026 (alphapilot.tech/playbooks/triple-ma-trend-on-btc-and-eth-with-a-funding-filter-188-backtest-8616ed).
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

## Hypotheses

Stage A (new strategy families: single-symbol backtests on the 8 coins that
ever pass the rule, BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; then the
baseline portfolio replay; a passing variant is re-run on all 28 coins and
on the 40-coin pool before it can ship):

- Trend (moving-average cross, `trend` plugin): `trend_9_21` (fast 9, slow
  21, trend 200, stop 1.5 ATR, target 1.5R), `trend_20_50` (20/50/200, stop
  2 ATR, target 3R), `trend_50_100` (50/100/200, stop 2.5 ATR, target 4R).
- Mean reversion (Bollinger fade, `fade` plugin): `fade_20_2` (period 20,
  2.0 sigma, stop 1 ATR), `fade_50_25` (50, 2.5 sigma, stop 1.5 ATR),
  `fade_20_25` (20, 2.5 sigma, stop 1.5 ATR).
- Breakout (Donchian, `donchian` plugin): `donchian_20` (channel 20, stop
  1.2 ATR, target 2R), `donchian_55` (55, stop 2 ATR, target 4R),
  `donchian_30` (30, stop 3 ATR, target 6R).
- Breakout (channel_trend new settings): `channel_50` (channel 50),
  `channel_30_filter_100` (filter 100 bars), `channel_30_filter_0` (no
  trend filter), `channel_20_filter_100` (channel 20, filter 100).
- Momentum (new `momentum` plugin): `momentum_30` (30-bar return, 0%
  minimum, trend 200, stop 3 ATR, trailing 4 ATR), `momentum_60` (60-bar
  return), `momentum_30_10` (30-bar return, 10% minimum).
- Volatility (new `volbreak` plugin): `volbreak_10` (move 1.0 ATR, trend
  200, stop 3 ATR, trailing 4 ATR), `volbreak_15` (1.5 ATR), `volbreak_20`
  (2.0 ATR).
- Volatility filters (channel_trend): `atr_min_10` (ATR at least 1.0% of
  price), `atr_max_25` (ATR at most 2.5% of price), `breakout_05` (close at
  least 0.5 ATR past the channel edge).
- Funding: `funding_2` (2 bps per 8h for all coins), `funding_15` (15 bps).

Stage B (timeframe combos: single-symbol backtests on the 8 active coins,
same replay and bars):

- `tf_4h_filter_days_50`: 4h bars with a 50-day trend filter.
- `tf_4h_filter_days_100`: 4h bars with a 100-day trend filter.
- `tf_8h_filter_days_200`: 8h bars with a 200-day trend filter.
- `tf_12h_filter_days_200`: 12h bars with a 200-day trend filter.
- The 0.3.0 rows for 8h, 12h and 1d bars with the 200-bar filter are kept
  as reference (same code and data).

Stage C (more coins: portfolio replay on the baseline single-symbol trades,
28 and 40 coins):

- `universe_40`: the baseline rule on the 40-coin pool.
- `universe_40_core8`: core all 8 active coins on 40 coins.
- `universe_40_top8`: top 8 by prior profit factor on 40 coins.
- `universe_40_mom90`: positive 90-day momentum for non-core coins on 40
  coins.
- `universe_40_mom180`: positive 180-day momentum for non-core coins on 40
  coins.
- `universe_40_top5_mom90`: top 5 by 90-day momentum on 40 coins.
- `universe_40_beat_btc`: non-core coins that beat BTC over 90 days on 40
  coins.

## Acceptance bars (all must hold)

- 7-year CAGR above 53.23%.
- Closed drawdown not deeper than 16.91%; marked drawdown not deeper than
  17.24%.
- No losing year; at least 300 trades.
- Without the best trade: net above 363,688.05, closed drawdown not deeper
  than 16.91%, marked drawdown not deeper than 17.24%, no losing year.
- 2024-2026 fresh start: net above 66,788.90, closed drawdown not deeper
  than 16.91%, marked drawdown not deeper than 27.21%, no losing year.
- The real engine matches the replay on the 2024-2026 fixed list and on
  2026 only within 5% of net and trades, or the gap is explained by the
  live signal path.

## Decision

Ship the passing variant with the highest 7-year CAGR. If none passes, no
strategy change ships and the strategy, the profile and the 2027 coin list
stay as they are; the round keeps the research note, the two new research
plugins and the docs. Nothing here is a promise.
