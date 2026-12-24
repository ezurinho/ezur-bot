# Round 0.3.1: risk management and position sizing, and the risk settings card

Paper research only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

## What the web says about risk and size

- **Risk per trade.** The 1% rule is the common floor: a 10,000-trader
  simulation of a positive-edge strategy (50% wins, average win 1.5 times the
  average loss, 200 trades) shows 1% and 2% risk almost never hit a 50%
  drawdown, 5% risk hits it 15.4% of the time and 10% risk 91.8%
  (imrawal.com/Website/articles/risk-of-ruin-and-position-sizing-rules.html).
  Losing streaks are normal: at a 50% win rate a run of 7 losses is more
  likely than not in 200 trades; 7 losses in a row cost about 6.8% of the
  account at 1% risk, 30.2% at 5% and 52.2% at 10%. TradeAlgo
  (tradealgo.com/trading-guides/stocks/position-sizing-for-traders-the-math-behind-never-blowing-up-your-account)
  calls the 1-2% rule the mathematical floor against ruin and says position
  size should come from the stop distance, not from a fixed notional. A
  trend-following thesis on crypto (hdl.handle.net/10362/175265) sizes each
  trade so the dollar risk is the same: position size = risk budget /
  (entry - stop).
- **Slots and portfolio heat.** Portfolio heat is the total planned open risk
  divided by equity; most professional traders cap it at 6-10% of account
  equity
  (pomegra.io/learn/library/track-e-trading-risk/risk-management/chapter-04-position-sizing-methods/portfolio-heat-concept),
  and a heat limit should come from tested strategy behavior, not a universal
  number (studio.kvants.ai/blog/portfolio-heat-in-trading). The engine
  already caps open risk at 6% and allows 4 open trades at once; the round
  tests fewer and more slots and a tighter and looser heat cap.
- **Correlation.** Crypto majors move together: WisdomTree's November 2025
  table shows 3-month daily correlations of 0.87 BTC-ETH, 0.83 BTC-SOL, 0.90
  ETH-SOL and 0.84 BTC-XRP
  (wisdomtree.com/ch/en/insights/research/wisdomtree-crypto-monthly-november-2025/download),
  and an altcoin basket fell on all 45 of the worst BTC+ETH days of 2021-2025
  (pearlixa.com/insights/pdf/altcoins-in-a-btc-eth-portfolio.pdf). A
  correlation guard blocks same-direction trades above 0.85, reduces size
  between 0.70 and 0.85 and allows opposite-direction trades
  (vectra-2.gitbook.io/vectra-docs/risk-management/correlation); a bot guide
  puts the pairwise cap at 0.8 because "three coins that all move together
  are one bet, not three"
  (chrisleekr.github.io/binance-trading-bot/concepts/discovery/). The engine
  has a correlation cap that is off today (0); the round tests 0.5, 0.6, 0.7
  and 0.8.
- **Volatility target.** Volatility-scaled trend following on 8-hour crypto
  data 2020-2025 reached a Sharpe near 1.54 on BTC and 1.80 on ETH with a
  12.5% peak-to-trough drawdown
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5821842); an out-of-sample
  Bitcoin test sizes by inverse volatility with a 50% target capped at 2x
  (enigma.or.id/index.php/economy/article/view/133). The engine already
  targets 48% annual volatility; the round tests 35%, 40%, 55%, 60% and off.
- **Drawdown brake.** A 10% fall needs an 11.1% gain to recover, a 50% fall
  needs 100%
  (financialwisdomtv.com/post/nasdaq-trend-following-strategy-less-exposure-lower-drawdown).
  The engine already cuts size linearly from half the limit to the floor at
  the limit and stops new trades past the halt multiple (20/100/125); the
  round tests a tighter and looser limit, floor and halt.

## What was tested (pre-registered)

The pre-registration is `docs/research/round-0.3.1-preregistration.md`; the
raw report is `docs/research/round-0.3.1-report.json`; the full tables are in
`docs/research/round-0.3.1-strategy.md`; the script is
`tools/run_301_research.py`.

- Window: 2020-01-01 to 2026-12-01, 28 base coins, 25,000 USDT start, 5 bps
  taker per side, one tick slippage, next-open fills, real Binance funding
  for BTC, ETH, SOL and XRP. The sealed holdout is never opened.
- Baseline (the shipped construction): 998 trades, profit factor 2.06, net
  470,941.61, 7-year CAGR 53.23%, closed drawdown 16.91%, marked drawdown
  17.24%, no losing year; without the best trade net 363,688.05 (CAGR
  47.99%); 2024-2026 fresh start net 66,788.90, drawdowns 16.91% / 27.21%.
