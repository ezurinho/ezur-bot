# Round 0.23.0 futures note: the Nasdaq prop firm reel and the paper test pace

Paper research only. No account, no key, no order. The sealed holdout from 2026-12-01 is untouched.

## The paper test pace

- The gate: 40 closed paper trades since 2026-12-23T00:00 UTC with a profit factor above 1.335.
- Live book at 2026-12-28T08:00 UTC: 1 closed trade (ETH long, opened 2026-12-25T12:00, closed 2026-12-28T04:00, stop, -118.72 USDT, -0.91R). The engine is healthy: 1 trade taken, 2 FIL shorts skipped by the ADX filter (ADX 17 and 24 below 25), and 1 ETH filter row written on a restart after the order was already armed.
- The 2026 replay with the same rules and costs (2026-01-01 to 2026-12-01, 5 coins, 25,000 start): 123 trades, net +22,949.96 (+91.8%), profit factor 3.102, win rate 30.89%, max drawdown 3,515.74 (14.06%), fees 859.02, funding -128.12, no losing year. Pace: 123 trades in 334 days = 0.37 a day = 2.58 a week.
- At the replay pace, 40 trades take about 15.5 weeks from 2026-12-23: around 2027-04-10. The dashboard's own pace line reads 1 trade in 5 days (0.19 a day) and projects 2027-07-24; that is one trade, too small to project.
- The 2027 coin list stays BTC, ETH, FIL, SOL, XRP: the walk-forward rule picks BTC, ETH, FIL from the closed book and the core coins BTC, ETH, SOL, XRP are always in.

## Honest ways to get more signals, and why they fail the gate

The gate bars are the shipped strategy plus the earlier promotions measured through the same pipeline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%. A candidate must beat all of them.

- **More coins**: the 8 coins that pass the bar (BTC, ETH, XRP, ETC, SOL, NEAR, AVAX, FIL) with 5 open slots made +412,368 USDT (PF 1.33, 50.5% a year) with a 32.3% peak drawdown: fails the drawdown bar. The same trades with a 20% volatility target made +87,664 (PF 1.77, 24.0% a year, 11.5% drawdown): fails the CAGR bar. The walk-forward list (prior years only) made +22,671 over 2024-2026 (24.0% a year). (Round 0.2.91.)
- **Another timeframe**: 1-day bars 16.02%, 12-hour bars 23.29%, 8-hour bars 36.39% a year: all below 42.21%. (Round 0.3.0.) 1-hour and 15-minute bars were not tested on the 28 coins: the repo only has BTC 1h and BTC 15m files.
- **A more frequent strategy**: channel 20 made 1,181 trades, 58.35% a year, closed drawdown 20.27%: fails the drawdown bar. Channel 20 + stop 2.5: 1,169 trades, 65.45%, 21.99%: fails. ADX 20: 1,098 trades, 59.37%, 18.66%: fails. Stop 2.5: 1,012 trades, 61.86%, 17.23%: fails. Trail 5: 943 trades, 65.28%, 16.15% closed, 19.57% marked: fails the marked drawdown bar. (Round 0.2.97.)
- **More profiles**: a second paper profile needs a candidate that passes the bars first. Round 0.23.0 tested 12 new families; the result is in `docs/research/round-0.23.0.md`. No candidate exists today.
- **What does not change**: the forward test stays the gate. Changing the strategy resets the 40-trade count, so a faster rule is not a shortcut; it starts a new test.

## The Nasdaq prop firm reel: what it is

- **TwoBrosTrade** (@twobrostrade on X and YouTube) is a Spanish-language NQ/ES futures education account: a Hotmart mentorship on the New York open, liquidity sweeps and the opening range, and TradingView indicators: Range Killer v2 (the range of the first 5-minute candle at 09:30 New York), Volume Suite (volume bubbles, volume profile, NY VWAP and opening range) and TBT TEST Z.
- **The reel's approach**: a Nasdaq futures bot on 10-minute candles with orderflow confirmation, 10 contracts, stop loss 1,000 and take profit 1,500, with configs for prop firm exams or funded accounts, run on LUCID (Lucid Trading).
- **Lucid Trading rules** (LucidPro 50K, checked 2026-12-28): profit target 3,000, max loss 2,000 (end-of-day trailing), daily loss limit 1,200 if chosen, max 4 mini / 40 micro contracts, no consistency rule in the evaluation, 40% consistency on the funded account, 90% payout, flat by 4:45 PM New York, bots allowed with conditions (automated systems and copiers are permitted, but the LucidPro and LucidDirect agreements require prior written approval for automated software and ban third-party-owned bots; HFT, microscalping and hedging are banned).
- **The sizing math**: 10 NQ contracts are $200 a point, so a 1,000 stop is 5 points and a 1,500 target is 7.5 points. NQ moves 60 to 100 points on a normal day and scalping stops are usually 8 to 25 points: a 5-point stop is inside the noise. 10 MNQ contracts are $20 a point, so the same dollars are 50 and 75 points: plausible, but 1,000 is 2% of a 50K account, two losses hit the 2,000 max loss and two wins hit the 3,000 target. With a 50% win rate the chance of two wins before two losses is 50% before costs and less after costs and slippage. On a funded account the 40% consistency rule means a 1,500 day is 50% of a 3,000 profit.

