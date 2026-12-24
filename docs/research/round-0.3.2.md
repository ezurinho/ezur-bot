# Round 0.3.2: the journal digest — notes and results by day and week

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.3.1.

## What the web says about a trading journal

- What to record and how to review (cmelitegroup.com/knowledge-hub/trading-journal):
  per trade record the date and time, the reason, the planned entry, stop and
  target, the planned risk in R, the size, the market context, the actual
  entry and exit, the result in dollars and in R, whether the rule was
  followed, the emotional state and a grade. Measure every trade in R so
  trades of different sizes compare. The metrics that matter: win rate,
  expectancy, profit factor, maximum drawdown and rule adherence.
- Daily and weekly views (sniperjournal.io/features): each day with its P&L
  and number of trades, weekly totals, and monthly, weekly and yearly views.
  Every trade carries notes, tags and a rating; filters cut by symbol, side,
  setup and result.
- Tags and notes drive the analytics (tapeboard.com/trade-journal): free-form
  setup tags feed win rate, average R and expectancy by tag; notes are
  retrievable from the trade row or through the tag filter; the calendar
  shows the month at a glance so one bad day is told apart from five
  mediocre ones.
- The weekly review routine (tradersync.com/weekly-trading-journal-routine):
  a fixed 30-minute pass over the week — totals, by setup, plan against
  off-plan, mistakes, time and day, then one rule to keep, change or add.
  Working in R lets trades of different sizes compare.

## What shipped

- **Digest builder (`server/journal_insights.py`)**: new `build_journal_digest(trades, journal)`
  groups closed trades by UTC close day and by week (Monday to Sunday), newest
  first. Each day carries trades, measured, wins, losses, flats, win rate, net
  result, average R, the note count and the journaled entries (trade id,
  symbol, side, open and close time, R, net result, exit reason, note, tags).
  Each week carries `week_start`, `week_end`, the same stats and its note
  count. `totals` adds `journaled` and `notes`; `tags` reuses the per-tag
  groups of the insights table. A trade with a note and no tag still counts
  as journaled, a cleared or empty entry is ignored, a trade without a close
  time is left out, and a day without a measured result has no win rate
  (`null`, not 0).
- **API (`server/api.py`, `docs/API.md`)**: new `GET /api/journal/digest` with
  optional `start` and `end` (same bounds as `/api/journal/insights`; `422`
  when `start` is after `end` or a date is bad). It returns `entries`, `days`,
  `weeks`, `totals`, `tags`, `start` and `end`.
- **Journal tab (`frontend/src/pages/History.tsx`, `components/JournalDigest.tsx`,
  `journalDigest.ts`, `api.ts`, `styles.css`)**: the Record page (History in
  the Full view) has a third tab, **Journal**, next to Trades and Summary. It
  shows the headline ("2 notes on 3 journaled trades"), the totals line
  ("3 closed trades · net +625.00 · win rate 67% · avg +0.93R"), the tag chips
  ("breakout · 2 trades · +875.00"), the **by week** list ("Dec 21 to Dec 27 ·
  3 trades · net +625.00 · win rate 67% · 3 notes") and the **by day** list
  ("Thu, Dec 24" with "2 trades · 1 win · 1 loss · net +325.00 · avg +0.65R"
  and a note count chip). Each journaled trade shows its result line
  ("BTC buy · +2.30R · +575.00 · target"), the note and the tags. A day has a
  "trades" button that jumps to the Trades tab filtered by that day. Empty
  states: "No closed trades in this period yet." and "No notes in this period
  yet. Add a note to a trade in Trades and it shows up here." The list shows
  the newest 30 days and 12 weeks and says how many are hidden. The digest
  reloads after a note is saved, cleared or a tag is renamed, and follows the
  period buttons (today, 7 days, current month, 30 days, all).
- **Tests**: new `tests/test_round302.py` (7 tests) and
  `frontend/src/__tests__/journal-digest-302.test.tsx` (9 tests).
- **Docs**: README release line, badge and research notes; `docs/README.md`
  147 docs; `CHANGELOG.md` 0.3.2.

## Limits

- Days use the UTC close time of the trade, the same clock as the rest of the
  dashboard: a trade closed at 23:30 UTC counts on that UTC day, not on the
  local day. Weeks run Monday to Sunday in UTC.
- The digest is read-only: notes and tags are edited in the Trades tab or on
  the home, and the digest reloads after a save.
- The list shows the newest 30 days and 12 weeks; the totals and the tag chips
  cover the whole period.
- Paper only. No new backtest and no strategy change: the rules and the
  profile stay as in round 0.3.1, and the forward test stays the gate.
