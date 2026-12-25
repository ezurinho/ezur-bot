# Round 0.3.8 pre-registration: day-of-week entry filters, near-miss refinements and return ideas

Paper research only. No account, no key, no order. Written before the runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Base rules (what ships from rounds 0.2.98, 0.2.99, 0.3.0 and 0.3.1):
  channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at
  1R, break-even at 1R, 1% risk, ADX 14 above 25, 200-bar trend filter;
  rule `year_pf16_n75_dd30_core` (yearly rebalance, min trades 75, min PF
  1.6, max drawdown 30%, core BTC, ETH, SOL, XRP), construction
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
  this round unless a variant passes every bar below. Every variant is a
  portfolio replay of its own single-symbol trades on one shared account;
  the real engine checks the final choice.

## What the web says (new ideas for this round)

- **Day-of-week entry filters.** Concretum Group, "Seasonality in Bitcoin
  Intraday Trend Trading" (concretumgroup.com, January 2026): a long-short
  ensemble of high-frequency Bitcoin trend models, volatility-scaled to a
  20% annual target, earned a gross Sharpe near 1.6 over 2018-2025 against
  just below 0.8 for a volatility-targeted long-only Bitcoin portfolio. Its
  returns by hour of the week show a clear pattern: strongly positive from
  Sunday at about 7:00 PM New York time (Monday 00:00 UTC) for roughly the
  next 24 hours into Monday, which the authors call the "Monday Asia Open
  Effect"; US Sunday morning is negative, with choppier price action and
  more mean reversion; the pattern is stronger after mid-2020. The authors
  say exploiting it is future work. The other side: Kumari, Wasan and
  Chhimwal, "The Weekend Effect in Crypto Momentum: Does Momentum Change
  When Markets Never Sleep?" (Advances in Consumer Research, September
  2025): a 7-day momentum strategy on ten major coins from January 2020 to
  April 2025 finds weekend momentum returns significantly above weekday
  returns, especially for altcoins, with higher Sharpe ratios and lower
  maximum drawdowns. The two sources disagree on the sign for weekends, so
  the round tests both directions: skip Saturday fills, skip Sunday fills,
  skip weekend fills, skip the US Sunday morning fills (Sunday 16:00 and
  20:00 UTC), skip weekend shorts and skip weekend longs. The filter is on
  the fill time (`opened_ts`): the engine gets `excluded_entry_weekdays`
  (UTC weekday of the fill bar), so the engine check matches the replay.
- **Turtle trend following, put on trial.** Bilal Khan, "A Systematic
  Evaluation of Turtle Trend Following: Robustness, Regime Filters,
  Volatility Conditioning, and Cross-asset Transfer" (SSRN 7573918, October
  2026): the canonical Turtle System 2 on a 16-market futures panel
  2004-2026 gives 9.0% CAGR with an -84.0% maximum drawdown; a robust
  variant (long-only entries conditioned on the 200-day moving average,
  0.5% risk per unit, a 15% entry-size volatility multiplier, breakeven
  stop and partial profit-taking) reaches 21.0% CAGR with -39.3% maximum
  drawdown on futures and, locked and unmodified, 38.7% CAGR with -41.3%
  maximum drawdown on a 10-coin crypto basket against 63.4% / -83.4% for
  Bitcoin buy-and-hold. Three findings stand out: the P&L across the
  200-day moving-average boundary is strongly asymmetric (-$8.8M below
  against +$112.7M above in-sample futures), so the boundary acts mostly as
  an exposure selector; the probability of imminent large moves is modestly
  predictable (out-of-sample AUC 0.583) while their direction is not; and
  under retail costs the trend premium has a cost-breakeven boundary
  between 1-hour and 4-hour bars. The 200-day moving-average filter was
  already tested in round 0.3.6 (`filter_days_200` 34.82% CAGR) and failed,
  so the round tests the sizing side instead: regime risk scaling (1.25x
  above the 200-day moving average and 0.75x below; 1.5x and 0.5x) as a
  research-only construction variant.
- **Robust edge or backtest illusion.** Putri and Sanjaya, "Robust Edge or
  Backtest Illusion? Out-of-Sample Evidence on Trend-Following Strategies
  for Bitcoin" (Enigma in Economics 4(1), 2026): a parsimonious ensemble of
  eight canonical trend and time-series-momentum signals, sized by
  inverse-volatility targeting (50% annual target, capped at 2x), net of 15
  bps per side, reaches a full-sample Sharpe of 1.57 against 1.21 for
  buy-and-hold and halves the maximum drawdown (-44% against -86%); in the
  untouched 2022-2026 test it beats buy-and-hold on return (+15.7% against
  +7.7%) and drawdown (-38% against -67%); the factor model shows market
  beta 0.262 and alpha indistinguishable from zero. This supports the
  ensemble and volatility targeting already tested in rounds 0.3.5 and
  0.3.6. The round tests a higher volatility target (0.65 and 0.70) with
  the 0.3.7 market de-risk overlay, because volatility target 0.60 with the
  overlay was the closest miss of 0.3.7 (50.85% CAGR with 16.11% closed and
  16.38% marked drawdown against the 53.23% CAGR bar).