- Stage A (portfolio replay on the same 28-coin single-symbol trades, one
  change at a time, 33 variants): risk per trade 0.5%, 0.75%, 1.25%, 1.5%,
  2%; slots 1, 2, 3, 5, 6, 8; max open risk 3%, 4%, 8%, 10%; correlation cap
  0.5, 0.6, 0.7, 0.8; short weight 0.5, 0.7, 1.0; vol target 35%, 40%, 55%,
  60%, off; brake limit 15%, 25%, floor 0.5, 0.75, halt 1.5, 2.0.
- Stage B (combinations: a risk increase paired with a risk reducer, 12
  variants): risk 1.25% + correlation cap 0.7; risk 1.25% + 3 slots; risk
  1.25% + 4% open risk; risk 1.25% + vol target 0.40; risk 1.25% + brake
  limit 15%; risk 1.25% + short weight 0.7; risk 1.5% + correlation cap 0.7 +
  3 slots; risk 1.5% + correlation cap 0.7 + 4% open risk; risk 0.75% + 6
  slots; 6 slots + correlation cap 0.7; 6 slots + 8% open risk; risk 1.25% +
  correlation cap 0.7 + vol target 0.40.
- Acceptance bars: 7-year CAGR above 53.23%; closed drawdown not deeper than
  16.91%; marked drawdown not deeper than 17.24%; no losing year; at least
  300 trades; without the best trade net above 363,688.05 with the same
  drawdown limits and no losing year; 2024-2026 fresh net above 66,788.90
  with drawdowns 16.91% / 27.21% and no losing year; the real engine matches
  the replay within 5% or the gap is explained.

## Results

No variant passed the pre-registered bars. The strategy, the profile, the
validation file, the walk-forward file and the 2027 coin list stay as in
round 0.2.98.

- **Stage A (one change at a time)**: none of the 33 variants passed.
  - Risk per trade: 0.5% gives 26.59% CAGR with 8.69% closed drawdown; 0.75%
    gives 39.92% with 12.86%; 1.25% gives 64.99% with 20.84% closed / 20.99%
    marked; 1.5% gives 72.92% with 23.67% / 23.78%; 2% breaks the compounding
    (423 trades, losing 2023, 20.71% CAGR, 27.34% drawdown). More risk earns
    more until it does not, and every step up breaks the drawdown bar.
  - Slots: 1 slot gives 26.14% CAGR with 8.25% closed drawdown; 2 slots
    35.39% with 12.28%; 3 slots 44.10% with 16.66%; 5 slots 52.99% with
    19.02%; 6 slots 51.71% with 19.02%; 8 slots 51.34% with 19.02%. Four
    slots is the best point: more slots add drawdown and earn less.
  - Max open risk: 3% gives 29.55% CAGR with 15.28% closed drawdown; 4% gives
    48.92% with 16.21%; 8% and 10% never bind (the same as the baseline).
  - Correlation cap: 0.5 gives 34.20% CAGR with 10.86% closed drawdown; 0.6
    gives 23.27% with 15.75%; 0.7 gives 26.55% with 11.00%; 0.8 gives 32.11%
    with 14.21%. The cap cuts drawdown but cuts the money more.
  - Short weight: 0.5 gives 49.32% CAGR with 16.60% closed / 20.57% marked;
    0.7 gives 51.61% with 16.76% / 18.65%; 1.0 gives 54.79% with 17.09% /
    17.32% (0.18 points past the closed bar).
  - Vol target: 35% gives 39.12% CAGR with 12.52% closed / 18.79% marked;
    40% gives 44.75% with 14.22% / 18.15%; 55% gives 58.32% with 19.22% /
    19.42%; 60% gives 60.43% with 20.85% / 21.03%; off gives 42.09% with
    20.45% / 20.80%.
  - Brake: limit 15%, limit 25%, halt 1.5 and halt 2.0 never change the
    result (the brake never fires on the closed book at those levels); floor
    0.5 gives 48.63% CAGR with 16.98% closed drawdown; floor 0.75 gives
    50.95% with 17.05%. Cutting size after a drawdown costs more than it
    saves.
