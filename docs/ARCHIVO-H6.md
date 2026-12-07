# Archivo H6 — TSMOM long-only en 20 perpetuos

**Verdict:** archived 2026-11-27. The candidate loses -40.8% in OOS
compared to -18.0% of BTC, with worse drawdown (-68.7% vs -53.0%). The variants
60/90 beat BTC on net, but with worse drawdown and P&L without negative top-5. Is
beta de alts, no una ventaja independiente.

## What was tested

20 perpetuos USD-M, cierres diarios 2020-2026 (47.255 filas, SHA-256
`53c169aa…`). `L` return signal days to Monday close; entrance to
Tuesday close only if the signal is positive; equal-weight or inverse of
volatility; weekly or biweekly rebalancing; 7 sc per position and side. Five
variantes; candidata H6-28-EW. Puerta adicional pre-registrada: batir a BTC
buy-and-hold en neto **y** en drawdown.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variante | Episodios | Neto | PF | Esperanza | DD | Top-5 |
|---|---:|---:|---:|---:|---:|---:|
| **28-EW** | 512 | +14.802,74 % | 3,3898 | 0,7337 R | -89,22 % | +3.640.042 |
| 60-EW | 359 | +2.175,16 % | 3,0854 | 0,9644 R | -93,23 % | +477.970 |
| 90-EW | 292 | +16.003,28 % | 4,4434 | 1,4020 R | -87,88 % | +3.918.435 |
| 28-IV | 512 | +33.155,60 % | 3,8669 | 0,8602 R | -90,59 % | +8.198.129 |
| 28-BI | 384 | +3.181,97 % | 2,7599 | 0,6646 R | -88,35 % | +757.136 |
| BTC B&H | — | +1.199,73 % | — | — | -76,67 % | — |

The development is a beta artifact: an equal-weight basket of 20 alts in
2020-2021 multiplies capital with drawdowns of 90%. It is not an advantage
stable; It is the market with the most volatility.

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variante | Ops | Neto | PF | Esperanza | DD | Top-5 |
|---|---:|---:|---:|---:|---:|---:|
| **28-EW** | 384 | **-40,84 %** | 0,8766 | -0,0497 R | -68,72 % | -22.364,94 |
| 60-EW | 246 | +0,13 % | 1,4720 | 0,1957 R | -61,72 % | -20.400,17 |
| 90-EW | 200 | -21,31 % | 1,3230 | 0,1761 R | -73,04 % | -25.158,07 |
| 28-IV | 384 | -33,77 % | 0,8971 | -0,0359 R | -61,96 % | -18.136,01 |
| 28-BI | 292 | -60,43 % | 0,6240 | -0,2063 R | -75,08 % | -26.466,97 |
| **BTC B&H** | — | **-18,04 %** | — | — | **-52,98 %** | — |

## Puertas (candidata 28-EW)

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 384 | pasa |
| PF OOS | > 1,10 | 0,8766 | **falla** |
| Esperanza OOS | > 0,05 R | -0,0497 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0090 R | pasa |
| P&L sin top-5 | > 0 | -22.364,94 | **falla** |
| Net > BTC B&H | yes | -40.84% ​​vs -18.04% | **glitch** |
| DD < DD of BTC | yes | -68.72% vs -52.98% | **glitch** |
| PBO / DSR / stress / CPCV / random | — | not executed | the candidate already fails |

## The best variant is not enough

H6-60-EW is the only one that beats BTC in net (+0.13% vs -18.04%) and passes PF,
hope and cost. But its drawdown is **worse** than that of BTC (-61.72% vs.
-52.98%), your P&L without the five best operations is **-20,400.17** and is not
They did not run DSR or PBO because the drawdown gate already eliminates it. Beat BTC
In a bear market, staying with more risk is not an advantage.

## Lectura

- The TSMOM long-only works on paper because it buys alts beta in a
  bull market; in OOS 2025-2026 that beta was negative and so was the result.
- The evidence from Han et al. (Sharpe 1.51 net) uses a broad basket of all
  liquid currencies and 2013-2023; It is not replicated with 20 majors in 2025-2026.
- The benchmark gate did its job: without it, +14.802% development
  It would have seemed like a winning strategy.
- The short leg was not tested here; H3 already showed that the cross-sectional momentum
  loses in OOS and that the short leg is the one that suffers.

## Nullity due to permutation (2026-11-27)

`python scripts/permutation_families.py --family H6` baraja los retornos diarios
of each symbol and reconstructs the price (50 permutations, seed 20261127): the
trend disappears and the marginal distribution is preserved, **including drift
of each symbol**. That leaves the null centered at −0.1292 R, so compare
levels is not clean. The correct comparison is the **difference**, which cancels the
drift by construction because the two arms share the same distribution of
market.

| | Esperanza |
|---|---:|
| Observado (28-EW) | −0,0497 R |
| Nulidad, media | −0,1212 R |
| Nulidad, mediana | −0,1292 R |
| Nulidad, p5 / p95 | −0,2161 / −0,0230 R |
| Diferencia observado − nulidad | **+0,0715 R** |

The observed one exceeds **88%** of the permutations: one-sided p **0.14** (with the
correction of +1 out of 50 permutations; the proportion of worst permutations,
0.88, not a p-value). Timing adds about R0.07 per episode—17.9 USD, about
$3,400 across all 192 episodes—versus a random entry with the same
exposure, and **does not reach significance** with 50 permutations. What is clear is that −40.8% is
drift, not an inverted signal: the trend avoids part of the decline and still
pierde.

**Why the drift in the price is not neutralized.** It was tested: subtract the return
arithmetic of each symbol before shuffling leaves zero hope but the price
composite sinks due to variance carryover—median −0.0608 R per episode, 6.8
times the cost of 0.009, reproducible with `--diagnostico-demean 50`—; in
log-returns the artifact is reversed and null wins. Any meaning
manufactures a drift different from the real one, so the test is one of difference and not of
nivel. El veredicto no cambia: pierde 40,8 %, peor que BTC, y
el timing no compensa coste ni beta negativa.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H6.md`.
- Simulador: `server/tsmom.py`; pruebas: `tests/test_tsmom.py`.
- Data: `data/funding_xs/perp_1d_panel.csv` (`53c169aa…` hash).
- Salidas: `data/h6_dev.txt`, `data/h6_val.txt`.
