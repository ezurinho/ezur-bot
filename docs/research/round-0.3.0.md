# Round 0.3.0: more coins, another timeframe, funding and momentum, and the research lab card

Paper research only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

## What the web says about earning more

- **More coins.** Man Group (man.com/insights/in-crypto-we-trend) finds the
  diversification benefit of a crypto trend portfolio peaks around 10 to 15
  coins and liquidity falls sharply after the top 15; Zarattini et al.
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907) use the top 20 most
  liquid coins. The current universe has 28 coins; 12 more liquid OKX coins
  are added to the pool: PEPE, WIF, TIA, SEI, INJ, WLD, JUP, PYTH, ENA, STX,
  RENDER and ORDI.
- **Another timeframe.** Daily is the base case for most swing traders and
  4h the swing standard
  (nifmacademy.com/blog/post/550/crypto-trading/best-crypto-trading-time-frames-ranked-scalping-to-swing,
  dailypriceaction.com/blog/4-hour-or-daily-time-frame); one test found every
  rule did worse on 1h bars than on 4h or daily
  (alphaprove.com/blog/best-timeframe-crypto-day-trading). The same rules are
  tested on 1-day, 12-hour and 8-hour bars resampled from the 4h files.
- **Funding.** Positive funding means longs pay shorts and shows crowded
  longs; sustained extreme funding often comes before sharp reversals
  (metamask.com/news/perpetual-futures-funding-frequency-strategies,
  allium.so/blog/perp-funding-rate-the-fee-that-anchors-crypto/). The engine
  already blocks longs above a funding limit and shorts below its negative;
  the limit is tested at 0, 3, 5 and 10 bps per 8h.
- **Momentum.** Cross-sectional momentum: coins ranked by past 30-day return
  tend to keep outperforming over the next 7 days
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=4322637); time-series momentum
  works on crypto, long-only stronger than short-only
  (thesis.eur.nl/pub/44390/Wisselink-NJ-483391-BA-thesis.pdf,
  acfr.aut.ac.nz time-series and cross-sectional momentum in crypto). Two
  tests: a momentum filter on the breakout (return over 30 or 90 days must
  agree with the trade side) and a momentum filter on the yearly coin list
  (only coins with positive 90-day or 180-day return, or top 5/8 by 90-day
  return, or beating BTC).

## What was tested (pre-registered)

The pre-registration is `docs/research/round-0.3.0-preregistration.md`; the
raw report is `docs/research/round-0.3.0-report.json`; the full tables are in
`docs/research/round-0.3.0-strategy.md`; the script is
`tools/run_300_research.py`.

- Window: 2020-01-01 to 2026-12-01, 28 base coins plus 12 new coins, 25,000
  USDT start, 5 bps taker per side, one tick slippage, next-open fills, real
  Binance funding for BTC, ETH, SOL and XRP. The sealed holdout is never
  opened.
- Baseline (the shipped construction): 998 trades, profit factor 2.06, net
  470,941.61, 7-year CAGR 53.23%, closed drawdown 16.91%, marked drawdown
  17.24%, no losing year; without the best trade net 363,688.05 (CAGR
  47.99%); 2024-2026 fresh start net 66,788.90, drawdowns 16.91% / 27.21%.
- Stage A (portfolio replay on the single-symbol trades, 28 or 40 coins): 11
  selection rules — baseline on 28 coins, baseline on 40 coins, 40 coins with
  top 8 by prior profit factor, 40 coins with core all 8 active coins,
  positive 90-day momentum for non-core passing coins, positive 180-day
  momentum, top 5 by 90-day momentum, top 8 by 90-day momentum, non-core
  passing coins that beat BTC over 90 days, positive 90-day momentum for all
  coins including core, positive 90-day momentum on 40 coins.
- Stage B (new single-symbol backtests on the 8 coins that ever pass the
  rule: BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): 11 variants — 1-day bars
  (`tf_1d`), 12-hour bars (`tf_12h`), 8-hour bars (`tf_8h`), no funding
  filter (`funding_none`), funding filter 3 bps for all coins
  (`funding_all3`), 5 bps (`funding_5`), 10 bps (`funding_10`), momentum
  filter 30 days at 0% (`mom_30_0`), 90 days at 0% (`mom_90_0`), 90 days at
  10% (`mom_90_10`), 30 days at 5% (`mom_30_5`).