## What the honest backtests say about the opening range breakout

- ChartTrainer (887 NQ sessions, 5-minute range, 1 point costs): 1R target 51.6% wins, +0.01R a trade; 2R target 38.0%, +0.06R; hold to the close 29.5%, +0.13R. None is far enough from zero to rule out luck; the 2R version made +0.11R in 2023, +0.14R in 2024, +0.05R in 2025 and -0.06R in 2026 through October.
- test-max (NQ opening range breakout since 2010, 3,616 trades): +0.020R before costs, -0.013R after costs, profit factor 0.96, worst drawdown 100.6R.
- EdgeLab (NQ 1-minute, 2010 to April 2026): the plain breakout lost 27% after costs.
- Alpha Charts (MNQ 5-minute, October 2024 to October 2026, $0.75 a contract each side and one tick of slippage): the Zarattini and Aziz first-candle rule made 512 trades, 27.3% wins, profit factor 1.03, +9.6%, worst drawdown -28.8%, and -10.4% in the last 8 months; the 5-minute opening range 2R rule made 514 trades, 41.1% wins, profit factor 1.08, +25.6%, worst drawdown -24.2%, and -20.3% in the last 8 months.
- stefandevelops/nq-prop-trading (CME NQ data from Databento, design July 2024 to December 2025, holdout January to September 2026): initial balance acceptance breakout +0.19R in both periods (232 and 117 trades); opening range breakout 15m +0.14R in both (312 and 64 trades); absorption reversal -0.02R then -0.29R (rejected); value area rotation +0.03R then -0.10R; failed auction -0.11R then -0.06R. Pass rate is limited by time, not drawdown: 21-session challenges pass 2% to 21% of the time; the firm's 19-dollar 30-day extensions with a flat 350-dollar risk raise the pass rate to about 80% at about 100 dollars of fees a pass. NQ's 1-minute noise means structure stops of 50 to 80 points; on a 2,000 to 3,000 drawdown that is 1 to 4 MNQ contracts.

## Verdict for ezur-bot

- **It is another product, not an adaptation.** ezur-bot is a local paper-trading terminal on public crypto candles: OKX spot 4h files, 5 bps taker fees, funding for BTC, ETH, SOL and XRP, no broker adapter (live.adapter_implemented is false, broker is none), no futures data, no orderflow data (footprint, delta, DOM, level 2) and no prop firm rule engine. The research pipeline, the gate bars and the forward test are all built on crypto 4h candles.
- **The reel's edge is not proven.** The public backtests of the same opening range rule on NQ are near break-even after costs, and the 10-contract, 1,000/1,500 sizing is a high-variance race to two wins or two losses. The orderflow confirmation is discretionary in the sources that show a positive result; the mechanical version is thin.
- **If Esteban wants to pursue it**, the honest plan is a separate research track, not a change to ezur-bot:
  1. Buy CME NQ and MNQ 1-minute and 5-minute data (Databento or a similar vendor) and, for orderflow, tick or level 2 data for a sample of sessions.
  2. Build a backtester with the Lucid rules: end-of-day trailing drawdown, daily loss limit, 40% consistency, 4:45 PM flat, commissions and one tick of slippage.
  3. Pre-register the exact reel config (10-minute candles, 10 contracts, stop 1,000, target 1,500) and the opening range family, and test it on the design window and a holdout.
  4. Only if it passes, run a paper forward test of 40 trades before paying for an evaluation. The evaluation fee is a cost, not an investment.
- **What ezur-bot can add cheaply**: a prop firm rule simulator (end-of-day trailing drawdown, daily loss limit, consistency, flat time) that scores any trade list against a firm's rules. It is useful for crypto and futures and does not need a broker. It is a feature, not a promise of money.

## Limits

- The paper test pace is a projection from the 2026 replay (in-sample for the strategy params), not a promise.
- The futures sources are public pages checked on 2026-12-28; prop firm rules change and the firm's dashboard is the final word.
- No futures data was downloaded and no futures backtest was run in this round.
