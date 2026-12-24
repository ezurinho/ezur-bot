# Round 0.2.99 pre-registration: can the honest 2020-2026 backtest make more money?

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from round 0.2.98): channel_trend channel 30,
  stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1%
  risk, ADX 14 above 25, 200-bar trend filter; rule
  `year_pf16_n75_dd30_core` (yearly rebalance, min trades 75, min PF 1.6,
  max drawdown 30%, core BTC, ETH, SOL, XRP), construction
  `corr0_vol048_short085` (max correlation 0, vol target 0.48, short weight
  0.85, 4 slots, 6% open risk, 1% risk), brake 20/100/125.
- Baseline (the 0.2.98 shipped construction):
  - 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR
    53.23%, closed drawdown 16.91%, marked drawdown 17.24%, no losing year.
  - Without the best trade: net 363,688.05, 7-year CAGR 47.99%, same
    drawdowns, no losing year.
  - 2024-2026 fresh start: 501 trades, net 66,788.90, closed drawdown
    16.91%, marked drawdown 27.21%, no losing year.
  - 2026 replay (real profile settings): 142 trades, net 19,648.35, profit
    factor 2.60, win rate 26.8%, drawdown 18.69%.

## What the web says (new ideas for this round)

- **Volume confirmation.** Breakouts on above-average volume have higher
  hit rates; the breakout bar should trade above its 20-period average
  (coinquant.ai/blog/breakout-trading-strategy-does-it-work-on-crypto-backtested,
  quanterlab.com/articles/breakout-volume-confirmation,
  arrowalgo.com/volume-oscillator-confirmation-strategy). On SOL 4h the
  volume filter raised return from +12.1% to +18.6% and cut drawdown from
  63.7% to 59.8%.
- **200-day moving average regime filter.** The Turtle on Trial study
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=7573918) found the 200-day MA
  boundary acts as an exposure selector: profit above the line is strongly
  positive, below it strongly negative. A 200-day filter cut drawdowns in
  finlab.finance/en/blog/200-day-moving-average-market-filter but also cut
  return; the trade-off is risk, not free return.
- **Volatility cap.** Karassavidis 2025
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5821842) uses ATR scaling and
  a volatility filter on BTC/ETH trend following; skip entries when ATR is
  too high relative to price.
- **Structural stop.** Turtle rules put the stop at the opposite channel
  edge or 2N (cmelitegroup.com/knowledge-hub/trend-following/).
- **Trailing stop and breakeven.** Trailing stops beat fixed stops in
  buildalpha.com/stop-losses-complete-guide; a 2 ATR trailing stop won on a
  moving-average crossover. Moving to breakeven at a set R and a max-bars
  time stop are standard exits (tradesviz.com/blog/how-to-backtest-trading-strategy/).
- **Pyramiding.** Turtle adds at 0.5N steps; the current rule adds once at
  1R.
- **More symbols and diversification.** Man Group
  (man.com/insights/trend-following-optimal-market-mix) and Zarattini et al.
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907) show trend works
  better with a wider, liquid basket; the current rule only trades coins
  that pass the yearly filter plus the 4 core coins.

## Hypotheses

Stage A (portfolio replay on the 0.2.76 single-symbol trades, 28 coins):

- Selection rules (9): the baseline rule; top 6 and top 8 by prior profit
  factor; min PF 1.5; min trades 60; core all 8 active coins (BTC, ETH, SOL,
  XRP, AVAX, ETC, FIL, NEAR); core BTC and ETH only; core BTC, ETH and SOL;
  no core.
- Construction and sizing combos (8): the baseline combo; open risk 4% and
  5%; 3 slots; short weight 0.9; long weight 1.05; max correlation 0.1 and
  0.2.

Stage B (new single-symbol backtests, the 8 coins that ever pass the rule:
BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; any passing variant is re-run on
all 28 coins before it can ship):

- `vol_10`: volume above its 20-bar average (volume confirmation).
- `vol_12`: volume above 1.2 times its 20-bar average.
- `atr_max_4`: skip entries when ATR is above 4% of price (volatility cap).
- `filter_days_200`: 200-day SMA trend filter instead of 200 bars.
- `stop_structural`: stop at the opposite channel edge (structural stop).
- `trail_3`: trailing 3 ATR.
- `trail_6`: trailing 6 ATR.
- `breakeven_05`: move the stop to breakeven at 0.5R.
- `hold_200`: close after 200 bars (time stop).
- `pyramid_05`: pyramid add at 0.5R instead of 1R.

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
strategy change ships and the round keeps the UI work only. Nothing here is
a promise.
