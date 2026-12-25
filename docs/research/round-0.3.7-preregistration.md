# Round 0.3.7 pre-registration: market drawdown-state de-risk overlay and near-miss refinements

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

- **Market drawdown-state de-risk overlay.** Howden and Andreev,
  "Risk-Managed Time-Series Momentum in Crypto Majors: Crash-State
  De-Risking and Drawdown Control" (SSRN 7115459, January 2026 preprint;
  the SSRN page was revised on 23 December 2026 and is now titled
  "Exposure and Timing in Crypto Trend Following"). The earlier version
  studies a fixed 30-day long/cash time-series momentum sleeve on seven
  crypto majors (BTC, ETH, BNB, XRP, ADA, SOL, DOGE): hold each coin while
  its trailing 30-day log return is positive, otherwise cash; then scale
  the whole book's gross exposure down (x0.5) when the aggregate crypto
  market is more than 15% off its trailing peak. Out-of-sample walk-forward
  with the lookback fixed at 30 days: net-of-25bps Sharpe 1.41 against 0.70
  for buy-and-hold, maximum drawdown cut roughly in half (-44.6% against
  -84.4%); the overlay further cut maximum drawdown to about -28% and
  lifted Calmar from about 1.56 to 1.98 while Sharpe stayed near 1.53. The
  effect survives a frozen long-history universe and a 50 bps round-trip
  cost. The authors are explicit: this is a drawdown-control result, not
  alpha; volatility targeting and Kelly sizing were tested and settled
  null; the 30-day lookback is a sharp-parameter fragility; absolute
  returns are survivorship-inflated; the forward Harvey-Liu-Zhu t > 3 bar
  is not cleared yet. The revised version measures where the trend rule's
  protection comes from: mostly lower average exposure; timing raised the
  Sharpe ratio by 0.58; the 30-day lookback was selected on the data (the
  mean gain over other lookbacks is 0.25); from 2 June to 21 December 2026
  the rule returned 11% while a constant position lost 9%, with a
  confidence interval that includes zero. The companion paper "Anatomy of
  a Trend Sleeve's Drawdown" (SSRN 7718839) reports the same overlay:
  halve gross exposure when the aggregate market stands beyond -15% from
  its trailing peak; on the full lineage window that takes maximum
  drawdown from -65.1% to -51.8% at a cost of 44 percentage points of
  compound annual growth (183.7% to 139.4%), leaving the Calmar ratio
  roughly unchanged. The round tests the overlay on our own sleeve: when
  the market index is more than X% below its trailing peak, new entries
  take factor x size (0.5, 0.25 or 0.0); thresholds 10, 15, 20 and 25%;
  peak window 365 days (default), 180 days or all history; the index is
  BTC alone or an equal-weight basket of the 8 active coins (and of the 4
  core coins). Open trades keep their size; the factor applies at entry,
  which is what the engine can do.
- **Near-miss refinements.** The 0.3.5 and 0.3.6 rounds found variants that
  beat the return bar and missed a drawdown bar by a little: stop 2.5 ATR
  (57.78% CAGR, closed drawdown 17.44%, marked 19.19%), trailing 5 ATR
  (60.44%, 16.43% closed, 19.83% marked, losing 2022), ADX 20 (56.92%,
  18.55% / 18.86%), 150-bar trend filter (54.67%, 19.61% / 19.83%),
  volatility target 0.60 (60.43%, 20.85% / 21.03%), two pyramid adds
  (65.53%, 17.69% / 26.66%), re-entry after a stop (52.53%, 16.79% /
  17.68%). The round tests small steps between the baseline and those
  near-misses: stop 2.75 ATR, trailing 4.5 ATR, ADX 22, channel 28 and 32,
  trend filter 180 and 220, pyramid add fraction 0.25 and 0.35, pyramid at
  1.5R and 2.0R, two pyramid adds at 0.25, re-entry with stop 2.5, stop 2.5
  with trailing 4.5 and 5, stop 2.5 with ADX 22. WaypointQuant
  (waypointquant.com/research/insights/scaling-into-a-winning-position)
  ran 42 pyramiding schemes at three to five contracts against plain
  constant sizing at matched risk and constant size won every one; the
  round tests lighter and later pyramid adds to see if the return boost
  stays with less drawdown.