- **Stage B (combinations)**: none of the 12 variants passed. Risk 1.25% +
  vol target 0.40 is the closest: 55.08% CAGR with 17.57% closed / 17.81%
  marked (0.66 points past the closed bar). Risk 1.25% + 3 slots: 54.78%
  with 20.48% / 20.68%. Risk 1.25% + short weight 0.7: 62.96% with 20.62% /
  20.78%. 6 slots + 8% open risk: 53.52% with 19.02% / 19.26%. Risk 1.25% +
  correlation cap 0.7: 32.98% with 13.59% / 14.16%. Risk 1.25% + 4% open
  risk: 40.96% with 20.41% / 20.33%. Risk 1.25% + brake limit 15%: 52.07%
  with 19.96% / 19.92%. Risk 1.5% + correlation cap 0.7 + 3 slots: 40.08%
  with 16.12% / 16.53%. Risk 1.5% + correlation cap 0.7 + 4% open risk:
  30.60% with 16.12% / 16.08%. Risk 0.75% + 6 slots: 40.28% with 14.51% /
  18.59%. 6 slots + correlation cap 0.7: 26.50% with 11.00% / 13.16%. Risk
  1.25% + correlation cap 0.7 + vol target 0.40: 27.53% with 11.43% / 12.76%.
- **Real engine check**: 2024-2026 replay 63,274.82 / 444 trades against the
  engine 63,442.14 / 441 trades (net 0.26%, trades 0.68%, accepted); 2026
  only replay 17,694.86 / 142 trades against the engine 19,648.35 / 142
  trades (net 11.04%, trades 0.00%, accepted, explained by the live signal
  path).
- **Monte Carlo** (2,000 draws of one year, baseline): median +50.93% (p5
  +2.74%, p95 +201.05%), median max drawdown 7.59% (p95 13.97%), 3.8% chance
  of a losing year, 0% ruin.
- **Decision**: no risk change ships. The round keeps the UI work only. The
  full tables are in `docs/research/round-0.3.1-strategy.md`.

## What shipped

- **Research lab card, round-aware (`server/research_lab.py`,
  `frontend/src/research.ts`, `types.ts`, `AutoTrading.tsx`)**: the summary
  now carries the round's own labels (`risk settings` and `combinations` for
  0.3.1; older reports keep `coin rules` and `strategy variants`), the
  "what was tested" line from the report, and the risk settings that ship
  (`risk_pct`, `max_concurrent`, `max_open_risk_pct`, `max_correlation`,
  `short_weight`, `vol_target`, brake limit, floor and halt). The Auto
  Trading Full view shows the new round honestly: "Tested 45 ideas: 33 risk
  settings and 12 combinations. None passed every bar, so the rules stay the
  same."
- **Risk settings card (`AutoTrading.tsx`, `styles.css`)**: new card
  (`data-auto-risk-settings`) in the Full view that shows how the money is
  managed in plain words: seven cells (risk per trade 1%, slots 4, max open
  risk 6%, correlation cap off, vol target 48%, short weight 0.85, brake halt
  25%) and one line: "Each trade risks 1% of the paper equity. Up to 4 trades
  open at once, 6% open risk in total. Correlation cap off. Vol target 48%.
  Shorts at 0.85 weight. Soft brake: no new trades past 25% drawdown from the
  peak."
- **Research docs**: `docs/research/round-0.3.1-preregistration.md`,
  `round-0.3.1-strategy.md`, `round-0.3.1-report.json` and this note;
  `docs/README.md` lists them; the report JSON is bundled in the exe
  (`installer/ezur.spec`).
- **Tests**: new `tests/test_round301.py` and
  `frontend/src/__tests__/research-301.test.tsx`; the 0.3.0 tests now check
  the 0.3.0 report directly instead of "the latest report".
- **Docs**: README release line, badge, research status, research notes;
  CHANGELOG 0.3.1; version 0.3.1 in `server/__init__.py`, `pyproject.toml`,
  `frontend/package.json`, `frontend/package-lock.json`, `installer/ezur.iss`.

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to
  pick the base rules, so this is still in-sample research, not a live forward
  record.
- Every variant is a portfolio replay of the same 28-coin single-symbol
  trades on one shared account; the single-symbol trades do not change, only
  how they are sized and combined.
- The replay models risk per trade, slots, max open risk, correlation cap,
  short weight, vol target and the drawdown brake. Engine-only risk rules
  (daily loss cap, loss streak brake, max trades per day, Kelly sizing) are
  not modeled here and stay as tested in earlier rounds.
- The correlation cap uses the 30-day daily-return correlation of the two
  coins; a new trade is skipped when an open trade in the same direction is
  above the cap.
- The marked-to-market drawdown is the pain while trades are open; the closed
  drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
