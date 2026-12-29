# Exploratory queries

Here is noted each question that was asked of the data **without** pre-registration:
that informed a design decision, those that discarded an idea before
measure it and those that were done after archiving to understand a result.
They are not trials—they do not produce a variant with a verdict—but they consume
search budget and the DSR must be able to declare them.

Rule: one line is added per query, with date, question and answer in a
line. They are not erased. The count is read by `scripts/lab_ledger.py`.

## 2026-11-27

- Does the `a + b·sqrt(S/ADV)` cost model explain the measured cost? **No** (R² 0.187, Spearman 0.231) → fallback of empirical medians.
- Does the funding signal predict future funding? **Yes** (IC1 +0.1023/+0.1245/+0.1350) → mandatory diagnosis, not gate.
- Does the expectancy convention in R per operation change any archived verdict? **No**, 0 of 6.
- How much of the 2026 dispersion is interval artifact? **Nothing in cash**; 6.3× with the 8 h convention.
- Does H10 screening depend on the 2023-2026 window? **Yes**: long median 44.66 bp, only 2026 crosses the bar.
- Is the carry concentrated in a few names? **No**: 9 names for 80% of the spread; the concentration that kills H5 is the price leg.
- How much capital does the carry absorb in the long term? **~$2.26M** gross at 1% median volume.
- Does the `shift(1)` of the signal read the evaluation day? **No**: Poisoning the row of t leaves the signal of t identical and changes the signal of t+1.
- Is the observed scatter of H10 distinguishable from a null with no signal? **Yes**: 100th percentile versus 50 permutations (p = 0.0196).
- Does the H5 engine read the rebalancing day? **No**: the sign of that day does not change when poisoned; the next day yes.
- Does H5 survive 50 funding permutations? **No**: p = 0.0784, 94th percentile.
- How much of H5 is carry and how much price? **All price**: with constant prices the funding leg gives −0.0032 R and does not cover 1,500 USD of costs.
