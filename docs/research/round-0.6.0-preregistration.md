# Round 0.6.0 pre-registration: market breadth, ETH/BTC, funding regime, Fear & Greed, on-chain and volatility percentile

Paper research only. No account, no key, no order. Written before the gate runs.

## Window and costs

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to 2027-05-31 is never opened.
- 5 bps taker per side, one tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and XRP, 25,000 USDT start.
- Baseline: the 0.3.9 shipped construction (channel_trend with no Sunday fills, 28 base coins, rule year_pf16_n75_dd30_core, construction corr0_vol048_short085, brake 20/100/125): 922 trades, profit factor 2.225, win rate 30.15%, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%, marked drawdown 15.74%, no losing year; without the best trade net 373,596.56 (CAGR 48.52%); 2024-2026 fresh start 475 trades, net 73,235.50, closed drawdown 14.97%, marked drawdown 26.21%, no losing year.

## Bars (same as rounds 0.3.9, 0.4.0 and 0.5.0)

- 7-year CAGR above 53.79%.
- Closed drawdown at most 14.97%.
- Marked drawdown at most 15.74%.
- No losing year.
- At least 300 trades.
- Net without the best trade above 373,596.56.
- 2024-2026 fresh net above 73,235.50, fresh closed drawdown at most 14.97%, fresh marked drawdown at most 26.21%, no fresh losing year.
- Real engine match within 5% on 2026 only and on 2024-2026.
- Monte Carlo (2,000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing year at most 10%, median return above 0, p95 drawdown at most 20%.
- Walk-forward (5 expanding folds over the last 70%): at least 4 positive folds and out-of-sample profit factor at least 1.3.
- Multiple testing: deflated Sharpe ratio at least 0.95 and Bonferroni p below 0.05 / n_trials, where n_trials = baseline + tested proposals + 28 prior trials.

## Stage A: market breadth filters on the baseline 28-coin trades

Market breadth at the signal bar is the share of the five profile coins (BTC, ETH, FIL, SOL, XRP) whose close sits above their SMA(200), in percent. The live engine keeps the same five coins, so the research and the engine read the same number. Eight pre-registered variants:

| Name | Rule |
|---|---|
| skip_longs_breadth_lt_20 | skip longs when breadth is below 20% |
| skip_longs_breadth_lt_30 | skip longs when breadth is below 30% |
| skip_longs_breadth_lt_50 | skip longs when breadth is below 50% |
| skip_all_breadth_lt_30 | skip all entries when breadth is below 30% |
| skip_all_breadth_lt_50 | skip all entries when breadth is below 50% |
| skip_longs_breadth_gt_90 | skip longs when breadth is above 90% |
| skip_all_breadth_gt_90 | skip all entries when breadth is above 90% |
| skip_shorts_breadth_gt_70 | skip shorts when breadth is above 70% |

## Stage B: ETH/BTC regime filters on the baseline 28-coin trades

ETH/BTC at the signal bar is the ETH close divided by the BTC close, against its SMA(200). Six pre-registered variants:

| Name | Rule |
|---|---|
| skip_longs_ethbtc_below | skip longs when ETH/BTC is below its SMA(200) |
| skip_longs_ethbtc_above | skip longs when ETH/BTC is above its SMA(200) |
| skip_shorts_ethbtc_below | skip shorts when ETH/BTC is below its SMA(200) |
| skip_shorts_ethbtc_above | skip shorts when ETH/BTC is above its SMA(200) |
| skip_all_ethbtc_below | skip all entries when ETH/BTC is below its SMA(200) |
| skip_all_ethbtc_above | skip all entries when ETH/BTC is above its SMA(200) |

## Stage C: aggregate funding regime filters on the baseline 28-coin trades

Aggregate funding at the entry is the mean of the BTC, ETH, SOL and XRP funding rates at the last funding stamp at or before the fill, in bps per 8h. The percentile is over the trailing 180 days of the same aggregate. Six pre-registered variants:

| Name | Rule |
|---|---|
| skip_longs_funding_p90 | skip longs when aggregate funding is above its 180-day p90 |
| skip_longs_funding_p95 | skip longs when aggregate funding is above its 180-day p95 |
| skip_longs_funding_gt_3 | skip longs when aggregate funding is above 3 bps per 8h |
| skip_all_funding_p10 | skip all entries when aggregate funding is below its 180-day p10 |
| skip_all_funding_p90 | skip all entries when aggregate funding is above its 180-day p90 |
| skip_shorts_funding_p10 | skip shorts when aggregate funding is below its 180-day p10 |

## Stage D: Fear & Greed sentiment filters on the baseline 28-coin trades

The Crypto Fear & Greed Index (alternative.me, daily, 0..100) at the entry date (UTC). Six pre-registered variants:

| Name | Rule |
|---|---|
| skip_longs_fng_ge_75 | skip longs when Fear & Greed is at least 75 |
| skip_longs_fng_ge_80 | skip longs when Fear & Greed is at least 80 |
| skip_all_fng_le_25 | skip all entries when Fear & Greed is at most 25 |
| skip_all_fng_le_10 | skip all entries when Fear & Greed is at most 10 |
| skip_all_fng_ge_75 | skip all entries when Fear & Greed is at least 75 |
| skip_longs_fng_le_25 | skip longs when Fear & Greed is at most 25 |

## Stage E: on-chain active address filters on the baseline 28-coin trades

BTC active addresses (CoinMetrics Community API, AdrActCnt, daily) at the entry date against their 30-day SMA. Six pre-registered variants:

| Name | Rule |
|---|---|
| skip_longs_onchain_below | skip longs when active addresses are below their 30-day SMA |
| skip_longs_onchain_above | skip longs when active addresses are above their 30-day SMA |
| skip_shorts_onchain_below | skip shorts when active addresses are below their 30-day SMA |
| skip_shorts_onchain_above | skip shorts when active addresses are above their 30-day SMA |
| skip_all_onchain_below | skip all entries when active addresses are below their 30-day SMA |
| skip_all_onchain_above | skip all entries when active addresses are above their 30-day SMA |

## Stage F: volatility percentile filters on the baseline 28-coin trades

BTC 30-day realized volatility (annualized, close to close) at the signal bar, as a percentile against the last 365 days of the same measure. Six pre-registered variants:

| Name | Rule |
|---|---|
| skip_all_vol_pct_gt_90 | skip all entries when the volatility percentile is above 90 |
| skip_all_vol_pct_gt_80 | skip all entries when the volatility percentile is above 80 |
| skip_longs_vol_pct_gt_90 | skip longs when the volatility percentile is above 90 |
| skip_all_vol_pct_lt_10 | skip all entries when the volatility percentile is below 10 |
| skip_all_vol_pct_lt_20 | skip all entries when the volatility percentile is below 20 |
| skip_longs_vol_pct_lt_20 | skip longs when the volatility percentile is below 20 |

## Stage G: one-day timeframe variant

One variant: the shipped construction on one-day bars (channel 30, filter 200, stop 3 ATR, trailing 4 ATR, no Sunday fills) on the four core coins (BTC, ETH, SOL, XRP) with a fixed core list, because the yearly rule needs 75 prior trades per coin and one-day bars do not have them.

## Decision rule

- A variant that passes every replay bar is re-run on all 28 base coins and on the 40-coin pool.
- The best passing variant (highest 7-year CAGR among the engine-supported ones) is checked against the real engine on 2026 only and on 2024-2026, the Monte Carlo, the walk-forward and the multiple-testing bars.
- Only a variant that passes every bar ships; the strategy, the profile and the 2027 coin list change only then.
- If no variant passes, the strategy stays as in round 0.3.9 and the report says so.
