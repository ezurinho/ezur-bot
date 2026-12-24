# Round 0.3.6 pre-registration: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from rounds 0.2.98, 0.2.99, 0.3.0 and 0.3.1):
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

- **Funding crowding filter.** Koryu Research (15 July 2026,
  koryu.io/research/what-survived-the-gate) ran a dozen ideas through a
  fixed out-of-sample judge on a trend-gated momentum book of crypto
  majors. Exactly one survived: skip the momentum leaders whose perpetual
  funding is the most extremely crowded on the long side. Funding alone
  predicts nothing directional; the coins carrying the most crowded long
  leverage are the ones that, when they fall, fall in a liquidation
  cascade. With the filter the ordinary return barely moved, the kurtosis
  of daily returns dropped roughly fivefold and the worst drawdowns
  shrank; every crowding threshold they tried improved the book. The round
  tests a percentile version (drop a long when the funding rate at entry is
  at or above the 90th, 95th or 99th percentile of its trailing 90-day
  distribution; drop a short when it is at or below the mirror percentile)
  and an absolute version (drop a long above 3.8 or 5.0 bps per 8h, where
  1 bp is the normal 0.01% rate).
- **Funding tilt.** AlphaPilot's ETH trend-following playbook
  (alphapilot.tech/playbooks/eth-trend-following-with-a-funding-rate-tilt-107-backtest-96b31d,
  November 2023 to November 2026, daily bars, +111% with a 1.22 Sharpe)
  sizes the position by a trend score, a volatility target, a volatility
  spike cut and a funding tilt: longs keep full size while funding is
  normal or lower and shrink to 30% of full size at about 3.8 times the
  normal rate; shorts take half size when funding is zero or negative and
  grow to 1.2 times normal when funding is high. The round tests the tilt
  as a risk-budget multiplier on the baseline trades.
- **Donchian channel ensemble.** Concretum's "Catching Crypto Trends"
  (Zarattini, Pagani, Barbon, Swiss Finance Institute N°25-80, April 2025)
  aggregates several Donchian channel trend models with different lookback
  periods into one signal and sizes by volatility; on a rotational
  portfolio of the top 20 most liquid coins it reports a Sharpe above 1.5
  and a 10.8% annualized alpha versus Bitcoin. An Enigma in Economics
  study (2026, enigma.or.id/index.php/economy/article/view/133) runs a
  parsimonious ensemble of eight canonical trend and time-series momentum
  signals with inverse-volatility targeting (50%, capped at 2x) net of 15
  bps per side: Sharpe 1.57 against 1.21 for buy-and-hold and a maximum
  drawdown of -44% against -86%; in the untouched 2022-2026 test it beat
  buy-and-hold on return (+15.7% versus +7.7%) and drawdown (-38% versus
  -67%). The round adds a `channel_ensemble` plugin: several channel
  lengths vote (+1 when the close breaks the high, -1 when it breaks the
  low), the trade opens when the votes reach `min_votes` and the close is
  on the same side of the 200-bar trend filter, with the same 3 ATR stop,
  4 ATR trailing stop and ADX 25 filter as the shipped strategy.
- **ATR compression, volume and body quality.** A 2026 breakout playbook
  (tradeos.xyz/bitcoin-gold-atr-breakout-ai-strategy-2026) filters
  Donchian breakouts by volatility compression (ATR(14) below 0.8 times
  its 50-bar average), volume above 1.5 times its 20-bar average, a close
  in the top or bottom 30% of the bar range, and an expanding ATR; it
  takes a partial at +1.5R and trails the rest by 1.5 ATR. The round adds
  `atr_ratio_max` and `body_min` to channel_trend and tests compression
  0.8 and 0.9, body 0.7, volume 1.2 and 1.5 times, a rising trend-filter
  slope over 10 and 20 bars, a 100 and 200-day trend filter, 30 and 60-day
  momentum filters, and partial exits at 1.0R and 1.5R.
- **Multi-timeframe trend.** Quantpedia's "How to Design a Simple
  Multi-Timeframe Trend Strategy on Bitcoin" (13 November 2025) builds a
  long-only MACD model with a higher-timeframe trend filter and reports
  that the higher-timeframe filter improves selectivity. The round tests
  the 4h channel breakout with a 100-day and a 200-day trend filter
  (`filter_days`), which is the same idea on the shipped strategy.
