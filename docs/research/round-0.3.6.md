# Round 0.3.6: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R

Paper research only. No account, no key, no order. The forward test and the
gate (40 paper trades, profit factor above 1.335) stay as they are; no real
money.

## What the web says about the new ideas

- **Funding crowding filter.** Koryu Research (15 July 2026,
  koryu.io/research/what-survived-the-gate) ran a dozen ideas through a
  fixed out-of-sample judge on a trend-gated momentum book of crypto
  majors. Exactly one survived: skip the momentum leaders whose perpetual
  funding is the most extremely crowded on the long side. Funding alone
  predicts nothing directional; the coins carrying the most crowded long
  leverage are the ones that, when they fall, fall in a liquidation
  cascade. With the filter the ordinary return barely moved, the kurtosis
  of daily returns dropped roughly fivefold and the worst drawdowns
  shrank; every crowding threshold they tried improved the book. The round
  tests a percentile version (drop a long when the funding rate at entry is
  at or above the 90th, 95th or 99th percentile of its trailing 90-day
  distribution; drop a short when it is at or below the mirror percentile)
  and an absolute version (drop a long above 3.8 or 5.0 bps per 8h, where
  1 bp is the normal 0.01% rate).
- **Funding tilt.** AlphaPilot's ETH trend-following playbook
  (alphapilot.tech/playbooks/eth-trend-following-with-a-funding-rate-tilt-107-backtest-96b31d,
  November 2023 to November 2026, daily bars, +111% with a 1.22 Sharpe)
  sizes the position by a trend score, a volatility target, a volatility
  spike cut and a funding tilt: longs keep full size while funding is
  normal or lower and shrink to 30% of full size at about 3.8 times the
  normal rate; shorts take half size when funding is zero or negative and
  grow to 1.2 times normal when funding is high. The round tests the tilt
  as a risk-budget multiplier on the baseline trades.
- **Donchian channel ensemble.** Concretum's "Catching Crypto Trends"
  (Zarattini, Pagani, Barbon, Swiss Finance Institute N°25-80, April 2025)
  aggregates several Donchian channel trend models with different lookback
  periods into one signal and sizes by volatility; on a rotational
  portfolio of the top 20 most liquid coins it reports a Sharpe above 1.5
  and a 10.8% annualized alpha versus Bitcoin. An Enigma in Economics
  study (2026, enigma.or.id/index.php/economy/article/view/133) runs a
  parsimonious ensemble of eight canonical trend and time-series momentum
  signals with inverse-volatility targeting (50%, capped at 2x) net of 15
  bps per side: Sharpe 1.57 against 1.21 for buy-and-hold and a maximum
  drawdown of -44% against -86%; in the untouched 2022-2026 test it beat
  buy-and-hold on return (+15.7% versus +7.7%) and drawdown (-38% versus
  -67%). The round adds a `channel_ensemble` plugin: several channel
  lengths vote (+1 when the close breaks the high, -1 when it breaks the
  low), the trade opens when the votes reach `min_votes` and the close is
  on the same side of the 200-bar trend filter, with the same 3 ATR stop,
  4 ATR trailing stop and ADX 25 filter as the shipped strategy.
- **ATR compression, volume and body quality.** A 2026 breakout playbook
  (tradeos.xyz/bitcoin-gold-atr-breakout-ai-strategy-2026) filters
  Donchian breakouts by volatility compression (ATR(14) below 0.8 times
  its 50-bar average), volume above 1.5 times its 20-bar average, a close
  in the top or bottom 30% of the bar range, and an expanding ATR; it
  takes a partial at +1.5R and trails the rest by 1.5 ATR. The round adds
  `atr_ratio_max` and `body_min` to channel_trend and tests compression
  0.8 and 0.9, body 0.7, volume 1.2 and 1.5 times, a rising trend-filter
  slope over 10 and 20 bars, a 100 and 200-day trend filter, 30 and 60-day
  momentum filters, and partial exits at 1.0R and 1.5R.
- **Multi-timeframe trend.** Quantpedia's "How to Design a Simple
  Multi-Timeframe Trend Strategy on Bitcoin" (13 November 2025) builds a
  long-only MACD model with a higher-timeframe trend filter and reports
  that the higher-timeframe filter improves selectivity. The round tests
  the 4h channel breakout with a 100-day and a 200-day trend filter
  (`filter_days`), which is the same idea on the shipped strategy.
