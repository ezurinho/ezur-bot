# Round 0.3.8: day-of-week entry filters, near-miss refinements and return ideas

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about the new ideas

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

## What was tested

- Pre-registration: `docs/research/round-0.3.8-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.8-strategy.md`.
- Raw report: `docs/research/round-0.3.8-report.json`.
- Script: `tools/run_308_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Stage A: 6 day-of-week fill filters on the baseline 28-coin trades: no
  Saturday fills, no Sunday fills, no weekend fills, no Sunday 16:00 and
  20:00 UTC fills, no weekend short fills, no weekend long fills. The
  yearly rule is rebuilt on the filtered trades.
- Stage B: 7 near-miss refinements on the 8 coins that ever pass the rule
  (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): pyramid add fraction 0.75 and
  1.0, trailing 4.25 ATR, stop 2.5 + trailing 4.5 with ADX 22, filter 220
  or channel 28, re-entry with stop 2.5 and no weekend fills.
- Stage C: 14 pre-registered combinations: weekend filter with the closest
  0.3.7 near-misses (stop 2.5 + trailing 4.5, stop 2.5 + trailing 5, stop
  2.5 + ADX 22, trailing 5, stop 2.5, ADX 20, filter 150); volatility
  target 0.65 and 0.70 with the 0.3.7 de-risk overlay (BTC 15% and 20% off
  the 365-day peak at x0.5); weekend filter with the overlay; regime risk
  scaling (1.25x above and 0.75x below the BTC 200-day SMA; 1.5x and 0.5x).
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- **New rule: no new entries that fill on Sunday (UTC).** The round tested
  6 day-of-week entry filters, 7 near-miss refinements and 14 combinations;
  two variants passed the replay bars: `skip_sun_fill` (no Sunday fills,
  engine supported) and regime risk scaling 1.25x above and 0.75x below
  the BTC 200-day SMA (research only, the engine does not implement it
  yet). `skip_sun_fill` ships. The engine gets a new
  `excluded_entry_weekdays` parameter (UTC
  weekday of the fill bar, 0=Monday .. 6=Sunday); the profile sets it to
  `[6]`. The strategy, the coin list and the 2027 list stay the same
  otherwise.
- **Numbers.** 7 years: 922 trades (down from 998), profit factor 2.23, net
  483,584.25 (up from 470,941.61), 7-year CAGR 53.79% (up from 53.23%),
  closed drawdown 14.97% (down from 16.91%), marked drawdown 15.74% (down
  from 17.24%), no losing year. Without the best trade: net 373,596.56,
  CAGR 48.52%, same drawdowns, no losing year. 2024-2026 fresh start: 475
  trades, net 73,235.50 (up from 66,788.90), closed drawdown 14.97%, marked
  drawdown 26.21% (down from 27.21%), no losing year. The filter removed 484
  single-symbol trades whose fill time was on Sunday; the yearly rule was
  rebuilt on the filtered trades.
- **Real engine check.** 2026 only: replay 21,105.46 / 135 trades against
  the engine 20,889.85 / 137 trades (net 1.02%, trades 1.48%, accepted).
  2024-2026: replay 74,182.58 / 419 trades against the engine 66,308.63 /
  430 trades (net 10.61%, trades 2.63%, accepted, explained by the live
  signal path).
- **Monte Carlo (2,000 draws of one year, chosen):** median +52.29% (p5
  +2.43%, p95 +196.74%), median max drawdown 7.27% (p95 13.23%), 3.4%
  chance of a losing year, 0% ruin.
- **What did not pass.** Day filters: no Saturday fills 44.35% CAGR with
  18.57% / 18.17% drawdown; no weekend fills 46.07% with 12.61% / 13.15%;
  no Sunday 16:00 and 20:00 UTC fills 48.33% with 19.70% / 19.82%; no
  weekend shorts 50.09% with 17.30% / 17.41%; no weekend longs 47.40% with
  15.65% / 15.89%. Near-miss refinements: pyramid add fraction 0.75 60.88%
  with 17.15% / 19.92% (closed drawdown 17.15% over the 16.91% bar); 1.0
  67.45% with 18.06% / 21.40%; trailing 4.25 52.42% with 17.04% / 18.18%;
  stop 2.5 + trailing 4.5 + ADX 22 78.29% with 20.48% / 20.43%; + filter
  220 73.32% with 18.90% / 19.79%; + channel 28 74.27% with 20.47% /
  20.79%; re-entry with stop 2.5 and no weekend fills 52.75% with 18.72% /
  19.01%. Combinations: stop 2.5 + trailing 4.5 with no weekend fills
  69.55% with 16.18% / 16.12% (fresh marked drawdown 36.47% over 27.21%);
  stop 2.5 + trailing 5 with no weekend fills 66.29% with 15.44% / 17.69%
  (marked drawdown 17.69% over 17.24%); stop 2.5 + ADX 22 with no weekend
  fills 55.66% with 19.44% / 19.83%; trailing 5 with no weekend fills 57.96%
  with 14.04% / 15.90% (without the best trade the net is 280,067.68, under
  363,688.05); stop 2.5 with no weekend fills 55.06% with 15.48% / 16.14%
  (fresh marked drawdown 34.18%); ADX 20 with no weekend fills 51.39% with
  14.95% / 15.68%; 150-bar filter with no weekend fills 51.06% with 16.14%
  / 16.28%; volatility target 0.65 with the de-risk overlay 53.83% with
  17.35% / 17.58% (closed drawdown 17.35% over 16.91%); 0.70 with the
  overlay 56.02% with 18.44% / 18.66%; no weekend fills with the overlay
  36.50% with 11.78% / 13.43%; regime risk scaling 1.25x above and 0.75x
  below the BTC 200-day SMA 58.21% with 16.80% / 17.24% (passed every
  replay bar on 28 and 40 coins, but the engine does not implement regime
  risk scaling yet, so it is research only); 1.5x and 0.5x 57.11% with
  19.96% / 19.29%.
- **40-coin check.** `skip_sun_fill` on the 40-coin pool: 454,938.77 net,
  52.52% CAGR with 13.97% / 15.74% drawdown, no losing year; it beats the
  40-coin baseline (50.62% CAGR) but not the 28-coin baseline bar (53.23%),
  so the rule ships on the 28-coin baseline universe only.
- **UI and reliability.** The research card now carries the `day` family (6
  day-of-week entry filters) next to the refinements and the combinations,
  so it reads "Tested 27 ideas: 6 day-of-week entry filters, 7 near-miss
  refinements and 14 combinations. 2 passed every bar; skip_sun_fill
  ships." The strategy block in the snapshot carries
  `excluded_entry_weekdays`, and the Simple home's channel watch line adds
  "No new entries on Sunday." when the next fill falls on Sunday. The paper
  test hint now shows how long the test has been running ("Started
  2026-12-23 (2 days ago) · 40 trades to go · Paper money only. No real
  order is placed."). The engine's `excluded_entry_weekdays` is checked on
  the fill bar (the next bar open), with tests for the Sunday block and the
  default off.
- **Limits.** The 7-year window is in-sample research, not a promise. The
  weekend effect is not stable across years: Sunday fills made money in
  2020 and lost money in 2021-2026 (most in 2024 and 2026); the rule cuts
  the drawdown and adds a little return over the full window. The forward
  test stays the gate: 40 closed paper trades with a profit factor above
  1.335. Paper only, no real money until the forward test passes.

## Limits

- The 7-year window is in-sample research, not a promise. The forward test
  stays the gate: 40 closed paper trades with a profit factor above 1.335.
- The day-of-week filter removes trades by the fill time; the engine checks
  the UTC weekday of the fill bar (`excluded_entry_weekdays`). The hour and
  side filters are research only: the engine has no hour or side entry
  filter.
- The market de-risk overlay scales new entries only; the regime risk
  scaling multiplies the risk budget above and below the BTC 200-day moving
  average. The engine does not implement either mechanism yet, so a passing
  overlay or regime variant is research only.
- The weekend effect is not stable across years: Sunday fills made money in
  2020 and lost money in 2021-2026 (most in 2024 and 2026). The strategy
  note shows the year by year numbers.
- The sealed holdout from 2026-12-01 is still untouched.