- **Risk management.** The round tests re-entry after a stop (1 attempt),
  break-even at 0.5R and 1.5R, trailing by R after 1R (gap 0.5R), two
  pyramid adds, a 100-bar time stop, and tighter and looser absolute
  funding filters (0, 1 and 2 bps per 8h). A February 2026 SSRN paper on
  risk-managed time-series momentum in crypto majors
  (doi.org/10.2139/ssrn.7115459) reports that a cash-dial volatility
  overlay cut return and Calmar and that levered fractional Kelly bought
  higher return at -51% to -61% maximum drawdown; the round does not test
  Kelly sizing because that drawdown fails the bars.

## Hypotheses

Stage A (channel_trend variants: single-symbol backtests on the 8 coins
that ever pass the rule, BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; then
the baseline portfolio replay; a passing variant is re-run on all 28 coins
and on the 40-coin pool before it can ship):

- Signal quality: `vol_12` (volume at least 1.2 times its 20-bar average),
  `vol_15` (volume at least 1.5 times), `slope_10` (trend filter rising
  over 10 bars), `slope_20` (over 20 bars), `filter_days_100` (100-day
  trend filter), `filter_days_200` (200-day trend filter), `mom_30`
  (positive 30-day momentum), `mom_60` (positive 60-day momentum),
  `compression_08` (ATR at most 0.8 times its 50-bar average),
  `compression_09` (at most 0.9 times), `body_70` (close in the top or
  bottom 30% of the bar range).
- Risk management: `partial_10` (partial exit at 1.0R, half the position),
  `partial_15` (partial exit at 1.5R, half), `reentry_1` (one re-entry
  after a stop within 3 bars), `be_05` (break-even at 0.5R), `be_15`
  (break-even at 1.5R), `trail_r_10` (trail by R after 1R, gap 0.5R),
  `pyramid_2` (two pyramid adds), `hold_100` (time stop at 100 bars).
- Funding filter: `funding_0` (no funding filter), `funding_1` (1 bp per
  8h), `funding_2` (2 bps per 8h).

Stage B (channel_ensemble variants: single-symbol backtests on the 8
active coins, then the baseline portfolio replay):

- `ensemble_2of4` (channels 20, 40, 80, 160; 2 votes),
  `ensemble_3of4` (3 votes), `ensemble_4of4` (4 votes),
  `ensemble_2of3` (channels 20, 40, 80; 2 votes), `ensemble_3of3`
  (3 votes), `ensemble_3of5` (channels 10, 20, 40, 80, 160; 3 votes).

Stage C (funding crowding filter: replay of the baseline 28-coin trades
with the trades that enter in the crowded tail removed):

- `crowd_long_90` (long, 90th percentile, 90 days), `crowd_long_95`
  (long, 95th, 90 days), `crowd_long_99` (long, 99th, 90 days),
  `crowd_both_90` (long 90th and short 10th), `crowd_both_95` (long 95th
  and short 5th), `crowd_long_95_180d` (long, 95th, 180 days),
  `crowd_abs_38` (long above 3.8 bps per 8h), `crowd_abs_50` (long above
  5.0 bps per 8h).

Stage D (combinations, fixed before the runs):

- `baseline_crowd_long_95`, `baseline_crowd_both_95`, `baseline_tilt`
  (funding tilt on the baseline trades), `trail_5_crowd_long_95`,
  `trail_5_crowd_both_95`, `stop_25_crowd_long_95`,
  `adx_20_crowd_long_95`, `vol_target_060_crowd_long_95`,
  `universe_40_mom60_crowd_long_95`, `ensemble_2of4_crowd_long_95`,
  `ensemble_3of4_crowd_long_95`, `partial_15_crowd_long_95`,
  `vol_15_crowd_long_95`, `compression_08_crowd_long_95`.

## Bars (same as rounds 0.3.0, 0.3.1, 0.3.4 and 0.3.5)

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

## What ships

Nothing changes unless a variant passes every bar: the strategy, the
profile, the 2027 coin list and the forward test stay as they are. The
round adds the research note, this pre-registration, the strategy note,
the report JSON and the script; the `channel_ensemble` plugin and the
`atr_ratio_max` and `body_min` parameters join the registry for research
and backtests.
