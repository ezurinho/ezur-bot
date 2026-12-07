# Laboratory test record

This file exists so that the DSR and PBO are calculated on **all** the
attempts, not just about what is taught. Each row is a variant that came to
measure yourself; those that were discarded before measuring do not count, but are listed for
que no haya dudas.

## Familias y variantes medidas

| Familia | Variantes | Periodo de medida | Resultado OOS | Archivo |
|---|---:|---|---|---|
| SMA 15 m (canonical grid) | 5 | 2020-2026, WFA/CPCV | PF 0.9763, expectation +0.0252 R, PBO 0.4087, DSR 0.0912 | `docs/ARCHIVO-SMA-15M.md` |
| Donchian 1 h (H1) | 5 | 2025-01/2026-11 | PF 0,7529, esperanza -0,0436 R, P&L -545 USD | `docs/ARCHIVO-H1.md` |
| Carry BTC (H2) | 5 | 2025-01/2026-11 | 4 episodios, +2,35 % anual, IC80 1,85-6,75 % | `docs/ARCHIVO-H2.md` |
| Momentum cross-sectional (H3) | 5 | 2025-01/2026-11 | PF 0,7046, esperanza -0,0447 R, P&L -30,9 % | `docs/ARCHIVO-H3.md` |
| Pares spot contra BTC (H4) | 5 | 2025-01/2026-11 | PF 0,9235, esperanza -0,0044 R, P&L -2,75 % | `docs/ARCHIVO-H4.md` |
| Price bet with funding bias (H5) | 5 | 2025-01/2026-11 | candidate PF 1.1114, expectation 0.0301 R, top-5 -1.864; raw PF 1.1849 but DSR 0.54 | `docs/ARCHIVO-H5.md` |
| TSMOM long-only in perpetual 20 (H6) | 5 | 2025-01/2026-11 | candidate -40.8%, PF 0.8766; 60 d beats BTC but with worse DD and top-5 -20,400 | `docs/ARCHIVO-H6.md` |
| Taker flow (H7) | 5 | 2025-01/2026-11 | candidate -27.3%, PF 0.9355, top-5 -11,152; no variant passes | `docs/ARCHIVO-H7.md` |
| Funding spread between venues (H8) | 5 | 2025-01/2026-11 | candidate +0.32%, PF 10.46, hope 0.0094 R, 17 episodes/34 ops; no variant reaches 100 ops | `docs/ARCHIVO-H8.md` |
| Basis spot-perp (H9) | 5 | 2025-01/2026-11 | candidate -0.21%, PF 0.1356, hope -0.0047 R, 22 episodes/44 ops; all five variants lose | `docs/ARCHIVO-H9.md` |
| H5 re-made on H10 panel | 3 | 2025-01/2026-10 | engine validated against funding_xs: faithful configuration gives 0.0066 R (failure 7.6×); k=4 passes the simple ones but fails top-5 in each year | `docs/MEDICION-H5-PANEL-H10.md` |

**Total variants measured:** 53. Viability tests are added to these
exploratorias (umbrales de funding, ventanas de momentum) que no llegaron a
pre-registration; They are not used to crown anything, but they inflate the search space.
The DSR of any future hypothesis must declare at least 53 trials, not 5.

## Descartadas antes de medir

| Familia | Variantes declaradas | Estado |
|---|---:|---|
| Cross-sectional carry on the long stretch (H5 extension) | 5 | failed economic screening (80.51 bp compared to 240 bp of its geometry); archived without backtest |

The five H10 variants are frozen in `docs/PRE-REGISTRO-H10.md` and cannot be
they measured. **They are not added to the total**: only the variants that reached
be measured, and economic screening does not produce strategy statistics. The DSR of
any subsequent hypothesis declares **53 trials** —50 previous ones plus the three
re-measurements of H5 on the H10 panel—and not 55: the pre-registration said 55
assuming that H10 would be measured, and it was not measured.

## What the registry already says

- None of the 50 variants pass **all** of the plan hard doors in OOS.
- The best OOS expectation is that of carry (+2.35% annually), but with 4
  episodes; It is not a sample.
- El mejor PF de desarrollo (momentum 14/7, 1,3523) se convierte en 1,0468 en
  OOS; the best PF OOS (carry, 34.33) is degenerate by having only one loser.
- The pattern repeats itself: the gross price disappears when changing regimes and the cost does not
  is the main cause (0.006-0.03 R per operation, well below 0.25 R).
- H5 raw variant passed PF, hope, cost and top-5 in the window
  complete, but fell in DSR (0.54) and in the top-5 of each year. It is the first
  near-success and the best proof that DSR and concentration are not
  decorative. Its mechanism was **price, not carry**: isolated the leg of
  funding, pierde sola (ver `docs/ARCHIVO-H5.md`).
- H6's long-only TSMOM multiplied by 148 in development with DD -89% and
  lost -40.8% on OOS with worse drawdown than BTC. Benchmark gate avoided
  confusing alts beta with an advantage.
- H7 taker flow went from +328.7% in development to -27.3% in OOS
  with PF 0.9355; the cost (0.0075 R) does not explain anything and the only variant that does not
  loses is flat noise. The added order flow does not pay within 3 days in 20 majors.
- H8 funding spread gains +0.32% in OOS with PF 10.46, but only 17
  episodios y 0,0094 R. Bajar la entrada a 8 % sube a 44 episodios y deja
  0.0030R; the problem is frequency and size, not the threshold.
- H9's spot-perp basis loses -0.21% in OOS with PF 0.1356 and 22 episodes.
  The funding per episode (5.56 USD) does not cover the cost (8.75 USD); five o'clock
  variantes pierden y el quintil superior acaba concentrado en BNB.

## Pre-registradas, sin medir

- **H11 — end of panel with fixed position size** (`docs/PRE-REGISTRO-H11.md`,
  2026-11-27): a single configuration, k = 4 per side with fixed notional of
  3,125 USD, cost 10 bp. It counts as **trial 54** as soon as it is measured; the DSR of
  that family is calculated with denominator 54, not 53. It does not enter into the total of
  measured variants while there is no measurement.

## Regla de higiene

Before measuring a new hypothesis, its family and its number of
variants. If the DSR is calculated without this record, the result is not accepted.
Rows are not deleted: an archived hypothesis still counts towards the multiple
testing.