- **Risk management.** The round tests re-entry after a stop (1 attempt),
  break-even at 0.5R and 1.5R, trailing by R after 1R (gap 0.5R), two
  pyramid adds, a 100-bar time stop, and tighter and looser absolute
  funding filters (0, 1 and 2 bps per 8h). A February 2026 SSRN paper on
  risk-managed time-series momentum in crypto majors
  (doi.org/10.2139/ssrn.7115459) reports that a cash-dial volatility
  overlay cut return and Calmar and that levered fractional Kelly bought
  higher return at -51% to -61% maximum drawdown; the round does not test
  Kelly sizing because that drawdown fails the bars.

## What was tested

- Pre-registration: `docs/research/round-0.3.6-preregistration.md`.
- Strategy note with every number: `docs/research/round-0.3.6-strategy.md`.
- Raw report: `docs/research/round-0.3.6-report.json`.
- Script: `tools/run_306_research.py`.
- Window 2020-01-01 to 2026-12-01; the sealed holdout 2026-12-01 to
  2027-05-31 is never opened. Start 25,000 USDT, 5 bps taker per side, one
  tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL and
  XRP.
- Stage A: 22 channel_trend variants on the 8 coins that ever pass the rule
  (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): 11 signal-quality filters
  (volume 1.2 and 1.5 times, trend-filter slope 10 and 20 bars, 100 and
  200-day trend filter, 30 and 60-day momentum, ATR compression 0.8 and
  0.9, body quality 0.7), 8 risk-management variants (partial exit at 1.0R
  and 1.5R, re-entry after a stop, break-even at 0.5R and 1.5R, trail by R
  after 1R, two pyramid adds, 100-bar time stop) and 3 absolute funding
  filters (0, 1 and 2 bps per 8h).
- Stage B: 6 Donchian channel ensemble variants (channels 20/40/80/160,
  20/40/80 or 10/20/40/80/160; 2, 3 or 4 votes).
- Stage C: 8 funding crowding filters on the baseline 28-coin trades (long
  tail at the 90th, 95th and 99th percentile over 90 days, both sides at
  90 and 95, long 95th over 180 days, long above 3.8 and 5.0 bps per 8h).
- Stage D: 14 pre-registered combinations of the new ideas with the
  baseline and with the closest 0.3.5 variants (trailing 5 ATR, stop 2.5
  ATR, ADX 20, volatility target 0.60, 40-coin pool with positive 60-day
  momentum).
- Any variant that passes the 8-coin screen is re-run on all 28 base coins
  and on the 40-coin pool before it can ship; the real engine checks the
  final choice on 2024-2026 and 2026 only.

## What shipped

- **No strategy change.** No variant passed the pre-registered bars, so the
  strategy, the profile, `data/okx/walk_forward.json` and the 2027 coin list
  stay as they are. The real profile stays in manual mode with the tested
  values and the hidden engine keeps running the paper forward test. Paper
  only, no real money until the forward test passes.
