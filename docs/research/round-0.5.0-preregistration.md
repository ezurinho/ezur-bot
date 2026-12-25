# Round 0.5.0 pre-registration: hour-of-day entry filters, 30-day momentum filter, trend filter in days and near-miss refinements

Paper research only. No account, no key, no order. Written before the gate runs.

## Window and costs

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to 2027-05-31 is never opened.
- 5 bps taker per side, one tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and XRP, 25,000 USDT start.
- Baseline: the 0.3.9 shipped construction (channel_trend with no Sunday fills, 28 base coins, rule year_pf16_n75_dd30_core, construction corr0_vol048_short085, brake 20/100/125): 922 trades, profit factor 2.225, win rate 30.15%, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%, marked drawdown 15.74%, no losing year; without the best trade net 373,596.56 (CAGR 48.52%); 2024-2026 fresh start 475 trades, net 73,235.50, closed drawdown 14.97%, marked drawdown 26.21%, no losing year.

## Bars (same as rounds 0.3.9 and 0.4.0)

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

## Stage A: hour-of-day entry filters on the baseline 28-coin trades

The new strategy parameter `excluded_entry_hours` blocks a new entry when the fill bar falls on one of the listed UTC hours. The 4h fill hours are 00, 04, 08, 12, 16 and 20 UTC. Twelve pre-registered variants:

| Name | Excluded fill hours (UTC) |
|---|---|
| skip_00 | 0 |
| skip_04 | 4 |
| skip_08 | 8 |
| skip_12 | 12 |
| skip_16 | 16 |
| skip_20 | 20 |
| skip_funding | 0, 8, 16 |
| skip_00_16 | 0, 16 |
| skip_04_20 | 4, 20 |
| skip_asia | 0, 4, 8 |
| skip_us | 12, 16, 20 |
| skip_12_16 | 12, 16 |

## Stage B: strategy variants on the 8 active coins

BTC, ETH, SOL, XRP, AVAX, ETC, FIL and NEAR. Sixteen pre-registered variants:

| Name | Parameter change |
|---|---|
| momentum_30d_5 | momentum_days 30, momentum_min 5 |
| momentum_30d_10 | momentum_days 30, momentum_min 10 |
| momentum_30d_20 | momentum_days 30, momentum_min 20 |
| momentum_90d_10 | momentum_days 90, momentum_min 10 |
| momentum_90d_20 | momentum_days 90, momentum_min 20 |
| filter_days_30 | filter_days 30 |
| filter_days_45 | filter_days 45 |
| filter_days_60 | filter_days 60 |
| stop_325 | stop_atr 3.25 |
| stop_350 | stop_atr 3.5 |
| trail_35 | trail_atr_k 3.5 |
| channel_26 | channel 26 |
| channel_34 | channel 34 |
| filter_250 | filter 250 |
| adx_min_28 | adx_min 28 |
| adx_min_30 | adx_min 30 |

## Stage C: pre-registered combinations

Six combinations of an hour filter and a strategy variant:

| Name | Base variant | Hour filter |
|---|---|---|
| skip_12_trail_35 | trail_35 | skip_12 |
| skip_12_stop_325 | stop_325 | skip_12 |
| skip_12_momentum_30d_10 | momentum_30d_10 | skip_12 |
| skip_funding_trail_35 | trail_35 | skip_funding |
| skip_12_channel_26 | channel_26 | skip_12 |
| skip_16_momentum_30d_10 | momentum_30d_10 | skip_16 |

## Decision rule

- A variant that passes every replay bar is re-run on all 28 base coins and on the 40-coin pool.
- The best passing variant (highest 7-year CAGR among the engine-supported ones) is checked against the real engine on 2026 only and on 2024-2026, the Monte Carlo, the walk-forward and the multiple-testing bars.
- Only a variant that passes every bar ships; the strategy, the profile and the 2027 coin list change only then.
- If no variant passes, the strategy stays as in round 0.3.9 and the report says so.
