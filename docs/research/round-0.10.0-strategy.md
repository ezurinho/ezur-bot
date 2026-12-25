# Round 0.10.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-25T22:46:05+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 71 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0 and 0.9.0, 121 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### Wick cap 50%

- Rule: Skip entries when the wick against the trade side is above 50% of the bar range.
- Why: A long wick against the breakout is a failed push: price hit the level and came back. The journal had no negative wick bucket, so the round tests the idea directly.
- Result: FAILED — 2024-2026 fresh marked drawdown 23.73% deeper than 23.11%
- base_28: CAGR 40.69%, trades 712, net 247799.61, closed DD 15.91%, marked DD 19.87%, without best 193011.91

### Skip RSI divergence over 20 bars

- Rule: Skip longs when the bar makes a new 20-bar high but RSI(14) is lower than at the prior high; the mirror for shorts.
- Why: A new high with a lower RSI is the classic momentum warning (bearish divergence), and the mirror for shorts. The journal had no negative divergence bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 36.08% not above 40.45%
- base_28: CAGR 36.08%, trades 672, net 191048.52, closed DD 11.87%, marked DD 17.24%, without best 145377.2

### BTC correlation cap 0.8

- Rule: Skip entries when the 30-day correlation of the coin with BTC is above 0.8.
- Why: A coin that moves almost one for one with BTC has no independent breakout; capping the 30-day correlation keeps the coins with their own move.
- Result: FAILED — 7-year CAGR 10.14% not above 40.45%
- base_28: CAGR 10.14%, trades 339, net 24168.53, closed DD 9.63%, marked DD 19.37%, without best 15737.46

### BTC/ETH correlation cap 0.8

- Rule: Skip entries when the 30-day correlation between BTC and ETH is above 0.8.
- Why: When BTC and ETH move as one, the whole market is one trade; capping the BTC/ETH correlation keeps the entries where the market is less crowded.
- Result: FAILED — 7-year CAGR 11.85% not above 40.45%
- base_28: CAGR 11.85%, trades 194, net 29746.53, closed DD 11.64%, marked DD 18.81%, without best 15416.4

### Relative volume above the median

- Rule: Only take breakouts when the bar volume is above the 50th percentile of the last 200 bars.
- Why: A breakout on above-median volume over the last 200 bars has more participation than a quiet one. The journal had no negative relative volume bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 39.05% not above 40.45%
- base_28: CAGR 39.05%, trades 716, net 226276.5, closed DD 15.61%, marked DD 20.52%, without best 171961.2

### Dollar volume floor 1M

- Rule: Skip entries when the median 50-bar dollar volume is below 1 million USDT.
- Why: Thin markets slip more and their breakouts fail more. Free historical order book depth is not available for the 28 coins over 2020-2026, so the round uses the median dollar volume (close times volume) as the liquidity proxy.
- Result: FAILED — 7-year CAGR 39.69% not above 40.45%
- base_28: CAGR 39.69%, trades 650, net 234434.51, closed DD 13.59%, marked DD 19.27%, without best 187709.84

### Funding 3 bps with open interest +2%

- Rule: Skip longs when the funding rate is above 3 bps and BTC open interest grew more than 2% in 24 hours; the mirror for shorts.
- Why: Extreme funding alone was tested in 0.9.0; the combination of crowded funding and rising open interest marks leverage piling on the same side of the book.
- Result: FAILED — 7-year CAGR 40.06% not above 40.45%
- base_28: CAGR 40.06%, trades 735, net 239312.0, closed DD 15.97%, marked DD 20.22%, without best 184519.98

### Only trade the US session

- Rule: Only take entries that fill at 16:00 or 20:00 UTC (the US session).
- Why: Day and hour exclusions were tested in 0.3.9, 0.4.0 and 0.5.0; this round adds the allow-list form (entry_hours, entry_weekdays) and tests the US session, when the volume is highest.
- Result: FAILED — 7-year CAGR 24.30% not above 40.45%
- base_28: CAGR 24.3%, trades 445, net 89644.65, closed DD 13.91%, marked DD 19.02%, without best 62819.74

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

