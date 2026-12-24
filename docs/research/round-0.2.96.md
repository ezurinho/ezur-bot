# Round 0.2.96: replay a trade from the home

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says about trade replay

- Trade replay (tradezella.com/trade-replay, tradezella.com/blog/trade-replay-software,
  tradersign.com/trade-replay, tradeassay.com/feature-replay,
  rbtrading.site/features/trade-replay, help.tradavity.com/docs/trade-replay):
  replay the candles of one trade from before the entry to the exit, with the
  entry, stop and target lines drawn, step one candle at a time or play, and
  the move in R at each candle. "Every trade you've logged has a Replay
  button" (RB Trading Pro); "Press a trade... it opens here" (TradeAssay);
  "Journal while it's fresh: your journal sits right beside the chart"
  (TraderSign).
- Post-trade review (deepvue.com/trading-journal/post-trade-analysis,
  tradewink.com/learn/trade-journal-mfe-mae-analysis-guide,
  tradzy.net/learn/post-trade-journal-review-with-ai-tagging): review winners
  as well as losers; score in R; MFE and MAE show whether the stop was too
  tight or the exit too early; tag the setup and the mistake right after the
  replay.
- No spoilers (tradeassay.com/feature-replay): replay stops the chart at the
  fill so the trade is judged with only what was visible then; the order
  inside one candle is unknown.

## What shipped

- **Replay button on recent closes (`SimpleDashboard.tsx`)**: each recent
  close now has a "replay" button (`data-recent-replay`) next to "add note" /
  "edit note". It opens the trade replay panel (`TradeReplayPanel`) right
  under the recent closes list; the same trade toggles it closed ("hide
  replay"), another trade switches it, and the panel's close button
  (`data-replay-close`) hides it.
- **The replay panel (`TradeReplayPanel.tsx`, already used in History)**:
  reads `GET /api/trades/{id}/replay`, draws the candles while the trade was
  open plus up to 3 on each side, the entry, stop and target lines, the exit
  dot, prev / play / next and a slider, the step readout with the move in R
  at each candle ("Candle 4 of 5 · in trade · close 59,050.00"), the best and
  worst move ("Best +4.29R · worst -0.15R") and the note. When the candles do
  not cover the trade it says why ("No candles yet. Start the engine so it
  loads the public candles.").
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Replay" row
  (`data-glossary-row="replay"`): the candles while one trade was open, one
  step at a time, with the move in R at each candle. The glossary row count
  in `simple-home-280.test.tsx` moved from 20 to 21 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-296.test.tsx` (2 tests).
- **Docs**: README release line, research status, Simple home and limits;
  `docs/README.md` new research note.

## Limits

- The replay needs candles that cover the trade and line up with its open and
  close time, the same rule as the trade excursions. Without them the panel
  says why and never guesses a price.
- The high and low of one candle do not say which came first: the replay
  shows the move in R at each candle close and the best and worst move inside
  the candle, not an order inside it.
- The replay reads the candles the engine kept (or the shared candle cache at
  the strategy timeframe); a trade on a finer timeframe than the candles is
  answered with a reason.
- Paper only. Paper fills are not real fills. The sealed holdout from
  2026-12-01 is untouched.
