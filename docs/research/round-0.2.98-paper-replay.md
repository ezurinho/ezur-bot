# Round 0.2.98 paper replay: the same rules and costs on 2026 candles

Paper replay only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

## What this is

The forward paper test needs 40 closed paper trades since 2026-12-23 with a
profit factor above 1.335. At about 143 trades a year across five coins, that
takes months. The replay runs the same portfolio engine, strategy, risk,
portfolio construction, brake and costs on the 2026 candles before the sealed
holdout, and scores the result with the same 40-trade goal.

It is a replay, not a promise. The 2026 candles are in-sample for the strategy
params (chosen on 2020-2026), so the replay says what the rules did on that
year, not what they will do next. The forward test stays the gate.

## Settings

- Window: 2026-01-01T00:00:00+00:00 to 2026-12-01T00:00:00+00:00.
- Coins: BTC, ETH, FIL, SOL, XRP (the 2026 walk-forward list: the passing
  coins plus the core coins BTC, ETH, SOL and XRP).
- Start: 25,000 USDT.
- Strategy: channel_trend, channel 30, ATR 14, stop 3.0 ATR, rr 6.0, filter
  200, ADX 14 / 25, trailing target with trail 4.0 ATR, long and short.
- Risk: 1.0% per trade, 6 trades a day, 4 slots, 6% open risk, volatility
  target 48%, short weight 0.85, max correlation 0.0, daily loss 2%, drawdown
  20%, soft brake floor 1.0 and halt 1.25, pyramid at 1R with 0.5 add and one
  add, max hold 1000 bars, funding filter BTC 3 bps, ETH 3 bps, SOL 0, XRP 0.
- Costs: 5 bps taker per side, next-open fills, one tick slippage, half
  spread 0.07 bps, real Binance funding for BTC, ETH, SOL and XRP; FIL pays
  no funding.
- Selection: walk-forward yearly, min trades 75, min profit factor 1.6, max
  drawdown 30% of 25,000, core coins always in.

## Result

- Trades: 142 (38 wins, 104 losses).
- Net: +19,648.35 (+78.59% on 25,000).
- Profit factor: 2.598 (gross profit 31,946.86, gross loss 12,298.50).
- Win rate: 26.76%.
- Average win: 840.71; average loss: 118.25; payoff ratio: 7.11.
- Breakeven win rate at this payoff: 12.33%; the test won 26.76%, above it.
- Expectancy: 138.37 per trade.
- Max drawdown: 4,672.49 (18.69%); longest wait under the high: 196.17 days;
  wait under the high at the end: 7.83 days; recovery factor 4.21.
- Longest losing streak: 18 trades (-2,861.36); longest winning streak: 8
  trades (+4,437.27).
- Fees: 854.78; funding: -131.70.
- Years: 2026 +19,648.38; no losing year.
- Profit factor without the best trade: 1.93; without the 3 best: 1.31.
- Average hold: 99.38 hours (winners 192.63, losers 65.31).
- Pace: 0.43 trades a day.
- The same 40-trade goal: 142 trades and a profit factor of 2.5976 above
  1.335, so the replay clears the test (`reached: true`, `status: passed`).

The research engine run on the same window made 142 trades, net 19,648.39,
profit factor 2.598, max drawdown 18.69%, fees 854.78 and funding -131.67.
The replay matches it: same trade count, same profit factor, same drawdown
and costs, with a 0.04 net difference and one trade near breakeven on the
other side.

## How to read it

- The replay is the honest way to see the 40-trade test filled faster without
  real money: same rules, same costs, same engine, 2026 candles.
- It does not replace the forward test. The forward test is out-of-sample and
  stays the gate before real money.
- The 2026 candles are in-sample for the strategy params. A replay of a year
  the params were chosen on is a check of the rules, not a forecast.
- The replay runs once in the background and is cached in the profile folder
  (`paper_replay.json`). It is keyed by the strategy, risk, portfolio,
  execution and instruments settings plus the window, so a config change
  recomputes it.
- The replay never touches the live book, the holdout window or real money.
