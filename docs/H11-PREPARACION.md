# H11 list before window

**Date:** 2026-11-27
**Status:** engine parameterized, H5 control revalidated and base panel frozen
with hashes. There remains a decision (the start of the window) and a download (the
evaluation slice) before the only reading.
**H11 has not been measured.** Not a simulation with its rules on new data; the
holdout remains sealed and the family remains trial 54.

## 1. Parameterized cost

`replay(..., cost_side=...)` charges the same parameter on input and output.
exit. The default value is still 6 bp, so the H5 and H10 measurements
do not change; H11 will pass `0.001` (10 bp per side), as set by its pre-registration.

The engine also now accepts `min_week_coverage`, the H11 rule requiring at
least 80% of days with funding in the 7-day window. With `None` — the default and what
H5 and H10 use — it averages the non-null days, the same as before.

## 2. H5 control revalidated

`python scripts/validate_h5_engine.py` exits with a non-zero code if
any of the three controls fails.

| Control | Result |
|---|---|
| H5 at 6 bp | **PASS**: 400 episodes, 800 trades, PF 1.1114, expectancy 0.0301 R, price 6,672.63, funding 856.80, legs 6,029.43, compound 6,086.46 |
| H5 at 10 bp | **PASS**: costs 2,500 USD (800 × 3,125), price and funding unchanged, legs 5,029.43 |
| H5 with 80% coverage | **PASS**: 400 episodes; the majors have daily funding, so the filter doesn't touch them |

The third control does not validate the rule on the H11 panel - there is no data yet -
it only checks that the filter is wired and does not alter the control.

## 3. Frozen base panel

`scripts/freeze_h11_panel.py` verifies that the CSVs match the manifest
`data/h10ext` and write `data/h11/freeze.json`. The manifest is versioned in the
repo, so the hashes are published before the first read.

| Piece | SHA-256 |
|---|---|
| `funding_daily.csv` | `dac6ad41fcb197d1f17a0c698c6027a65d6cb00e4ebc71f9b2ea8b282c0afbb4` |
| `perp_daily.csv` | `c2a74f508149e3ac5b8840252771f25ce64ef91be98b55389fbec046d9723ab3` |
| `PRE-REGISTRO-H11.md` | `f9951f3b9efe71bd290ae899df3917c223e147f7227c6fb0ceaab3f9e4ce1865` |
| `PRE-REGISTRO-H10.md` | `c43d8bf0837dcbbc5fdbc2cac3260340501c4a5585ec15406eed7bb879b7b0dc` |
| `fetch_h10_data.py` | `0d30d4dc8ae7fa322c50dd083bb49311a7792dad58225f1a2edf20da60a37d6a` |
| `extend_panel_2020.py` | `67e4ec42b62e1942ebb02f64261f5c233f1aea8d9700a150caae52c88fdb6e05` |
| `validate_h5_engine.py` | `7fa5ab728971bdd9a8094c5d6e3f95f01d5aa91fe764105fcb2655240184db07` |

Base: `data/h10ext`, 899 symbols, 601,450 funding rows and 642,189
perpetuals, 2020-01-01/2026-10-31.

The **evaluation slice** (2027-06-01/2028-05-31) does not exist yet. It
will be downloaded with the same `fetch_h10_data.py`, added to the manifest with its
hash and only then will the engine run, once.

## 4. The pending decision: when the window begins

The pre-registration sets the window at 2027-06-01/2028-05-31. The engine requires 90 rows
of history for the first signal, and the holdout ends on 2027-05-31. Without
using the holdout — as it should be — **the first possible signal is 2027-08-30**.

The cost of waiting is about 13 weeks: at 12.3 trades per week it is ~160
trades, ~80 episodes of the ~320 in the window. ~240 remain, well above
the 47 required by the power gate with the 40 bp floor.

Two exits, and neither is taken here:

- **Amend window to 2027-08-30/2028-05-31** (recommended): keeps the
  seal and loses only the warmup.
- **Use the holdout as a warm-up**: breaks the seal forever and does not
  recommend it.

The pre-registration is frozen and is not touched; the change, if it is made, is decided
before measuring and documented separately.

## 5. What has not been done

- H11 has not been run: there is no simulation with k = 4, 10 bp or the window
future window.
- The holdout has not been read or used as a story.
- No trials are added: H11 is still 54, with only one reading.