- **Overlay with the near-misses.** The overlay is built to cut drawdowns;
  the main hypothesis is the overlay on top of the near-misses (stop 2.5,
  trailing 5, ADX 20, filter 150, volatility target 0.60, two pyramid
  adds, re-entry).

## Hypotheses

Stage A (near-miss refinements: single-symbol backtests on the 8 coins
that ever pass the rule, BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR; then
the baseline portfolio replay; a passing variant is re-run on all 28 coins
and on the 40-coin pool before it can ship):

- `stop_275` (stop 2.75 ATR), `trail_45` (trailing 4.5 ATR), `adx_22`
  (ADX above 22), `channel_28` (channel 28), `channel_32` (channel 32),
  `filter_180` (180-bar trend filter), `filter_220` (220-bar trend
  filter), `pyramid_025` (one add, 0.25 of the position), `pyramid_035`
  (one add, 0.35), `pyramid_at_15` (add at 1.5R), `pyramid_at_20` (add at
  2.0R), `pyramid_2x025` (two adds, 0.25 each), `reentry_1_stop_25`
  (re-entry with stop 2.5), `stop_25_trail_45` (stop 2.5, trailing 4.5),
  `stop_25_trail_5` (stop 2.5, trailing 5), `stop_25_adx_22` (stop 2.5,
  ADX 22).

Stage B (market drawdown-state de-risk overlay on the baseline 28-coin
trades; the factor scales the risk budget of new entries when the market
index is more than X% below its trailing peak):

- BTC index, 365-day peak window: `derisk_btc_15_05` (15%, x0.5),
  `derisk_btc_10_05` (10%, x0.5), `derisk_btc_20_05` (20%, x0.5),
  `derisk_btc_25_05` (25%, x0.5), `derisk_btc_15_025` (15%, x0.25),
  `derisk_btc_15_00` (15%, x0.0), `derisk_btc_20_025` (20%, x0.25).
- Other indexes: `derisk_basket_15_05` (equal-weight basket of the 8
  active coins, 15%, x0.5), `derisk_basket_20_05` (20%, x0.5),
  `derisk_core_15_05` (equal-weight basket of BTC, ETH, SOL and XRP, 15%,
  x0.5).
- Other peak windows: `derisk_btc_15_05_180d` (180-day peak),
  `derisk_btc_15_05_ath` (peak since 2020-01-01).

Stage C (overlay combinations, fixed before the runs):

- Stop 2.5 ATR: `stop_25_derisk_btc_15_05`, `stop_25_derisk_btc_20_05`,
  `stop_25_derisk_btc_15_025`, `stop_25_derisk_basket_15_05`.
- Trailing 5 ATR: `trail_5_derisk_btc_15_05`, `trail_5_derisk_btc_20_05`,
  `trail_5_derisk_btc_15_025`, `trail_5_derisk_basket_15_05`.
- ADX 20: `adx_20_derisk_btc_15_05`, `adx_20_derisk_btc_20_05`,
  `adx_20_derisk_btc_15_025`.
- 150-bar filter: `filter_150_derisk_btc_15_05`,
  `filter_150_derisk_btc_20_05`.
- Volatility target 0.60: `vol_target_060_derisk_btc_15_05`,
  `vol_target_060_derisk_btc_20_05`,
  `vol_target_060_derisk_btc_15_025`,
  `vol_target_060_derisk_basket_15_05`.
- Two pyramid adds: `pyramid_2_derisk_btc_15_05`,
  `pyramid_2_derisk_btc_20_05`, `pyramid_2_derisk_btc_15_025`,
  `pyramid_2_derisk_basket_15_05`.
- Re-entry after a stop: `reentry_1_derisk_btc_15_05`,
  `reentry_1_derisk_btc_20_05`, `reentry_1_derisk_btc_15_025`.

## Bars (same as rounds 0.3.0, 0.3.1, 0.3.4, 0.3.5 and 0.3.6)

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
the report JSON and the script. If an overlay variant passes, the engine
gets the overlay before it can ship, because the engine check must match
the replay within 5%.
