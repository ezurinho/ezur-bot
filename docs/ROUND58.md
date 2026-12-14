# Round 58 research: how old is the saved data?

Date: 2026-12-14

## Sources

1. NHS Scotland, **Designing a dashboard**. State the reporting period and the
   latest update, and plan loading, error and no-data states.
   <https://www.turasdesignsystem.nhs.scot/design/data-visualisation/data-dashboards/designing-a-dashboard>
2. W3C WAI, **ARIA22: Using role=status**. A polite status message tells
   assistive technology what changed without moving focus.
   <https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22.html>
3. U.S. Web Design System, **Data visualizations**. Colour must not be the only
   signal; give the number a word and a text alternative.
   <https://designsystem.digital.gov/components/data-visualizations>

## Three ideas

1. **Candle age.** The band shows the saved candle date. The date does not say
   how old the data is. Show the age in words next to the date, with the same
   three hour stale rule that the topbar and the setup score use. It reads the
   timestamp the page already has and adds no request. **Shipped in 0.2.58.**
2. **Change ledger.** Compare the saved inventory with the last visit and list
   what changed. It needs a second stored state, so it stays for a later round.
3. **Per-cell refresh.** A button on each health cell would repeat the page
   refresh and the panel links. **Not built.**

## What shipped

- `ageText` in `web/health.js` turns the saved timestamp into `2h 14m old`,
  and names `fresh under 3h` or `stale at 3h`.
- The candle cell gets one small line with the age. The existing date, state
  word, link and accessible label stay.
- `doctor.py` returns `latest_bar_age`, and **Check my setup** appends it to
  the **Latest candle** row.
- Tests cover a fresh candle, a stale candle and the doctor field.
