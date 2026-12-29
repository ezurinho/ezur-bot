# Pre-registration: was H10 screening dependent on the window?

**Date:** 2026-11-27, written **before** running the measure.
**Nature:** robustness diagnosis on an already archived family. **It's not
a new family and no verdict is produced.**

## The question

H10 screening was measured on the frozen panel 2023-01/2026-10 and gave a
median dispersion of **80.51 bp per position and episode** compared to 240 bp
that its geometry demanded (k = 8). The panel was later expanded to 2020-2022 with the
same downloader and same rules. The question is whether those 80.51 bp describe
the market or just the window: 2023-2026 could be an exceptionally low premium period,
and then the file would say more about the period than the
family.

## The design, fixed now

- **same** archived screening function applies
  (`scripts/screen_h10_dispersion.py`), without touching eligibility, signal, `k` or
  7 day window. Just change the path of the panel.
- It is run on the extended panel 2020-2026 (`data/h10ext/`, with klines
  2020-2022 already downloaded so that the liquidity filter is the same).
- The median is published by **calendar year** and by **12-month moving window**,
  with the number of episodes and symbols of each section.
- **Engine check:** the run restricted to 2023-01/2026-10 must
reproduce **80.51 bp** exactly. If it does not reproduce them, the diagnosis stops
  and the discrepancy is investigated before reading anything else.

## The rule, set now

1. **H10 remains on file regardless of what this diagnosis says.** Rule 1 of the plan
   prohibits retrying with the same data and 8 prohibits measuring without freezing; the
   verdict was frozen on 2026-11-27 and is not reopened due to a change in window.
2. **No threshold is adjusted.** If 2020-2022 gave more dispersion, the 240 bp
   it is still the bar it was filed with; the note will say that the margin was
   dependent on the regime, not that H10 passes.
3. **Does not count as a trial.** `TRIALS` remains at 53: there is no new hypothesis or
   new variant, just a different reading of an already archived measure.
4. If the control run does not reproduce 80.51 bp, the rest of the
   diagnosis stops until the reason is understood.

## What will be possible to say later

- If the median of 2020-2022 is similar to that of 2023-2026: the file was a
  property of the market, not the section, and closing the search gains a piece of information.
- If it is much higher: the 2020-2022 market paid a higher premium for the same
  tail risk, and the H10 file is marked as regime dependent
  —without changing the verdict—, what needs to be said in the closing report.
- If it is much smaller: it reinforces the file and suggests that the premium is compressed with
  the maturity of the market.
