# File H5 — price bet with funding bias

*Pre-registered as “carry cross-sectional funding”. The label changed to
measure nullity; the verdict and the figures no.*

**Verdict:** archived 2026-11-27. Pre-registered candidate fails
hope and concentration top-5. A secondary variant (gross funding, without
z-score) passes simple gates in full window, but **fails DSR
(0.54 with 30 trials) and the top-5 in each subperiod**, and its P&L is more price
que funding. No se despliega.

## What was tested

20 perpetuos USD-M, 141.980 pagos de funding y 47.255 cierres diarios
2020-2026 (SHA-256 funding `36956d1c…`, cierres `53c169aa…`). Cada lunes se
ordered by the 7-day average funding (90-day z-score or raw level),
long bottom quintile, short top quintile, dollar-neutral, $25,000
gross, 6 bp per position and side. Five variants; candidate H5-Q20-Z90-W.

Declared bias: the 20 symbols are the liquids of 2026; does not include
perpetual delistings. The result is biased in favor, not against.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variante | Episodios | Neto | PF | Esperanza | DD | Precio | Funding | Top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Q20-Z90-W** | 1.109 | +10,74 % | 1,0334 | 0,0141 R | -63,06 % | +7.052,86 | +5.105,83 | -18.945,88 |
| Q30-Z90-W | 1.375 | -11,09 % | 1,0099 | 0,0032 R | -43,70 % | +295,01 | +5.476,10 | -17.590,92 |
| Q20-RAW-W | 845 | +148,20 % | 1,1386 | 0,0665 R | -44,45 % | +17.916,05 | +13.486,85 | +11.726,30 |
| Q20-Z90-D | 2.159 | +358,11 % | 1,1592 | 0,0400 R | -58,75 % | +41.471,88 | +10.123,93 | +66.659,64 |
| Q20-Z30-W | 1.324 | -48,94 % | 0,9729 | -0,0116 R | -66,90 % | -7.363,99 | +4.976,95 | -31.646,59 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variante | Ops | Neto | PF | Esperanza | DD | Precio | Funding | Top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Q20-Z90-W** | 800 | +24,35 % | 1,1114 | 0,0301 R | -18,77 % | +6.672,63 | +856,80 | **-1.863,63** |
| Q30-Z90-W | 1.020 | +23,90 % | 1,1146 | 0,0225 R | -18,87 % | +6.423,42 | +591,11 | -207,63 |
| Q20-RAW-W | 636 | +36,25 % | 1,1849 | 0,0525 R | -11,14 % | +7.092,37 | +2.442,63 | +3.525,60 |
| Q20-Z90-D | 1.872 | -1,19 % | 1,0050 | 0,0009 R | -24,36 % | +2.843,14 | +1.075,04 | -7.629,97 |
| Q20-Z30-W | 1.030 | -0,18 % | 1,0122 | 0,0032 R | -19,21 % | +2.261,28 | +496,24 | -7.492,98 |

## Puertas (candidata Q20-Z90-W)

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 800 | pasa |
| PF OOS | > 1,10 | 1,1114 | pasa |
| Esperanza OOS | > 0,05 R | 0,0301 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0075 R | pasa |
| P&L sin top-5 | > 0 | -1.863,63 | **falla** |
| PBO | ≤ 0.20 | not executed | the candidate already fails |
| DSR | ≥ 0.95 | not executed | the candidate already fails |

## La variante que casi pasa: Q20-RAW-W

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 636 | pasa |
| PF OOS | > 1,10 | 1,1849 | pasa |
| Esperanza OOS | > 0,05 R | 0,0525 R | pasa |
| Coste ponderado | < 0,25 R | 0,0075 R | pasa |
| P&L sin top-5 | > 0 | +3.525,60 | pasa |
| **DSR (30 ensayos)** | ≥ 0,95 | **0,5402** | **falla** |
| DSR (5 variantes) | ≥ 0,95 | 0,7637 | **falla** |
| Stress 2× | PF > 1.00 | PF 1.1566; hope 0.0450 R | PF passes, it touches hope |
| Top-5 por subperiodo | > 0 | 2025: -1.871,67; 2026: -3.657,15 | **falla** |
| PBO | ≤ 0,20 | no ejecutado | — |
| CPCV / entradas aleatorias | — | no ejecutado | — |

**Why it is not accepted:** It was chosen after seeing the results (5 variants,
all declared), its DSR does not reach either 0.95 or 0.76, and in each year for
Separately, the P&L without the five best operations is negative. +36% of the
Full window depends on the best trades of 2025 and 2026 falling
in the same sample; It is not a stable premium.

## Price vs funding diagnosis

The literature warns that a "carry" can be positive funding offset by
a relative price loss. Here it is the other way around: funding provides
+2,442.63 USD and the price +7,092.37 USD in the raw variant; in the candidate, the
funding only +856.80 USD vs. +6,672.63 USD price. **It is not a carry: it is
a momentum long-short disguised as funding sorting.** That explains
that works in the entire window and is broken by subperiods.

## Lectura

- The pre-registered candidate fails two doors: there is no hypothesis to file
  con honores.
- The raw variant is the first laboratory result that passes PF,
  hope, cost and top-5 in OOS, and yet **not deployable**: DSR 0.54 and
  concentration per year. The protocol worked.
- Funding is not the source of the return; the relative price yes. If you want
  studying momentum of alts is another hypothesis, not a carry.
- Survivorship bias: 20 living names. The correction probably gets worse
  The result does not improve it.

## Nullity due to permutation (2026-11-27, after archiving)

The test that already had the screening (`scripts/engine_validation.py`,
50 permutations of funding per symbol, OOS window 2025-01/2026-11).

| | Esperanza |
|---|---:|
| Observado (Q20-Z90-W) | **+0,0301 R** |
| Nulidad: mediana | −0,0034 R |
| Nulidad: p95 | +0,0326 R |
| Nullity: maximum of 50 | +0.0676 R |
| Percentil del observado | **94** (p = 0,0784) |

**The result does not survive.** Four out of fifty funding shuffles
produce an equal or better expectation, and the p95 of the null (+0.0326) is about
above the observed (+0.0301). It is not distinguishable from noise.

**And the reason is what the price diagnosis already pointed out.** Isolating the leg
of funding—constant prices, same funding and same costs—the result is
**−643.20 USD, −0.0032 R, PF 0.6301**: carry alone **does not cover the
costs**, which are 1,500 USD. The net of the motor is **6,086.46 USD** (daily curve
composite); The sum of legs, 6,029.43, comes entirely from the price
(+6,672.63), because the carry contributes 856.80 and the costs subtract 1,500.

Consequence: H5 was not a carry with price exposure; it was a **bet
transversal price** with a funding bias, and the bias did not pay. The file is
refuerza y la etiqueta cambia.

Engine canaries: the sign of a rebalancing day does not change when poisoning your
row (difference 0.0), the next day yes (2.33), and the closed episodes
before the poison they are identical down to the penny ($1,626.79).

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H5.md`.
- Simulador: `server/funding_xs.py`; pruebas: `tests/test_funding_xs.py`.
- Data: `data/funding_xs/funding_panel.csv`, `perp_1d_panel.csv` and `freeze.json`.
- Salidas: `data/h5_dev.txt`, `data/h5_val.txt`.
