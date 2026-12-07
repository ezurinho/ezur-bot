#H4 file — spot pair reversal against BTC

**Verdict:** archived 2026-11-27. All five variants lose in OOS
(PF 0.87-0.95); spreads against BTC do not revert to 30 days, they tend.

## What was tested

6 pares spot (ETHBTC, BNBBTC, ADABTC, LINKBTC, LTCBTC, XRPBTC), 14.976 cierres
journals 2020-2026 (SHA-256 `52c9c96b…`). z-score of the logarithm of the pair against its
mean/deviation of `L` days; input with `|z| > umbral`, output with `|z| < 0,5`
or 30 days; dollar-neutral, USD 25,000 gross distributed, execution at closing
the next day, 7 sc per leg and side. Five variants; candidate H4-30-2.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variante | Episodios | Ops | Neto | CAGR | PF | DD | P&L sin top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20/2,0 | 367 | 1.468 | -55,18 % | -14,82 % | 0,5895 | -57,23 % | -20.362,80 |
| **30/2,0** | **307** | **1.228** | **-48,11 %** | **-12,29 %** | **0,5739** | **-51,25 %** | **-16.571,73** |
| 60/2,0 | 192 | 768 | -36,45 % | -8,66 % | 0,6253 | -42,09 % | -12.029,87 |
| 30/1,5 | 426 | 1.704 | -57,05 % | -15,55 % | 0,5941 | -59,15 % | -18.898,86 |
| 30/2,5 | 188 | 752 | -47,00 % | -11,92 % | 0,4678 | -49,27 % | -14.959,45 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variante | Episodios | Ops | Neto | CAGR | PF | DD | P&L sin top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20/2,0 | 144 | 576 | -3,90 % | -2,15 % | 0,8848 | -14,19 % | -2.413,48 |
| **30/2,0** | **111** | **444** | **-2,75 %** | **-1,51 %** | **0,9235** | **-15,02 %** | **-1.856,74** |
| 60/2,0 | 66 | 264 | -2,60 % | -1,43 % | 0,8940 | -10,43 % | -2.367,65 |
| 30/1,5 | 168 | 672 | -2,97 % | -1,63 % | 0,9496 | -18,17 % | -2.407,74 |
| 30/2,5 | 68 | 272 | -2,76 % | -1,52 % | 0,8708 | -13,77 % | -1.789,00 |

## Puertas (candidata)

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 444 | pasa |
| PF OOS | > 1,10 | 0,9235 | **falla** |
| Esperanza OOS | > 0,05 R | -0,0044 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0058 R | pasa |
| P&L sin top-5 | > 0 | -1.856,74 | **falla** |
| PBO | ≤ 0,20 | no ejecutado | PF OOS ya falla |
| DSR | ≥ 0,95 | no ejecutado | PF OOS ya falla |
| Stress 2× | PF > 1.00 | not executed | PF OOS already fails |
| CPCV positivos | > 50 % | no ejecutado | PF OOS ya falla |
| Entradas aleatorias | p < 0,05 | no ejecutado | PF OOS ya falla |

## Lectura

- **There is no 30-day reversal.** The spread against BTC continues its trend; he
  z-score de 2 desviaciones no marca un exceso que vuelva, marca el comienzo de
  a rotation. It is consistent with H3: in this period the relative momentum
  works better than rollback, and still H3 lost in OOS.
- **The cost does not explain anything.** 0.0058 R per operation; the gross is already negative.
- **The development loss is large** (-48% with DD -51%), so it is not a
  case of "almost": the rule was wrong in the design period, not just outside of
  muestra.
- **Biases:** peer survival, execution at daily close, absence
  of funding (the two legs are spot, so it does not apply). The three would push the
  resultado hacia arriba, no hacia abajo.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H4.md`.
- Simulador: `server/pairs.py`; pruebas: `tests/test_pairs.py`.
- Panel: `data/pairs/spot_pairs_1d.csv` (hash `52c9c96b…`).
- Salidas: `data/h4_dev.txt`, `data/h4_val.txt`.
