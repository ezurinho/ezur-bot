# Round 0.3.9: regime risk scaling on the new baseline, month-of-year filters, volatility regime, breakout distance, RSI and ADX caps

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about the new ideas

- **Month-of-year seasonality.** Stock Trader's Almanac, "The Seasonality of
  Cryptocurrencies: Analysis of Recurring Price Trends in Bitcoin" (Adrian
  Zduńczyk and Jeffrey A. Hirsch): September is the only negative month for
  Bitcoin over the last 13 years, with an average loss of 6.45%. Bitwise
  (Matt Hougan, "Why Are Septembers So Terrible?", 9 September 2024):
  since Bitcoin started trading in 2010 it fell 4.5% on average in
  September, the worst month and one of only two negative months, down in
  nine of 13 Septembers, with September 2011 the worst month ever (-41.2%).
  "Month of the year effect in the cryptocurrency market and portfolio
  management" (doi 10.15421/191904): March and October returns are three to
  four times higher than other months, while July, August and September
  look like the worst months for Bitcoin buyers. The round tests skipping
  September, August, June, the third quarter (July-September), May to
  September and December on the fill month.
- **Volatility regime.** Loubaris and Koraich, "Trend-Following Indicators
  Under Stable and High-Volatility Market Regimes: An Empirical Assessment
  Using GARCH-Based Volatility Classification" (Journal of Risk and
  Financial Management 19(10), 780, 6 October 2026): with GARCH(1,1)
  regimes, return volatility rises from 1.213% in stable conditions to
  2.489% in the high-volatility regime and persistence from 0.890 to 0.983;
  individual indicators sit near 50% directional accuracy and combining
  them raises accuracy while cutting the number of signals. Nguyen,
  "Systematic Trend-Following with Adaptive Portfolio Construction"
  (arXiv 2602.11708, 12 February 2026): AdaptiveTrend on 6-hour bars over
  150+ pairs, 2022-2024, uses a trailing stop calibrated to intraday
  volatility regimes and a rolling Sharpe selection, reaching Sharpe 2.41,
  maximum drawdown -12.7% and Calmar 3.18. Mesicek, "VIX and Trend
  Following Revisited: Nearly a Decade of Out-of-Sample Evidence" (Alpha
  Architect, 14 August 2026): a volatility-dependent momentum lookback
  tested out of sample from August 2017 to June 2026. The round tests a
  simple Bitcoin volatility regime: no new entries when Bitcoin's 30-day
  annualized realized volatility is above 60%, 80% or 100%.
- **Breakout distance.** PatternSmart, "ATR-Normalized Breakout Distance
  Confirmation" (4 December 2026): a close one tick above resistance and a
  close far above resistance both count as a breakout, but their distance
  relative to recent volatility is very different; it measures the
  penetration as (close - resistance) / prior 14-period ATR and requires at
  least 0.30. BriefGuard, Moostrade and DailyIQ make the same point: an
  ATR-normalized breakout distance filters false breakouts and stops
  over-filtering in quiet markets. The round tests the other side of the
  coin: skip entries when the breakout close is more than 1.5 or 2.0 ATR
  beyond the channel edge (do not chase an extended breakout).
- **RSI confirmation.** Singh and Priyanka, "Unlocking Trading Insights: A
  Comprehensive Analysis of RSI and MA Indicators" (2025): RSI overbought
  and oversold signals combined with moving-average trend filters refine
  entries and exits. "Technical Trading and Higher-Order Risks" (Exploratio
  Journal, 2026): RSI with a moving-average trend filter on 30 Dow Jones
  stocks, 2015-2025. The round tests an RSI(14) band of 40-70 and 50-80 on
  the breakout bar.
- **ADX cap.** Quant Signals, "ADX Trading Strategy: 763 Backtests Show How
  to Filter Weak Trends" (Marcus Reid, 18 March 2026): 4,236 trades and 24
  ADX variations; 15 of 24 were profitable; ADX trend filtering cut trade
  frequency by 60-80% but did not consistently improve profitability; the
  best result was BTCUSD daily with profit factor 1.56. Murphy's classic
  reading: an ADX above 40 that turns down is an early sign of exhaustion.
  The round tests an upper ADX cap of 40 and 35 on top of the existing ADX
  25 floor.
