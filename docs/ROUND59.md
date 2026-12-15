# Round 59 research: a journal you can read back

Date: 2026-12-15

## Sources

1. TraderSync, **trade journal analytics**: win rate, net P&L and expectancy per
   playbook and tag. <https://tradersync.com/>
2. TradeZella, **calendar and weekly review**: daily P&L calendar and weekly
   recap. <https://www.tradezella.com/>
3. Edgewonk, **journal statistics**: per-tag and per-setup expectancy and
   week-in-review templates. <https://www.edgewonk.com/>
4. LuxAlgo, **trade-journal** open source: local SQLite journal with a P&L
   calendar and analytics. <https://github.com/LuxAlgo/trade-journal>
5. Opentern, **Strategy Report**: local-only terminal with a review sheet.
   <https://github.com/ahaan-shah/opentern>

## Three ideas

1. **Journal insights by tag.** A journal that only stores notes is a diary;
   the paid journals group results by tag so a tag can be judged. The record
   already had notes and tags (0.1.73), so `GET /api/journal/insights` and a
   compact table turn them into numbers. **Shipped in 0.1.74.**
2. **Monthly P&L calendar.** A Monday-first grid with the day result as text
   and a click-to-filter path answers "which day hurt?" without a new chart
   library. `GET /api/stats/calendar?month=YYYY-MM` keeps the grouping on the
   server. **Shipped in 0.1.74.**
3. **Week in review plus journal export.** A deterministic weekly comparison
   (this week against last week) copied or downloaded as `.md`, and a markdown
   journal log, cover the weekly review habit without screenshots or cloud
   accounts. **Shipped in 0.1.74.**

Not built: tag rename / merge, screenshot attachments and broker sync. The
paper engine has no price screenshots or broker feed, so those stay out.
