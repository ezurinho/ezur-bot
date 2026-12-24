# Round 0.3.1 pre-registration: risk management and position sizing

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from round 0.2.98, 0.2.99 and 0.3.0): channel_trend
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
- The strategy, the coin list and the single-symbol trades do not change in
  this round. Every variant is a portfolio replay of the same 28-coin
  single-symbol trades on one shared account; the real engine checks the
  final choice.

## What the web says (new ideas for this round)

- **Risk per trade.** The 1% rule is the common floor: a 10,000-trader
  simulation of a positive-edge strategy (50% wins, average win 1.5 times
  the average loss, 200 trades) shows 1% and 2% risk almost never hit a 50%
  drawdown, 5% risk hits it 15.4% of the time and 10% risk 91.8%
  (imrawal.com/Website/articles/risk-of-ruin-and-position-sizing-rules.html).
  Losing streaks are normal: at a 50% win rate a run of 7 losses is more
  likely than not in 200 trades; 7 losses in a row cost about 6.8% of the
  account at 1% risk, 30.2% at 5% and 52.2% at 10%. TradeAlgo
  (tradealgo.com/trading-guides/stocks/position-sizing-for-traders-the-math-behind-never-blowing-up-your-account)
  calls the 1-2% rule the mathematical floor against ruin and says position
  size should come from the stop distance, not from a fixed notional. A
  trend-following thesis on crypto
  (hdl.handle.net/10362/175265) sizes each trade so the dollar risk is the
  same: position size = risk budget / (entry - stop).
- **Slots and portfolio heat.** Portfolio heat is the total planned open
  risk divided by equity; most professional traders cap it at 6-10% of
  account equity
  (pomegra.io/learn/library/track-e-trading-risk/risk-management/chapter-04-position-sizing-methods/portfolio-heat-concept),
  and a heat limit should come from tested strategy behavior, not a
  universal number
  (studio.kvants.ai/blog/portfolio-heat-in-trading). The engine already
  caps open risk at 6% and allows 4 open trades at once; the round tests
  fewer and more slots and a tighter and looser heat cap.
- **Correlation.** Crypto majors move together: WisdomTree's November 2025
  table shows 3-month daily correlations of 0.87 BTC-ETH, 0.83 BTC-SOL,
  0.90 ETH-SOL and 0.84 BTC-XRP
  (wisdomtree.com/ch/en/insights/research/wisdomtree-crypto-monthly-november-2025/download),
  and an altcoin basket fell on all 45 of the worst BTC+ETH days of
  2021-2025 (pearlixa.com/insights/pdf/altcoins-in-a-btc-eth-portfolio.pdf).
  A correlation guard blocks same-direction trades above 0.85, reduces
  size between 0.70 and 0.85 and allows opposite-direction trades
  (vectra-2.gitbook.io/vectra-docs/risk-management/correlation); a bot
  guide puts the pairwise cap at 0.8 because "three coins that all move
  together are one bet, not three"
  (chrisleekr.github.io/binance-trading-bot/concepts/discovery/). The
  engine has a correlation cap that is off today (0); the round tests 0.5,
  0.6, 0.7 and 0.8.
- **Volatility target.** Volatility-scaled trend following on 8-hour crypto
  data 2020-2025 reached a Sharpe near 1.54 on BTC and 1.80 on ETH with a
  12.5% peak-to-trough drawdown
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5821842); an out-of-sample
  Bitcoin test sizes by inverse volatility with a 50% target capped at 2x
  (enigma.or.id/index.php/economy/article/view/133). The engine already
  targets 48% annual volatility; the round tests 35%, 40%, 55%, 60% and
  off.
- **Drawdown brake.** A 10% fall needs an 11.1% gain to recover, a 50%
  fall needs 100%
  (financialwisdomtv.com/post/nasdaq-trend-following-strategy-less-exposure-lower-drawdown).
  The engine already cuts size linearly from half the limit to the floor
  at the limit and stops new trades past the halt multiple (20/100/125);
  the round tests a tighter and looser limit, floor and halt.

## Hypotheses

Stage A (single change from the baseline construction, 33 variants):

- Risk per trade: `risk_050` (0.5%), `risk_075` (0.75%), `risk_125`
  (1.25%), `risk_150` (1.5%), `risk_200` (2%).
- Slots (max open trades): `slots_1`, `slots_2`, `slots_3`, `slots_5`,
  `slots_6`, `slots_8`.
- Max open risk (portfolio heat): `heat_3` (3%), `heat_4` (4%), `heat_8`
  (8%), `heat_10` (10%).
- Correlation cap: `corr_050`, `corr_060`, `corr_070`, `corr_080`.
- Short weight: `short_050` (0.5), `short_070` (0.7), `short_100` (1.0).
- Vol target: `vol_035`, `vol_040`, `vol_055`, `vol_060`, `vol_off`.
- Drawdown brake: `brake_15` (limit 15%), `brake_25` (limit 25%),
  `brake_floor_050` (floor 0.5), `brake_floor_075` (floor 0.75),
  `brake_halt_150` (halt 1.5), `brake_halt_200` (halt 2.0).

Stage B (combinations: a risk increase paired with a risk reducer, 12
variants):

- `combo_risk125_corr070`: risk 1.25% + correlation cap 0.7.
- `combo_risk125_slots3`: risk 1.25% + 3 slots.
- `combo_risk125_heat4`: risk 1.25% + 4% open risk.
- `combo_risk125_vol040`: risk 1.25% + vol target 0.40.
- `combo_risk125_brake15`: risk 1.25% + brake limit 15%.
- `combo_risk125_short070`: risk 1.25% + short weight 0.7.
- `combo_risk150_corr070_slots3`: risk 1.5% + correlation cap 0.7 + 3
  slots.
- `combo_risk150_corr070_heat4`: risk 1.5% + correlation cap 0.7 + 4%
  open risk.
- `combo_risk075_slots6`: risk 0.75% + 6 slots.
- `combo_slots6_corr070`: 6 slots + correlation cap 0.7.
- `combo_slots6_heat8`: 6 slots + 8% open risk.
- `combo_risk125_corr070_vol040`: risk 1.25% + correlation cap 0.7 + vol
  target 0.40.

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
risk change ships and the construction stays as in round 0.2.98; the round
keeps the UI work only. Nothing here is a promise.
