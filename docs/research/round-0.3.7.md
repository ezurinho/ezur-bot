# Round 0.3.7: market drawdown-state de-risk overlay and near-miss refinements

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about the new ideas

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

## What was tested

- Pre-registration: `docs/research/round-0.3.7-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.7-strategy.md`.
- Raw report: `docs/research/round-0.3.7-report.json`.
- Script: `tools/run_307_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Stage A: 16 near-miss refinements on the 8 coins that ever pass the rule
  (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): stop 2.75 ATR, trailing 4.5
  ATR, ADX 22, channel 28 and 32, trend filter 180 and 220, pyramid add
  fraction 0.25 and 0.35, pyramid at 1.5R and 2.0R, two pyramid adds at
  0.25, re-entry with stop 2.5, stop 2.5 with trailing 4.5 and 5, stop 2.5
  with ADX 22.
- Stage B: 12 market drawdown-state de-risk overlays on the baseline
  28-coin trades: BTC index at 10, 15, 20 and 25% off the 365-day peak
  with x0.5, 15% with x0.25 and x0.0, 20% with x0.25; equal-weight basket
  of the 8 active coins at 15% and 20% with x0.5; equal-weight basket of
  BTC, ETH, SOL and XRP at 15% with x0.5; BTC 15% with a 180-day peak and
  with the peak since 2020-01-01.
- Stage C: 24 pre-registered overlay combinations with the closest 0.3.5
  and 0.3.6 variants (stop 2.5 ATR, trailing 5 ATR, ADX 20, 150-bar
  filter, volatility target 0.60, two pyramid adds, re-entry after a stop).
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- **No strategy change.** No variant passed the pre-registered bars, so the
  strategy, the profile, `data/okx/walk_forward.json` and the 2027 coin list
  stay as they are. The real profile stays in manual mode with the tested
  values and the hidden engine keeps running the paper forward test. Paper
  only, no real money until the forward test passes.
- **Research numbers.** 16 near-miss refinements on the 8 active coins, 12
  market drawdown-state de-risk overlays on the baseline 28-coin trades and
  24 pre-registered overlay combinations; none passed. Closest: channel 28
  reached 53.44% a year with closed drawdown 16.29% and marked drawdown
  17.45% (the bar is 17.24%, missed by 0.21 points); stop 2.75 ATR reached
  54.22% with closed drawdown 17.12% (the bar is 16.91%); ADX 22 reached
  55.32% with closed drawdown 17.29%; 220-bar filter reached 56.33% with
  closed drawdown 18.00%; stop 2.5 ATR with trailing 4.5 reached 70.63% with
  closed drawdown 19.15%; trailing 4.5 reached 60.95% with closed drawdown
  20.96% and a losing 2022; re-entry with stop 2.5 reached 57.73% with
  closed drawdown 19.41%; stop 2.5 with ADX 22 reached 61.48% with closed
  drawdown 19.63%; stop 2.5 with trailing 5 reached 66.73% with closed
  drawdown 20.52% and a losing 2022. Lighter pyramid adds: 0.25 of the
  position 45.91%, 0.35 48.54%, add at 1.5R 49.06%, add at 2.0R 49.32%, two
  adds at 0.25 50.13%. Channel 32 50.90%, 180-bar filter 51.87%. Market
  de-risk overlay on the baseline: BTC 15% off the 365-day peak at x0.5
  43.06% with closed drawdown 13.09% and marked drawdown 17.01%; 10% 38.36%,
  20% 43.04%, 25% 43.54%, 15% at x0.25 37.17%, 15% at x0.0 30.61%, 20% at
  x0.25 37.15%; equal-weight basket of the 8 active coins 15% 29.78%, 20%
  33.65%; core basket 15% 34.08%; 180-day peak 43.48%; all-history peak
  37.48%. Overlay combinations: stop 2.5 ATR 46.14%, trailing 5 ATR 52.13%
  with a losing 2022, ADX 20 44.50%, 150-bar filter 45.09%, volatility
  target 0.60 50.85% with closed drawdown 16.11% and marked drawdown 16.38%,
  two pyramid adds 52.85% with closed drawdown 14.85% and marked drawdown
  26.07%, re-entry 42.40%. The overlay cut the closed drawdown to 13.09% but
  also cut the return by about 10 points a year: it reduced 515 of the 998
  entries. Real engine against the replay: 2024-2026 replay 63,274.82 / 444
  trades against the engine 63,442.14 / 441 trades (net 0.26%, trades 0.68%,
  accepted); 2026 only replay 17,694.86 / 142 trades against the engine
  19,648.35 / 142 trades (net 11.04%, trades 0.00%, accepted, explained by
  the live signal path). Monte Carlo (2,000 draws of one year, baseline):
  median +50.93% (p5 +2.74%, p95 +201.05%), median max drawdown 7.59% (p95
  13.97%), 3.8% chance of a losing year, 0% ruin.
- **UI: next breakout line on the Simple home (`frontend/src/channelWatch.ts`,
  `frontend/src/pages/SimpleDashboard.tsx`).** The hero now says in plain
  words what the next candle needs to do: "Next 4 hour candle: a close above
  49,974.90 opens a long; a close below 44,464.20 opens a short. Price
  49,208.80 is 1.6% below the top edge and 9.6% above the bottom edge." It
  reads the channel range from the strategy's own channel phase and the live
  price; without a range or a price it shows nothing.
- **Bug fix: the Simple home no longer calls a 4h candle stale after 15
  minutes (`frontend/src/utils.ts`, `SimpleDashboard.tsx`, `TopBar.tsx`,
  `Chart.tsx`, `useEngineNotices.ts`).** `marketFreshness` used fixed 150 s
  and 15 min limits, so a healthy 4h feed showed "waiting for the market"
  and "last candle was 31 min" for most of every candle. It now uses the
  engine's own limits for the strategy timeframe (a 4h candle stays live
  until 3 minutes after the next close and stale 15 minutes later), and the
  hero shows "Operating" and the next breakout line while the candle is
  still open.
- **Bug fix: startup backfill stale rejections stay out of the 24 h
  rejection book (`server/engine.py`).** A stale-data rejection from the
  startup backfill still counts in the run totals and blocks the entry, but
  it no longer enters the 24 h rejection ledger or the recent list, so the
  panel does not report an old backfill step as a live feed problem.
- **Research lab card (`server/research_lab.py`, `frontend/src/research.ts`,
  `types.ts`).** The summary now carries the `overlay` family (12 market
  de-risk overlays) next to the refinements and the combinations, so the
  Auto Trading card reads "Tested 52 ideas: 16 near-miss refinements, 12
  market de-risk overlays and 24 combinations. None passed every bar, so the
  rules stay the same."
- **Limits.** The 7-year window is in-sample research, not a promise. The
  overlay scales new entries only; the paper scales the whole book's gross
  exposure continuously, so this test is a lighter version of the same rule.
  The overlay uses BTC or an equal-weight basket as the market index; the
  paper uses the equal-weight average of seven crypto majors. The forward
  test stays the gate.
