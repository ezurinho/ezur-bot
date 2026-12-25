# Round 0.3.9 pre-registration: regime risk scaling on the new baseline, month-of-year filters, volatility regime, breakout distance, RSI and ADX caps

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from rounds 0.2.98, 0.2.99, 0.3.0, 0.3.1 and
  0.3.8): channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid
  add at 1R, break-even at 1R, 1% risk, ADX 14 above 25, 200-bar trend
  filter, no new entries that fill on Sunday UTC (`excluded_entry_weekdays:
  [6]`); rule `year_pf16_n75_dd30_core` (yearly rebalance, min trades 75,
  min PF 1.6, max drawdown 30%, core BTC, ETH, SOL, XRP), construction
  `corr0_vol048_085` (max correlation 0, vol target 0.48, short weight
  0.85, 4 slots, 6% open risk, 1% risk), brake 20/100/125.
- Baseline (the 0.3.8 shipped construction, 28 coins):
  - 7 years: 922 trades, profit factor 2.225, net 483,584.25, 7-year CAGR
    53.79%, closed drawdown 14.97%, marked drawdown 15.74%, no losing year.
  - Without the best trade: net 373,596.56, 7-year CAGR 48.52%, same
    drawdowns, no losing year.
  - 2024-2026 fresh start: 475 trades, net 73,235.50, closed drawdown
    14.97%, marked drawdown 26.21%, no losing year.
- The strategy, the coin list and the single-symbol trades do not change in
  this round unless a variant passes every bar below. Every variant is a
  portfolio replay of its own single-symbol trades on one shared account;
  the real engine checks the final choice.

## What the web says (new ideas for this round)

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

## Hypotheses

Stage A (regime risk scaling on the new baseline 28-coin trades; the risk
budget is multiplied by `above` while Bitcoin is above its 200-day simple
moving average and by `below` otherwise; research only, the engine does not
implement it yet):

- `regime_125_075`, `regime_150_050`, `regime_120_080`, `regime_130_070`,
  `regime_125_050`, `regime_150_075`, `regime_above_125`, `regime_below_075`.

Stage B (new idea families on the new baseline):

- Month-of-year fill filters on the baseline 28-coin trades (a trade is
  removed when its fill time `opened_ts` is in the excluded month; the
  yearly rule is rebuilt on the filtered trades; engine-supported through
  `excluded_entry_months`): `skip_sep`, `skip_aug`, `skip_jun`, `skip_q3`
  (July, August, September), `skip_may_sep` (May to September), `skip_dec`.
- Bitcoin volatility regime on the baseline 28-coin trades (no new entries
  when Bitcoin's 30-day annualized realized volatility, from daily closes,
  is above the threshold; research only): `btc_vol_gt_60`, `btc_vol_gt_80`,
  `btc_vol_gt_100`.
- Strategy variants on the 8 coins that ever pass the rule (BTC, ETH, SOL,
  XRP, AVAX, ETC, FIL, NEAR), all with the Sunday fill filter; then the
  baseline portfolio replay; a passing variant is re-run on all 28 coins
  and on the 40-coin pool before it can ship: `max_breakout_15` (skip when
  the breakout close is more than 1.5 ATR beyond the channel edge),
  `max_breakout_20` (2.0 ATR), `rsi_40_70` (RSI(14) 40 to 70),
  `rsi_50_80` (RSI(14) 50 to 80), `adx_max_40` (ADX(14) at most 40),
  `adx_max_35` (ADX(14) at most 35).

Stage C (combinations, fixed before the runs; regime risk scaling 1.25/0.75
with the primary variant of each new family):

- `regime_125_075_skip_sep`, `regime_125_075_btc_vol_gt_80`,
  `regime_125_075_max_breakout_20`, `regime_125_075_rsi_40_70`,
  `regime_125_075_adx_max_40`.

## Bars (relative to the 0.3.8 shipped baseline)

A variant passes only when all of these hold:

- 7-year CAGR above 53.79%.
- Closed drawdown at most 14.97% and marked drawdown at most 15.74%.
- No losing year.
- At least 300 trades.
- Without the best trade: net above 373,596.56, same drawdowns, no losing
  year.
- 2024-2026 fresh start: net above 73,235.50, closed drawdown at most
  14.97%, marked drawdown at most 26.21%, no losing year.
- The real engine matches the replay within 5% (or the difference is
  explained).

## What ships

Nothing changes unless a variant passes every bar: the strategy, the
profile, the 2027 coin list and the forward test stay as they are. The
round adds the research note, this pre-registration, the strategy note,
the report JSON and the script. If a month filter, breakout distance, RSI
or ADX cap passes, the engine supports it (new optional parameters in
`channel_trend`) and the profile moves to the new params after the engine
check matches. If a regime risk scaling or Bitcoin volatility regime
variant passes, the engine does not implement that mechanism yet, so the
round reports it as research only and does not ship it. The round also
ships the UI redesign and the panic mode fix.