- **Paper test check.** The 17 closed paper trades (profit factor 0.58, net
  -352.83, win rate 23.5%, all BTC, 14-22 December) were made by the old
  reference strategy before the profile moved to the validated channel_trend
  on 24 December at 02:20 UTC. The paper test starts 2026-12-23; no trade has
  closed since then, which is normal: the backtest averages about 2.7 trades
  a week across the portfolio, the channel is 44,464.20-49,911.90, the last
  price is 48,365 and the trigger is pending ("no breakout"). The Simple home
  now says in plain words when the recent closes are from before the paper
  test started ("N closes are from before the paper test started
  (2026-12-23). The test counts only closes after that date.").
- **Bug fix: validation config promotion.** `config/okx-validation.json` had a
  stale promotion block (required true, mode block, evidence for the old
  reference strategy) that would have blocked the validated profile. It now
  matches the live profile: required false, mode reduce, size factor 0.25,
  evidence `data/research/promotion/profile-15m-2026-11-24.json`, cycle
  `data/research/cycles/CYCLE-BOT-15M.json`, require holdout true.
- **Bug fix: auto-update crash (`server/update.py`).** A new exe started by
  the auto-update inherited PyInstaller's private environment
  (`_PYI_APPLICATION_HOME_DIR`, `_PYI_ARCHIVE_FILE`,
  `_PYI_PARENT_PROCESS_LEVEL`, `_PYI_SPLASH_IPC`), so it reused the old
  temporary folder instead of unpacking itself; when the old process exited
  and deleted that folder, the new build died with `No module named
  '_sqlite3'` (seen on the 0.3.5 update at 23:19 UTC, and the rollback hit
  the same bug). `_launch_command` now strips those keys from the child
  environment, so the new exe and the rollback watchdog always unpack their
  own copy.
- **New research strategy plugin `channel_ensemble`**
  (`server/strategy/channel_ensemble.py`, `server/strategy/registry.py`):
  several Donchian channel lengths vote (+1 when the close breaks the high,
  -1 when it breaks the low); the trade opens when the votes reach
  `min_votes` and the close is on the same side of the 200-bar trend filter,
  with the same ADX 25 filter, 3 ATR stop and 4 ATR trailing stop as the
  shipped strategy. It is in the registry for research and backtests; the
  profile stays on `channel_trend`.
- **New optional filters in `channel_trend`** (`server/strategy/channel_trend.py`,
  `server/strategy/indicators.py`): `atr_ratio_max` (skip a breakout when
  ATR(14) is above this multiple of its 50-bar average; 0 is off) and
  `body_min` (the close must sit in the top or bottom share of the bar
  range; 0 is off). Both are off by default, so the shipped profile is
  unchanged. `server/portfolio.py` replay gained an optional `size_at` hook
  for the funding tilt sizing.
- **Research numbers.** 22 strategy and risk variants on the 8 active coins,
  6 channel ensemble variants, 8 funding crowding filters on the baseline
  28-coin trades and 14 pre-registered combinations; none passed. Closest:
  two pyramid adds 65.53% CAGR with closed drawdown 17.69% (deeper than
  16.91%), re-entry after a stop 52.53%, channel ensemble 2 of 4 votes
  50.00% with closed drawdown 14.01% and marked drawdown 17.23%, absolute
  funding filter 5.0 bps 51.82%, volatility target 0.60 with the crowding
  filter 55.19% with closed drawdown 19.91%, stop 2.5 ATR with the crowding
  filter 52.73% with closed drawdown 17.80%. Crowding filters: long 90th
  percentile 37.00%, long 95th 47.76%, long 99th 46.81%, both sides 90th
  37.15%, both sides 95th 48.77%, long 95th over 180 days 44.06%, long above
  3.8 bps 51.77%, long above 5.0 bps 51.82%. Funding tilt 49.75%. ATR
  compression 0.8 2.24% and 0.9 13.20%; body 0.7 43.02%; volume 1.2x 49.62%
  and 1.5x 46.83%; slope 10 bars 35.77% and 20 bars 33.13%; 100-day filter
  34.13% and 200-day filter 34.82%; momentum 30 days 40.70% and 60 days
  46.05%; partial exits 1.0R 17.51% and 1.5R 14.46%; break-even 0.5R 40.75%
  and 1.5R 49.78%; trail by R 15.91%; 100-bar time stop 49.44%; absolute
  funding filters 0 bps 51.66%, 1 bp 45.72%, 2 bps 49.03%. Real engine
  against the replay: 2024-2026 replay 63,274.82 / 444 trades against the
  engine 63,442.14 / 441 trades (net 0.26%, trades 0.68%, accepted); 2026
  only replay 17,694.86 / 142 trades against the engine 19,648.35 / 142
  trades (net 11.04%, trades 0.00%, accepted, explained by the live signal
  path). Monte Carlo (2,000 draws of one year, baseline): median +50.93%
  (p5 +2.74%, p95 +201.05%), median max drawdown 7.59% (p95 13.97%), 3.8%
  chance of a losing year, 0% ruin.
- **Limits.** The 7-year window is in-sample research, not a promise. The
  funding crowding filter and the funding tilt were tested in the replay
  only; the engine does not implement them yet. The channel ensemble plugin
  is in the registry for research and backtests; the profile stays on
  `channel_trend`. The forward test stays the gate.