- Acceptance bars: 7-year CAGR above 53.23%; closed drawdown not deeper than
  16.91%; marked drawdown not deeper than 17.24%; no losing year; at least
  300 trades; without the best trade net above 363,688.05 with the same
  drawdown limits and no losing year; 2024-2026 fresh net above 66,788.90
  with drawdowns 16.91% / 27.21% and no losing year; the real engine matches
  the replay within 5% or the gap is explained. A Stage B variant that passes
  the 8-coin screen is re-run on all 28 base coins before it can ship.

## Results

No variant passed the pre-registered bars. The strategy, the profile, the
validation file, the walk-forward file and the 2027 coin list stay as in
round 0.2.98.

- **Stage A (selection rules)**: none of the 11 rules passed. Baseline on 28
  coins: 998 trades, net 470,941.61, CAGR 53.23%, drawdowns 16.91% / 17.24%
  (the bar itself). 40 coins: 1,018 trades, net 414,727.06, CAGR 50.62%,
  drawdowns 15.16% / 17.24% (the 12 new coins add trades but make less). 40
  coins top 8 by prior profit factor: the same as 40 coins (1,018 trades,
  50.62%). 40 coins core all 8 active coins: 1,235 trades, net 411,347.53,
  CAGR 50.46%, drawdowns 19.89% / 19.99%. Positive 90-day momentum for
  non-core coins: 938 trades, net 495,138.48, CAGR 54.28%, drawdowns 18.99% /
  19.23% (more money, deeper drawdown). Positive 180-day momentum: 967
  trades, net 509,460.02, CAGR 54.88%, drawdowns 18.99% / 19.22%. Top 5 by
  90-day momentum: 922 trades, net 265,115.26, CAGR 41.94%, drawdowns 16.91%
  / 17.34%. Top 8 by 90-day momentum: the same as the baseline (998 trades,
  53.23%). Non-core coins that beat BTC over 90 days: 909 trades, net
  476,876.60, CAGR 53.49%, drawdowns 18.99% / 19.23%. Positive 90-day
  momentum for all coins including core: 529 trades, net 90,804.68, CAGR
  24.48%, drawdowns 13.09% / 17.24%. Positive 90-day momentum on 40 coins:
  the same as on 28 coins (938 trades, 54.28%, drawdowns 18.99% / 19.23%).
- **Stage B (strategy variants, 8 active coins)**: none of the 11 variants
  passed. Baseline on the 8 active coins only: 994 trades, net 443,839.32,
  CAGR 52.01%, drawdowns 16.91% / 17.24%. 1-day bars (`tf_1d`): 107 trades,
  net 45,755.57, CAGR 16.02%, drawdowns 6.85% / 14.73%, losing 2023 and 2025.
  12-hour bars (`tf_12h`): 263 trades, net 83,222.24, CAGR 23.29%, drawdowns
  10.72% / 14.05%, losing 2025. 8-hour bars (`tf_8h`): 419 trades, net
  194,473.17, CAGR 36.39%, drawdowns 13.73% / 14.76%, losing 2025. No funding
  filter (`funding_none`): 1,014 trades, net 436,351.29, CAGR 51.66%,
  drawdowns 16.89% / 17.33%. Funding filter 3 bps for all four
  (`funding_all3`): 969 trades, net 390,180.22, CAGR 49.39%, drawdowns 17.00%
  / 17.41%. 5 bps (`funding_5`): 986 trades, net 425,999.66, CAGR 51.17%,
  drawdowns 16.97% / 17.44%. 10 bps (`funding_10`): 1,001 trades, net
  428,748.42, CAGR 51.30%, drawdowns 16.85% / 17.25%. Momentum 30 days at 0%
  (`mom_30_0`): 870 trades, net 247,916.02, CAGR 40.70%, drawdowns 20.38% /
  20.67%. 90 days at 0% (`mom_90_0`): 578 trades, net 82,669.15, CAGR 23.19%,
  drawdowns 17.34% / 17.94%, losing 2025. 90 days at 10% (`mom_90_10`): 474
  trades, net 57,588.13, CAGR 18.62%, drawdowns 14.27% / 18.10%, losing 2023
  and 2025. 30 days at 5% (`mom_30_5`): 746 trades, net 136,311.83, CAGR
  30.52%, drawdowns 12.46% / 12.85%.
