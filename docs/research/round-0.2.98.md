# Round 0.2.98: why the paper test had 0 trades, and the paper replay on 2026 candles

Paper research only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

## What the web says about the paper test and the replay

- **Count trades, not days.** A test of a no-edge system (mql5.com/en/blogs/post/784293)
  drew random samples of N trades: at 50 trades 26.9% of samples showed a
  profit factor of 1.2 or better, at 100 trades 19.7%, at 1,000 trades 0.4%.
  "A hundred trades is the usual enough." The advice: count trades, not days;
  ask what pure luck would have done; look at the lower bound, not the
  headline.
- **Small samples are noise.** Under about 30 trades the result is dominated
  by luck (rumiex.com/blog/how-to-test-a-trading-strategy). Over 100 trades a
  55% win rate still carries about ten points of error either way
  (onebullex.com/blog/trading-strategy-sample-size). Win rate is the easy
  part.
- **In-sample is not out-of-sample.** The in-sample data is the data the
  strategy was tuned on; the out-of-sample data is held back and only tested
  after the rules are fixed (arrowalgo.com/in-sample-vs-out-of-sample-testing,
  quanterlab.com/articles/foundations-is-vs-oos). Quantpedia's study of 671
  strategies found the average Sharpe 1.57 in-sample against 1.05
  out-of-sample, about 33% lower (quantpedia.com/in-sample-vs-out-of-sample-analysis-of-trading-strategies).
  A replay of past candles is in-sample; the forward paper test is the
  out-of-sample gate.
- **Trend rules win less often than they lose.** Donchian channel trend
  following has a low win rate and many trades fail; it works by cutting
  losses fast and letting winners run (quantifiedstrategies.substack.com/p/donchian-trend-following-strategy,
  algomaya.com/blog/donchian-channel-turtle-trading-strategy). The 0.2.97
  test won 30% of its trades and still made a profit factor of 2.06.

## Why the paper test had 0 closed trades since Dec 23

- **The window starts after the last close.** The paper goal starts
  2026-12-23T00:00 UTC. The last closed trade was 2026-12-22T17:08 UTC, before
  the window. The book has 17 BTC trades from Dec 14 to Dec 22.
- **The engine is running and receives data.** All five coins (BTC, ETH, FIL,
  SOL, XRP) get 4h candles; the last bar was 2026-12-24T08:00 UTC with 240
  bars available; the strategy state was "scanning"; the rejection ledger had
  185 rows: stale_data 126 (backfill warmup signals rejected on purpose),
  cost_above_budget 26, position_open 21, max_trades_reached 10,
  invalid_target_side 2.
- **The rule is selective on purpose.** About 143 trades a year across five
  coins is about 12 a month or 0.4 a day. Zero trades in the first day is
  normal. The 2020-2026 test made 998 trades in 7 years with a 30% win rate
  and a profit factor of 2.06; the 2026 replay made 142 trades in 11 months
  with a 26.8% win rate and a profit factor of 2.60.
- **The real profile was in auto mode.** Auto mode's history memory overrode
  the strategy params to channel 100, stop 2.5 and rr 3.0, and the auto preset
  cut risk to 0.5%, 2 trades a day, no trade after 2 losses, 60 minutes of
  cooldown, 2R daily loss and 1 slot. That was not the tested 0.2.97
  construction. Fix: set the risk mode to manual and restarted the hidden
  engine. The live config now has the tested values: channel 30, stop 3.0,
  rr 6.0, trail 4.0, ADX 25, filter 200, trailing target; risk 1.0%, 6 trades
  a day, 4 slots, no loss streak stop, no cooldown, daily loss 2%, drawdown
  20%, soft brake 1.0 / 1.25.

## The honest way to reach 40 paper trades faster: the paper replay

- **The forward test stays the gate.** 40 closed paper trades since
  2026-12-23 with a profit factor above 1.335. Nothing here changes that.
- **The replay uses the same rules and costs.** The same portfolio engine,
  strategy, risk, portfolio construction, brake and costs (5 bps taker,
  next-open fills, one tick slippage, real funding for BTC, ETH, SOL and XRP;
  FIL pays no funding) on the 2026 candles before the sealed holdout:
  2026-01-01 to 2026-12-01, five coins (BTC, ETH, FIL, SOL, XRP), 25,000
  start.
- **Result:** 142 trades, profit factor 2.598, win rate 26.76%, net
  +19,648.35 (+78.59%), max drawdown 4,672.49 (18.69%), fees 854.78, funding
  -131.70, no losing year. The same 40-trade goal: 142 trades and a profit
  factor of 2.5976 above 1.335, so the replay clears the test.
- **Honest label:** the 2026 candles are in-sample for the strategy params
  (chosen on 2020-2026), so the replay says what the rules did on that year,
  not what they will do next. The forward test stays the gate. The sealed
  holdout 2026-12-01 to 2027-05-31 is untouched.
- **Why not more coins or another timeframe:** the 2026 walk-forward list is
  BTC, ETH, FIL, SOL and XRP (the passing coins plus the core coins BTC, ETH,
  SOL and XRP, which are always in). Adding coins outside the list would break
  the tested rule; another timeframe would be a new strategy that needs its
  own research and holdout. The replay is the honest way: same rules, same
  costs, no real money.

## What shipped

- **Paper replay (`server/paper_replay.py`)**: `replay_key` hashes the
  strategy, risk, portfolio, execution and instruments settings plus the
  window; `replay_data_dir` finds `data/okx` in source and in the exe;
  `run_replay` runs `run_portfolio_backtest` on the window, turns the trades
  into paper rows and scores them with the same `paper_goal`; the result is
  cached in `paper_replay.json` in the profile folder; `start_replay` runs one
  background thread per profile and skips a valid cache; `paper_replay` reads
  the cache or returns a small not-ready answer.
- **API (`server/api.py`)**: `GET /api/paper-replay` reads the cached replay
  or the not-ready shape; `POST /api/paper-replay` starts it in the background
  (`force=true` runs it again).
- **Funding fix (`server/portfolio_engine.py`)**: `symbol_settings` gives a
  coin without its own funding file no funding (`funding: none`), so FIL no
  longer borrows BTC's funding file. This matches the research settings.
- **Frontend (`frontend/src/paperReplay.ts`, `SimpleDashboard.tsx`,
  `AutoTrading.tsx`, `styles.css`, `api.ts`, `types.ts`)**: the Simple home
  paper test card shows the replay block (`data-paper-replay`,
  `data-paper-replay-line`, `data-paper-replay-note`), the risk mode note
  (`data-paper-replay-auto`: "Full auto is off: the bot runs the tested
  rules." or a warning when Full auto is on) and the engine check line
  (`data-paper-engine`: "The bot is running and sees fresh data: last candle
  08:00 UTC. It checks the market every 4 hours."). The card starts the replay
  once when it is missing and polls while it computes. The Auto Trading Full
  view has a full replay card (`data-auto-replay`, `data-auto-replay-line`,
  `data-auto-replay-numbers`, `data-auto-replay-run`).
- **Tests**: new `tests/test_round298.py` (5 tests: key, cache, one run at a
  time, funding fix, endpoint) and
  `frontend/src/__tests__/paper-replay-298.test.tsx` (7 tests: lines, window,
  risk mode note, engine check, Simple home render, auto start, Auto Trading
  card).
- **Docs**: this note, `docs/research/round-0.2.98-paper-replay.md`,
  `docs/README.md`, `CHANGELOG.md`, `README.md`.

## What did not change

- The strategy, the profile rules, the coin list and the sealed holdout. No
  real money, no key, no order. The forward paper test stays the gate.
