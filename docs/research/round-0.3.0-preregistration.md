# Round 0.3.0 pre-registration: more coins, another timeframe, funding and momentum

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from round 0.2.98 and 0.2.99): channel_trend
  channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, break-even
  at 1R, 1% risk, ADX 14 above 25, 200-bar trend filter; rule
  `year_pf16_n75_dd30_core` (yearly rebalance, min trades 75, min PF 1.6,
  max drawdown 30%, core BTC, ETH, SOL, XRP), construction
  `corr0_vol048_short085` (max correlation 0, vol target 0.48, short weight
  0.85, 4 slots, 6% open risk, 1% risk), brake 20/100/125.
- Baseline (the shipped construction, 28 coins):
  - 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR
    53.23%, closed drawdown 16.91%, marked drawdown 17.24%, no losing year.
  - Without the best trade: net 363,688.05, 7-year CAGR 47.99%, same
    drawdowns, no losing year.
  - 2024-2026 fresh start: 501 trades, net 66,788.90, closed drawdown
    16.91%, marked drawdown 27.21%, no losing year.

## What the web says (new ideas for this round)

- **More coins.** Man Group (man.com/insights/in-crypto-we-trend) finds the
  diversification benefit of a crypto trend portfolio peaks around 10 to 15
  coins and liquidity falls sharply after the top 15; Zarattini et al.
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907) use the top 20 most
  liquid coins. The current universe has 28 coins; 12 more liquid OKX coins
  (PEPE, WIF, TIA, SEI, INJ, WLD, JUP, PYTH, ENA, STX, RENDER, ORDI) are
  added to the pool.
- **Another timeframe.** Daily is the base case for most swing traders and
  4h the swing standard
  (nifmacademy.com/blog/post/550/crypto-trading/best-crypto-trading-time-frames-ranked-scalping-to-swing,
  dailypriceaction.com/blog/4-hour-or-daily-time-frame); one test found
  every rule did worse on 1h bars than on 4h or daily
  (alphaprove.com/blog/best-timeframe-crypto-day-trading). The same rules
  are tested on 1-day, 12-hour and 8-hour bars resampled from the 4h files.
- **Funding.** Positive funding means longs pay shorts and shows crowded
  longs; sustained extreme funding often comes before sharp reversals
  (metamask.com/news/perpetual-futures-funding-frequency-strategies,
  allium.so/blog/perp-funding-rate-the-fee-that-anchors-crypto/). The engine
  already blocks longs above a funding limit and shorts below its negative;
  the limit is tested at 0, 3, 5 and 10 bps per 8h.
- **Momentum.** Cross-sectional momentum: coins ranked by past 30-day
  return tend to keep outperforming over the next 7 days
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=4322637); time-series
  momentum works on crypto, long-only stronger than short-only
  (thesis.eur.nl/pub/44390/Wisselink-NJ-483391-BA-thesis.pdf,
  acfr.aut.ac.nz time-series and cross-sectional momentum in crypto). Two
  tests: a momentum filter on the breakout (return over 30 or 90 days must
  agree with the trade side) and a momentum filter on the yearly coin list
  (only coins with positive 90-day or 180-day return, or top 5/8 by 90-day
  return, or beating BTC).

## Hypotheses

Stage A (portfolio replay on the single-symbol trades, 28 coins plus the 12
new coins):

- Selection rules (11): the baseline rule on 28 coins (the bar); the
  baseline rule on 40 coins; 40 coins with top 8 by prior profit factor; 40
  coins with core all 8 active coins; positive 90-day momentum for non-core
  passing coins; positive 180-day momentum; top 5 by 90-day momentum; top 8
  by 90-day momentum; non-core passing coins that beat BTC over 90 days;
  positive 90-day momentum for all coins including core; positive 90-day
  momentum on 40 coins.

Stage B (new single-symbol backtests, the 8 coins that ever pass the rule:
BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; any passing variant is re-run on
all 28 coins before it can ship):

- `tf_1d`: the same rules on 1-day bars resampled from the 4h files.
- `tf_12h`: the same rules on 12-hour bars.
- `tf_8h`: the same rules on 8-hour bars.
- `funding_none`: no funding filter (0 bps for all coins).
- `funding_all3`: funding filter 3 bps for all coins.
- `funding_5`: funding filter 5 bps for all coins.
- `funding_10`: funding filter 10 bps for all coins.
- `mom_30_0`: momentum filter 30 days, 0% minimum (long needs positive
  30-day return, short needs negative).
- `mom_90_0`: momentum filter 90 days, 0% minimum.
- `mom_90_10`: momentum filter 90 days, 10% minimum.
- `mom_30_5`: momentum filter 30 days, 5% minimum.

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