- **Real engine check**: 2024-2026 replay 63,274.82 / 444 trades against the
  engine 63,442.14 / 441 trades (net 0.26%, trades 0.68%, accepted); 2026
  only replay 17,694.86 / 142 trades against the engine 19,648.35 / 142
  trades (net 11.04%, trades 0.00%, accepted, explained by the live signal
  path).
- **Monte Carlo** (2,000 draws of one year, baseline): median +50.93% (p5
  +2.74%, p95 +201.05%), median max drawdown 7.59% (p95 13.97%), 3.8% chance
  of a losing year, 0% ruin.
- **Decision**: no strategy change ships. The round keeps the UI work only.
  The full tables are in `docs/research/round-0.3.0-strategy.md`.

## What shipped

- **Research lab card (`server/research_lab.py`, `server/api.py`,
  `frontend/src/research.ts`, `AutoTrading.tsx`, `SimpleDashboard.tsx`,
  `api.ts`, `types.ts`, `styles.css`)**: new `GET /api/research` reads the
  newest `docs/research/round-*-report.json` and returns a small block
  (round, window, hypotheses, tested, passed, baseline, chosen, decision,
  rules, strategy, engine match, Monte Carlo, note, source); `available` is
  false when no report is found. The Auto Trading Full view has a new
  **research lab** card (`data-auto-research`): a chip with the round and the
  verdict ("round 0.3.0 · no change" or "new rules ship"), a headline
  ("Tested 22 ideas: 11 coin rules and 11 strategy variants. None passed every
  bar, so the rules stay the same."), what was tested, six cells (ideas
  tested, passed every bar, baseline CAGR, baseline max DD, engine match,
  window), the baseline line, the three closest ideas by CAGR with why they
  failed, the engine check line, the Monte Carlo line and the honest note. The
  Simple home replay block adds one line with the same headline
  (`data-paper-replay-research`). The report JSON is bundled in the exe
  (`installer/ezur.spec`).
- **Momentum filter (`server/strategy/channel_trend.py`)**: new optional
  params `momentum_days` (0 to 400, default 0 = off) and `momentum_min`
  (default 0.0): a long breakout needs a return over the lookback at or above
  `momentum_min`, a short breakout needs a return at or below `-momentum_min`;
  the warmup and the confirmation note include it. Off by default, so the
  shipped rules do not change.
- **New coin data (`data/okx/`)**: 12 new 4h files with manifests (PEPE, WIF,
  TIA, SEI, INJ, WLD, JUP, PYTH, ENA, STX, RENDER, ORDI) from the public OKX
  history endpoint.
- **Tests**: new `tests/test_round300.py` (8 tests: momentum filter blocks and
  passes, params default and validate, report, profile stays on the tested
  rules, research endpoint summary, route documented, docs index and
  changelog) and `frontend/src/__tests__/research-300.test.tsx` (7 tests:
  helpers, Simple home line, Auto Trading card).
- **Docs**: README release line, badge, research status, research notes;
  `docs/README.md` 143 docs; `docs/API.md` `GET /api/research`; CHANGELOG
  0.3.0; version 0.3.0 in `server/__init__.py`, `pyproject.toml`,
  `frontend/package.json`, `frontend/package-lock.json`, `installer/ezur.iss`.

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to
  pick the base rules, so this is still in-sample research, not a live forward
  record.
- The 12 new coins have shorter OKX history; SEI and ENA only start in late
  2025, so they can only trade in the last part of the window.
- The 1-day, 12-hour and 8-hour bars are resampled from the 4h files; the
  first ~200 bars are warmup, so daily bars start trading later.
- Stage B screens on the 8 coins that ever pass the rule; a passing variant is
  re-run on all 28 base coins before it can ship.
- Stage B single-symbol runs charge real funding for BTC, ETH, SOL and XRP and
  use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP
  off), except the funding variants that set the filter to 0, 3, 5 or 10 bps
  for all four.
- The research lab card reads the newest report file; it shows research, not a
  promise, and the forward test stays the gate.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
