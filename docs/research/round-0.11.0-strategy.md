# Round 0.11.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-26T02:56:17+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 79 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0 and 0.10.0, 129 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### VIX cap 25

- Rule: Skip entries when the VIX close is above 25.
- Why: A high VIX marks a risk-off equity market: crypto breakouts taken while equity volatility is high face a harder tape. The journal had no VIX bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 39.69% not above 40.45%
- base_28: CAGR 39.69%, trades 623, net 234452.45, closed DD 14.12%, marked DD 17.16%, without best 183220.38

### Only trade when the 10-year yield is below its SMA(50)

- Rule: Skip entries when the 10-year Treasury yield is above its SMA(50).
- Why: Rising long yields tighten financial conditions and pull money out of risk assets; the round tests entries only while the 10-year yield sits below its 50-day average.
- Result: FAILED — 7-year CAGR 13.85% not above 40.45%
- base_28: CAGR 13.85%, trades 270, net 36995.99, closed DD 8.34%, marked DD 12.77%, without best 20237.87

### Only trade when gold is below its SMA(200)

- Rule: Skip entries when gold is above its SMA(200).
- Why: Gold above its 200-day average is the classic safe-haven bid; the round tests entries only while gold sits below its 200-day average (risk-on).
- Result: FAILED — 7-year CAGR 6.79% not above 40.45%
- base_28: CAGR 6.79%, trades 185, net 14606.95, closed DD 19.42%, marked DD 28.99%, without best 7413.87

### BTC basis cap 5 bps

- Rule: Skip longs when the BTC perp basis is above 5 bps and shorts when it is below minus 5 bps.
- Why: A rich perp basis means leveraged longs pay up to stay in; a deep discount means crowded shorts. The round caps the daily mean BTC perp basis at 5 bps on each side.
- Result: FAILED — 7-year CAGR 39.71% not above 40.45%
- base_28: CAGR 39.71%, trades 654, net 234745.23, closed DD 13.16%, marked DD 19.97%, without best 178835.63

### Skip the first 3 days of the month

- Rule: Skip entries that fill on day 1 to 3 of the month.
- Why: Month-of-year, weekday and hour exclusions were tested in earlier rounds; the day of the month was never tested. The round skips the first three days of the month.
- Result: FAILED — 7-year CAGR 37.66% not above 40.45%
- base_28: CAGR 37.66%, trades 708, net 209238.97, closed DD 17.79%, marked DD 20.19%, without best 160188.95

### Streak cap 3 bars

- Rule: Skip entries when the last 3 bars all closed in the trade direction.
- Why: A breakout after three closes in the same direction is a late entry into a stretched move. The journal had no close streak bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 28.05% not above 40.45%
- base_28: CAGR 28.05%, trades 501, net 116148.65, closed DD 19.35%, marked DD 19.1%, without best 96069.27

### 365-day high distance cap 30%

- Rule: Skip longs when the close is more than 30% below its 365-day high and shorts when more than 30% above its 365-day low.
- Why: A coin far below its 365-day high is in a deep drawdown and its breakouts fail more; the mirror for shorts far above the 365-day low. The round caps that distance at 30%.
- Result: FAILED — 7-year CAGR 19.79% not above 40.45%
- base_28: CAGR 19.79%, trades 245, net 63494.16, closed DD 8.04%, marked DD 18.18%, without best 47576.37

### OBV confirms the trade

- Rule: Longs need on-balance volume above its SMA(20); shorts need it below.
- Why: On-balance volume tracks whether volume flows with the move; the round tests entries only when OBV confirms the trade direction.
- Result: FAILED — closed drawdown 17.07% deeper than 15.93%
- base_28: CAGR 40.64%, trades 732, net 247026.45, closed DD 17.07%, marked DD 19.99%, without best 190738.78

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

