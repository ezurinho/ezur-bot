# Round 0.2.85: the gate before real money, and what fees and funding cost this year

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round closes two gaps the web research
kept pointing at: the Simple home showed the paper test and the live limits in
separate places but never put them together as one gate before real money, and
the bot never said what fees and funding took from the year's paper trades.

## What the web research said

We read public guides on go-live readiness checklists for trading bots and on
how costs erode an edge before choosing what to build:

- **Go-live checklists** (senpi.ai, sharemarket.bot, wiseapple.com,
  financialmarkets.academy, algomax.ai): the guides agree on the same few
  checks before real money. A forward test with enough closed trades on data
  the bot has not seen; a live result that still looks like the backtest; the
  risk limits and the kill switch in place; the bot online with fresh data;
  and a start small rule. Wiseapple puts it plainly: the checklist is "a gate,
  not a feeling", and paper proves the plumbing, not the edge.
- **Paper fills are optimistic** (wiseapple.com, sharemarket.bot): paper fills
  assume you get the price you saw. Real fills can be worse, so a passed paper
  test is a gate to pass, not a promise of profit.
- **Costs erode the edge** (quantpedia.com, alphaarchitect.com,
  macrosynergy.com): fees and funding are small per trade and large over a
  year. A strategy that looks good before costs can lose after them, so the
  year's costs belong next to the year's results, not in a footnote.

## What the bot was missing

- The Simple home showed the paper test card and the live limits card, but no
  single place answered "is this bot ready for real money?". The reader had to
  hold four facts in their head: the test passed, the result still looks like
  the old test, the limits are on and the kill switch is off, and the bot is
  online with fresh candles.
- The **What worked this year** card showed the year's net money but never
  said how much of it went to fees and funding, nor what the year would have
  been before them.
- The weekly summary alert named the week's trades, wins, losses, best and
  worst, but not the fees and funding the week paid.
- The Words in plain English card had no row for fees and funding.

## What shipped in 0.2.85

- **Before real money card** (`frontend/src/liveChecklist.ts`,
  `SimpleDashboard.tsx`): a new card under the Paper test card with four
  checks and a count chip ("3 of 4 checks done"):
  1. **The paper test passed**: 40 trades closed and profit factor above
     1.335. Before 40 trades it says "40 trades must close with profit factor
     above 1.335."; after 40 trades below target it says "40 trades closed;
     profit factor 0.90 is not above 1.335 yet.".
  2. **The paper test looks like the old test**: profit factor and win rate
     inside the 20% band of the 2024-2026 test (the same numbers the Paper
     test card compares). It asks for one win and one loss first.
  3. **The safety limits are on**: the max order size and the daily loss stop
     read from the live status, and the kill switch file not there. With the
     kill switch file it says "The kill switch file is there: real orders are
     blocked.".
  4. **The bot is online with fresh data**: the engine answers and the last
     candle is live (not delayed or stale).
  The card ends with a plain hint: "These checks are a gate, not a promise.
  Real fills can be worse than paper. Real money stays off until you turn it
  on." The card does not block the real money button; it only shows the gate.
- **Year costs line** (`frontend/src/yearCosts.ts`, `SimpleDashboard.tsx`):
  the What worked card now adds up this year's closed trades: fees, funding
  and the net before them. It says "Fees and funding took 4.00 this year.
  Before them the year would be +74.00." or, when funding collected more than
  the fees, "Fees and funding added 2.50 this year. Before them the year would
  be +67.50.". With no fees or funding it says "No fees or funding this year
  so far.".
- **Fees and funding in the weekly summary** (`server/engine.py`,
  `_send_weekly_summary`): when the week paid fees or funding, the message
  adds `, fees 2.50` and `, funding -0.50`; the meta adds `fees` and `funding`
  (rounded to 2 decimals). Zero values stay out of the message.
- **Fees and funding in the glossary** (`SimpleDashboard.tsx`): new row "Fees
  and funding": "The money the exchange takes on each trade (fees) and the
  small payment a held trade pays or gets every few hours (funding)."
- **Tests**: new `tests/test_round285.py` (4 tests: fees and funding in the
  message and meta; zero fees left out; funding only; only this week counted).
  New `frontend/src/__tests__/simple-home-285.test.tsx` (11 tests: checklist
  helper all done, missing items, failed test and kill switch and stale data,
  needs a win and a loss; year costs sums and lines; checklist card 3 of 4,
  all 4 done, kill switch and stale data; costs line in What worked; glossary
  row). The glossary row count in `simple-home-280.test.tsx` moved from 11 to
  12 on purpose.

## Limits

- The checklist reads the numbers the bot already has: the paper test, the
  old test band, the live limits and the freshness chip. It is a guide, not a
  verdict, and it never turns real money on by itself.
- The year costs use the `fees` and `funding` fields on the closed trades. An
  older trade row without them counts as zero.
- The weekly summary only names fees and funding when they are not zero; the
  meta always carries both numbers.
- Paper only: the bot never places a real order in this round.
