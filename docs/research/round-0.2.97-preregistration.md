# Round 0.2.97 pre-registration: can the honest 2020-2026 backtest make more money?

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one
  pyramid add at 1R, break-even at 1R, 1% risk, ADX 14 above 25, 200-bar
  trend filter.
- Baseline (what ships from round 0.2.91): rule
  `year_pf16_n75_core_funding`, construction `corr0_vol048_short085`
  (max correlation 0, vol target 0.48, short weight 0.85, 4 slots, 6% open
  risk, 1% risk), brake 20/100/125.
  - 7 years: 994 trades, profit factor 2.03, net 443,839.32, 7-year CAGR
    52.01%, closed drawdown 16.91%, marked drawdown 17.24%, no losing year.
  - Without the best trade: net 354,264.29, 7-year CAGR 46.81%, same
    drawdowns, no losing year.
  - 2024-2026 fresh start: 497 trades, net 61,772.81, closed drawdown
    16.91%, marked drawdown 27.21%, no losing year.

## Hypotheses

Stage A (portfolio replay on the 0.2.76 single-symbol trades, 28 coins):

- Selection rules (14): the baseline rule; lower and higher thresholds
  (min trades 50 / 100, min PF 1.4 / 1.8, max drawdown 20% / 30%); top 3,
  top 6 and top 8 by prior profit factor; semi-annual and quarterly
  rebalance with scaled minimum trades; prior 365 days only; top 5 by prior
  Sharpe-like score (average R over its spread, the AdaptiveTrend idea);
  passing coins plus core, top 5 by prior profit factor.
- Construction and sizing combos (15): the baseline combo; vol target 0.52
  and 0.56; short weight 0.7 (the AdaptiveTrend 70/30 long-short idea) and
  1.0; risk 1.1% and 1.2%; 5 slots; 8% open risk; brake 24/100/125; no
  brake; max correlation 0.3 and 0.5; long weight 0.85 and 1.1.

Stage B (new single-symbol backtests, the 8 coins that ever pass the rule:
BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; any passing variant is re-run on
all 28 coins before it can ship):

- `channel_20`: channel 20 bars (the 0.2.91 exit check hinted at more net
  and a lower worst coin drawdown on the 4 core coins).
- `stop_25`: stop 2.5 ATR (same hint).
- `trail_5`: trailing 5 ATR (same hint, deeper drawdown).
- `channel_20_stop_25`: both changes together.
- `slope_10`: SMA(200) slope must agree over 10 bars (a regime filter).
- `atr_min_05`: skip entries when ATR is under 0.5% of price (a volatility
  regime filter).
- `adx_20`: ADX above 20 instead of 25.
- `min_breakout_02`: the close must break the channel edge by 0.2 ATR.

## Acceptance bars (all must hold)

- 7-year CAGR above 52.01%.
- Closed drawdown not deeper than 16.91%; marked drawdown not deeper than
  17.24%.
- No losing year; at least 300 trades.
- Without the best trade: net above 354,264.29, closed drawdown not deeper
  than 16.91%, marked drawdown not deeper than 17.24%, no losing year.
- 2024-2026 fresh start: net above 61,772.81, closed drawdown not deeper
  than 16.91%, marked drawdown not deeper than 27.21%, no losing year.
- The real engine matches the replay on the 2024-2026 fixed list and on
  2026 only within 5% of net and trades, or the gap is explained by the
  live signal path.

## Decision

Ship the passing variant with the highest 7-year CAGR. If none passes, no
strategy change ships and the round keeps the UI work only. Nothing here is
a promise.
