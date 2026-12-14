# Research for round 57

Date: 2026-12-14. Public sources only. Pares stays paper-only.

## Sources

- Government Analysis Function, *Data visualisation: testing dashboards for
  design and accessibility*: put the headline first, avoid horizontal scroll,
  and do not make the reader work to find the first fact.
  <https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-testing-dashboards-for-design-and-accessibility>
- Turas Design System, *Designing a dashboard*: show headline information
  before detail, and plan the loading, error, zero and no-data states in words.
  <https://www.turasdesignsystem.nhs.scot/design/data-visualisation/data-dashboards/designing-a-dashboard>
- Forven, *Paper-trade a survivor*: a paper desk states that fills are
  simulated and that no real orders exist, and it names each state in words.
  <https://forven.app/docs/walkthroughs/paper-trade>

## Three ideas

### 1. Setup score in the health band (shipped)

The band lists four saved facts. It does not say how many of them are ready.
Add one number, `4/5`, beside the cells: quality, fresh candle, walk-forward
study, saved screen and paper lock. The number is the first read. The line
under it names the first gap in words, for example `first gap: fresh candle`.
A full score says `all saved facts pass`. The score reads the payloads the page
already fetched and adds no request. The doctor returns the same score and the
same first gap, so the two screens cannot disagree. A missing fact is a gap,
not a zero. This is the feature for the round.

### 2. Saved-data change ledger (not built)

A line could compare the current saved inventory with the last visit and say
what changed: a new screen report, one more walk-forward window, or a quality
report that moved from pass to fail. It would read `localStorage` and the same
payloads. It is not built because it needs a second state model, a storage
failure state and a clock, and this round adds the score instead.

### 3. Longest coverage gap (not built)

The coverage calendar could name the longest run of missing days and its start
and end dates. That would turn a field of cells into one sentence. It is not
built because the calendar keeps its own day list on the client, and the doctor
does not receive it. The score already gives the first read.

## What the round uses

- The score rule lives in `web/health.js` and reads the four health cells plus
  the paper lock.
- The doctor rule lives in `src/pares/api/doctor.py` and returns `setup`.
- The tests cover 5/5, 4/5 and 1/5, the first gap word, the doctor row and the
  360 px layout with no page scroll.
- Pares stays paper-only. `live_enabled` stays false. No strategy, sizing, cost
  or order route changes.
