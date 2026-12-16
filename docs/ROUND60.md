# Round 60 research: a journal that tidies itself

Date: 2026-12-15

## Sources

1. TraderSync, **trade journal analytics**: per-playbook and per-tag stats, and
   editing tags after the fact. <https://tradersync.com/>
2. TradeZella, **calendar and weekly review**: daily P&L calendar, weekly recap
   and month-over-month comparison. <https://www.tradezella.com/>
3. Edgewonk, **journal statistics**: a setup tag is only useful while its name
   stays consistent; tags get renamed and merged as the playbook changes.
   <https://www.edgewonk.com/>
4. LuxAlgo, **trade-journal** open source: local SQLite journal with tags and a
   P&L calendar. <https://github.com/LuxAlgo/trade-journal>
5. Round 59 notes: [ROUND59.md](ROUND59.md).

## Three ideas

1. **Journal tag rename and merge.** Tags drift: `fomo` becomes `fear`, and two
   spellings of the same idea split one group into two. The journal could only
   delete a tag by hand, one trade at a time. `POST /api/journal/tags/rename`
   rewrites every entry in one transaction, merges a duplicate into one copy,
   and the insights table gets an inline `rename` action.
   **Shipped in 0.1.76.**
2. **Change block on the month review.** The month review already carried the
   previous month next to the current one; the reader had to subtract by hand.
   `change` carries the deltas (`trades`, `measured`, `net_pnl`, `win_rate`,
   `avg_r`, `expectancy`) and the markdown export prints them on one line.
   A missing month stays `null`, never zero. **Shipped in 0.1.76.**
3. **Tag delete across every entry.** The other half of tidying: dropping a tag
   that no longer means anything without opening every trade. Not built; the
   rename into a used tag already covers the merge case.

Not built: screenshot attachments, broker sync and per-tag goals. The paper
engine has no screenshots or broker feed, so those stay out.
