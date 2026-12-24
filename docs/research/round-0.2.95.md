# Round 0.2.95: the journal on the home — write it and see what each tag makes

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says about tags and rule breaks

- Tag analytics (tradesviz.com/blog/tags-analysis-v2, tradersync.com/support/how-can-i-see-my-performance-by-custom-tag,
  help.tradezella.com/en/articles/11595729-reports-tags,
  docs.tradereview.app/reports/tags-report): tags answer "what kind of trade
  was this?" (setup, mistake, strategy, market state). The report shows one
  row per tag with the trade count and the money, so a tag that feels like it
  wins but loses money shows up. Tag both winners and losers so the report
  reflects process quality, not just the bad days.
- Mistake cost (setupbook.io/glossary/mistake-cost,
  tradejournal.ai/blog/cost-of-trading-mistakes,
  jurnl-it.com/trading-rule-break-cost): the cost is the net result of the
  trades that carry a tag; per tag: count, sum, average, win rate. A trade
  with two tags counts once in the total and once under each tag. Watch the
  clean row too: it is the strategy's real result when the plan is followed.
- Rule adherence (swingfolio.com/blog/rule-adherence-score): the score is
  fully compliant trades divided by scored trades. It does not prove the
  process has an edge; you need both numbers.
- Quick journaling (journali.io/features/trade-journal, sutekka.io): a note
  and a few tags in under 30 seconds, right where the trade is shown. A
  journal that needs another screen to write in does not get written.

## What shipped

- **Tag performance helpers (`frontend/src/journalStats.ts`)**: new
  `tagPerformance(trades, journal, nowMs)` adds up this year's closed trades
  by tag: count, wins, losses and net money per tag, the tagged total, the
  untagged total and how many trades carry more than one tag. A trade with
  two tags counts in both tag rows and once in the totals. `tagPerformanceLine(perf)`
  says "Trades with a tag: 3 trades, +115. Trades with no tag: 23 trades,
  +11,910. A trade with two tags counts in both rows." (null without tags or
  trades; singular words for one trade).
- **Shared year filter (`frontend/src/whatWorks.ts`)**: new
  `yearClosedTrades(trades, nowMs)` returns this year's closed trades with a
  usable net result; `whatWorks` and `tagPerformance` both use it so the
  rows and the tag block cover the same trades.
- **"By tag" block on the Simple home (`SimpleDashboard.tsx`)**: the What
  worked card now has a "By tag" block (`data-what-works-tags`) with one row
  per tag (`data-what-works-tag`), the trade count and the net money, and the
  tagged/untagged line (`data-what-works-tags-line`). With no tags yet it
  says "No trade has a tag yet. Add a tag on a recent close to see what each
  one makes." (`data-what-works-tags-empty`).
- **Write the journal on the Simple home (`SimpleDashboard.tsx`, `styles.css`)**:
  each recent close now has an "add note" or "edit note" button
  (`data-recent-edit`). It opens an inline editor (`data-recent-editor`) with
  a note box (`data-recent-note`), a tags box (`data-recent-tags`, comma
  separated), save (`data-recent-save`), clear (`data-recent-clear`), cancel
  (`data-recent-cancel`) and an error line (`data-recent-error`). Save calls
  `PUT /api/journal/{id}` and clear calls `DELETE /api/journal/{id}`; the
  journal on the screen updates right away, so the tags and the note show on
  the trade and the "By tag" block moves with them. New `.simple-list-edit`,
  `.simple-list-editor`, `.simple-list-field` and `.simple-list-editor-actions`
  CSS.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Tag" row
  (`data-glossary-row="tag"`): a short word you save on a trade, like plan or
  chop; the What worked card shows what each tag made. The glossary row count
  in `simple-home-280.test.tsx` moved from 19 to 20 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-295.test.tsx` (4 tests).
- **Docs**: README release line, research status, Simple home and limits;
  `docs/README.md` new research note.

## Limits

- The tag rows use this year's closed trades and the journal entries saved on
  this PC. A trade with two tags counts in both tag rows, so the tag rows do
  not add up to the tagged total.
- A tag is a word the trader types: the bot does not know which tags are
  mistakes or setups. The line compares tagged trades with the rest; it is a
  guide, not a verdict, and a small sample moves a lot.
- The editor sends the note and tags to the local server. The server rejects
  a note over 600 characters, a tag over 24 characters or more than 5 tags
  per trade, and the editor shows that message.
- Paper only. Paper fills are not real fills. The sealed holdout from
  2026-12-01 is untouched.