- **Regime risk scaling from round 0.3.8.** On the old baseline, risk
  budget x1.25 above the Bitcoin 200-day simple moving average and x0.75
  below reached 58.21% CAGR with 16.80% closed and 17.24% marked drawdown
  and passed every replay bar on 28 and 40 coins; it was research only
  because the engine does not implement regime risk scaling yet. The round
  re-tests it on the new baseline (which already skips Sunday fills) with
  more multipliers: 1.25/0.75, 1.5/0.5, 1.2/0.8, 1.3/0.7, 1.25/0.5,
  1.5/0.75, above only (1.25/1.0) and below only (1.0/0.75).

## What was tested

- Pre-registration: `docs/research/round-0.3.9-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.9-strategy.md`.
- Raw report: `docs/research/round-0.3.9-report.json`.
- Script: `tools/run_309_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Baseline: the 0.3.8 shipped construction (channel_trend channel 30, stop
  3 ATR, trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1% risk,
  ADX 14 above 25, 200-bar trend filter, no Sunday fills; rule
  `year_pf16_n75_dd30_core`, construction `corr0_vol048_short085`, brake
  20/100/125) on the 28 coins.
- Stage A: 8 regime risk scaling variants on the baseline 28-coin trades
  (risk budget multiplied above and below the BTC 200-day SMA; research
  only, the engine does not implement it yet).
- Stage B: 6 month-of-year fill filters on the baseline 28-coin trades
  (engine-supported through `excluded_entry_months`), 3 Bitcoin volatility
  regime filters on the baseline 28-coin trades (research only), and 6
  strategy variants on the 8 coins that ever pass the rule (BTC, ETH, SOL,
  XRP, AVAX, ETC, FIL, NEAR), all with the Sunday fill filter: max breakout
  distance 1.5 and 2.0 ATR, RSI(14) 40-70 and 50-80, ADX cap 40 and 35.
- Stage C: 5 pre-registered combinations: regime risk scaling 1.25/0.75
  with skip September, with BTC volatility above 80%, with max breakout
  2.0 ATR, with RSI 40-70 and with ADX cap 40.
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- **No rule change.** The round tested 28 ideas (8 regime risk scaling
  variants, 6 month-of-year entry filters, 3 Bitcoin volatility regime
  filters, 6 breakout, RSI and ADX variants and 5 combinations). None
  passed every pre-registered bar, so the strategy, the profile and the
  2027 coin list stay as in round 0.3.8: channel_trend with no Sunday
  fills. The engine gets three new optional parameters that default to off
  (`adx_max`, `max_breakout_atr`, `excluded_entry_months`) so a future
  round can ship them without a code change; the profile does not set them.
- **Baseline numbers (the 0.3.8 shipped construction).** 7 years: 922
  trades, profit factor 2.23, net 483,584.25, 7-year CAGR 53.79%, closed
  drawdown 14.97%, marked drawdown 15.74%, no losing year. Without the best
  trade: net 373,596.56, CAGR 48.52%, same drawdowns, no losing year.
  2024-2026 fresh start: 475 trades, net 73,235.50, closed drawdown 14.97%,
  marked drawdown 26.21%, no losing year.
- **Real engine check.** 2026 only: replay 21,105.46 / 135 trades against
  the engine 20,889.85 / 137 trades (net 1.02%, trades 1.48%, accepted).
  2024-2026: replay 74,182.58 / 419 trades against the engine 66,308.63 /
  430 trades (net 10.61%, trades 2.63%, accepted, explained by the live
  signal path).
- **Monte Carlo (2,000 draws of one year, baseline):** median +52.29% (p5
  +2.43%, p95 +196.74%), median max drawdown 7.27% (p95 13.23%), 3.4%
  chance of a losing year, 0% ruin.
- **What did not pass.** Regime risk scaling: 1.25/0.75 57.00% CAGR with
  17.17% / 17.46% drawdown (closed drawdown over the 14.97% bar); 1.5/0.5
  58.89% with 20.28% / 20.52%; 1.2/0.8 55.90% with 16.54% / 16.84%;
  1.3/0.7 57.95% with 17.80% / 18.08%; 1.25/0.5 52.33% with 17.17% /
  17.51%; 1.5/0.75 63.84% with 20.28% / 20.49%; above only 59.93% with
  17.17% / 17.42%; below only 49.69% with 13.97% / 15.17% (CAGR under the
  bar). Month filters: skip September 54.68% with 15.78% / 15.94% (closed
  drawdown over the bar); skip August 39.27% with 17.98% / 17.88%; skip
  June 50.14% with 18.65% / 18.84% and a losing 2022; skip the third
  quarter 33.04% with 14.02% / 18.57% and a losing 2025; skip May to
  September 28.79% with 12.53% / 17.87%; skip December 54.92% with 15.78%
  / 15.94%. Bitcoin volatility regime: above 60% 47.08% with 14.71% /
  15.10% and a losing 2021; above 80% 54.57% with 15.78% / 16.14%; above
  100% 53.26% with 15.78% / 15.95%. Strategy variants: max breakout 1.5 ATR
  37.53% with 16.37% / 20.13%; 2.0 ATR 47.00% with 15.66% / 16.34%; RSI
  40-70 15.63% with 9.54% / 10.62% and a losing 2026; RSI 50-80 31.76%
  with 16.31% / 18.09% and losing 2022 and 2026; ADX cap 40 37.02% with
  9.51% / 15.57% and a losing 2025; ADX cap 35 28.12% with 7.03% / 12.23%.
  Combinations: regime 1.25/0.75 with skip September 57.78% with 17.26% /
  17.50%; with BTC volatility above 80% 59.09% with 19.36% / 19.67%; with
  max breakout 2.0 ATR 49.01% with 14.83% / 15.21%; with RSI 40-70 16.72%
  with 9.17% / 9.60% and a losing 2026; with ADX cap 40 40.98% with 11.08%
  / 13.58% and a losing 2025.
- **UI and reliability.** The dashboard gets a new visual identity (see the
  changelog): midnight ink-blue surfaces, parchment text, a brass accent
  and a violet data accent, Sitka and Bahnschrift type, ruled ledger
  sheets, brass corner marks and a wax-seal status dot. The research card
  now carries the `regime`, `month` and `vol` families next to the
  strategy variants and the combinations, so it reads "Tested 28 ideas: 8
  regime risk scaling variants, 6 month-of-year entry filters, 3 Bitcoin
  volatility regime filters, 6 breakout, RSI and ADX variants and 5
  combinations. None passed every bar, so the rules stay the same." The
  panic mode banner now measures the real age of the last candle against
  the strategy timeframe instead of the snapshot staleness, so a quiet 4h
  market no longer shows "last candle 240 min ago" while the engine is
  fine.
- **Limits.** The 7-year window is in-sample research, not a promise. The
  forward test stays the gate: 40 closed paper trades with a profit factor
  above 1.335. Paper only, no real money until the forward test passes.

## Limits

- The 7-year window is in-sample research, not a promise. The forward test
  stays the gate: 40 closed paper trades with a profit factor above 1.335.
- The month filter removes trades by the fill time; the engine checks the
  UTC month of the fill bar (`excluded_entry_months`). The Bitcoin
  volatility regime filter and the regime risk scaling are research only:
  the engine does not implement them yet.
- The regime risk scaling multiplies the risk budget above and below the
  BTC 200-day moving average; it raises the return and the drawdown
  together, and on the new baseline the drawdown goes over the bar.
- The strategy variants screen on the 8 coins that ever pass the rule; a
  passing variant is re-run on all 28 base coins and on the 40-coin pool
  before it can ship.
- The sealed holdout from 2026-12-01 is still untouched.