- **Position sizing in a bear market.** "Crypto Position Sizing Explained"
  (intelligencecrypto.org, Q2 2026): three-tier entries, the Kelly
  criterion for crypto and bear-market sizing adjustments. The round tests
  the simple version of bear-market sizing: regime risk scaling above and
  below the 200-day moving average (see the Turtle paper).
- **Near-miss refinements from round 0.3.7.** Stop 2.5 ATR with trailing
  4.5 ATR reached 70.63% CAGR with 19.15% closed and 20.30% marked drawdown;
  stop 2.5 with trailing 5 reached 66.73% with 20.52% / 21.72% and a losing
  2022; stop 2.5 with ADX 22 reached 61.48% with 19.63% / 20.08%; re-entry
  with stop 2.5 reached 57.73% with 19.41% / 19.72%; trailing 4.5 alone
  reached 60.95% with 20.96% / 21.01%; pyramid add fractions 0.25 and 0.35
  cut the return to 45.91% and 48.54%; two pyramid adds reached 65.53% with
  17.69% / 26.66% (round 0.3.6). The round tests higher pyramid fractions
  (0.75 and 1.0), trailing 4.25 ATR, stop 2.5 with trailing 4.5 plus ADX 22,
  filter 220 or channel 28, and the weekend filter on top of the closest
  near-misses (stop 2.5 with trailing 4.5, stop 2.5 with trailing 5, stop
  2.5 with ADX 22, trailing 5, stop 2.5, ADX 20, filter 150 and re-entry
  with stop 2.5).

## Hypotheses

Stage A (day-of-week fill filters on the baseline 28-coin trades; a trade
is removed when its fill time `opened_ts` is on the excluded weekday or
hour; the yearly rule is rebuilt on the filtered trades):

- `skip_sat_fill` (no Saturday fills), `skip_sun_fill` (no Sunday fills),
  `skip_weekend_fill` (no Saturday or Sunday fills), `skip_sun_us_fill` (no
  Sunday 16:00 or 20:00 UTC fills), `skip_weekend_short_fill` (no weekend
  short fills), `skip_weekend_long_fill` (no weekend long fills).

Stage B (new strategy and risk variants on the 8 coins that ever pass the
rule, BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; then the baseline portfolio
replay; a passing variant is re-run on all 28 coins and on the 40-coin pool
before it can ship):

- `pyramid_075` (one add, 0.75 of the position), `pyramid_100` (one add,
  1.0), `trail_425` (trailing 4.25 ATR), `stop_25_trail_45_adx_22` (stop
  2.5, trailing 4.5, ADX 22), `stop_25_trail_45_filter_220` (stop 2.5,
  trailing 4.5, 220-bar filter), `stop_25_trail_45_channel_28` (stop 2.5,
  trailing 4.5, channel 28), `reentry_1_stop_25_skip_weekend` (stop 2.5,
  one re-entry in 3 bars, no weekend fills).

Stage C (combinations, fixed before the runs):

- Weekend filter with the near-misses (cached 0.3.7 single-symbol trades,
  8 active coins): `stop_25_trail_45_skip_weekend`,
  `stop_25_trail_5_skip_weekend`, `stop_25_adx_22_skip_weekend`,
  `trail_5_skip_weekend`, `stop_25_skip_weekend`, `adx_20_skip_weekend`,
  `filter_150_skip_weekend`.
- Volatility target with the 0.3.7 de-risk overlay (baseline 28-coin
  trades): `vol_065_derisk_btc_15_05`, `vol_070_derisk_btc_15_05`,
  `vol_065_derisk_btc_20_05`, `vol_070_derisk_btc_20_05`.
- Weekend filter with the 0.3.7 de-risk overlay (baseline 28-coin trades):
  `skip_weekend_fill_derisk_btc_15_05`.
- Regime risk scaling (baseline 28-coin trades; risk budget x1.25 while
  Bitcoin is above its 200-day simple moving average and x0.75 below, or
  x1.5 and x0.5): `regime_risk_125_075`, `regime_risk_150_050`.

## Bars (same as rounds 0.3.0, 0.3.1, 0.3.4, 0.3.5, 0.3.6 and 0.3.7)

A variant passes only when all of these hold:

- 7-year CAGR above 53.23%.
- Closed drawdown at most 16.91% and marked drawdown at most 17.24%.
- No losing year.
- At least 300 trades.
- Without the best trade: net above 363,688.05, same drawdowns, no losing
  year.
- 2024-2026 fresh start: net above 66,788.90, closed drawdown at most
  16.91%, marked drawdown at most 27.21%, no losing year.
- The real engine matches the replay within 5% (or the difference is
  explained).

## What ships

Nothing changes unless a variant passes every bar: the strategy, the
profile, the 2027 coin list and the forward test stay as they are. The
round adds the research note, this pre-registration, the strategy note,
the report JSON and the script. If a day filter passes, the engine gets
`excluded_entry_weekdays` (UTC weekday of the fill bar) and the profile
moves to the new params, because the engine check must match the replay
within 5%. If a volatility target with the de-risk overlay or a regime risk
scaling variant passes, the engine does not implement that mechanism yet,
so the round reports it as research only and does not ship it.
