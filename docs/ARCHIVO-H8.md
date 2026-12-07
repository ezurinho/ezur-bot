# File H8 — funding spread between venues

**Verdict:** archived on 2026-11-27, the same day of the measure. The candidate
wins in OOS, but **does not pass the sample or hope gate**: 17
episodes (34 operations) and 0.0094 R, compared to 100 operations and 0.05 R. The
spread exists, but in 2025-2026 it is too rare and too small after
costes. No se abre el holdout.

## What was tested

BTC, ETH, SOL, XRP and DOGE; the same asset on **Binance USD-M and Hyperliquid**.
Funding diario sumado por venue (8 h en Binance, 1 h en Hyperliquid), precios de
closure of each venue, signal with the average of 7 or 30 days until t-1, execution at
close t. Long on the cheap venue, short on the expensive, delta-neutral, $25,000
gross (5,000 per asset; 2,500 per leg). Output with spread < 3%, torque change
extreme or 28 days. Cost 7 sc per leg and side (6 sc taker/slippage + 1 sc
transferencia/colateral). Cinco variantes; candidata **H8-S7-W-12**.

**Datos:** 168.144 eventos de funding, 12.653 filas diarias y 12.690 cierres,
2023-05-12/2026-10-31. SHA-256 funding `6dec74d1…`, precios `e594cd7e…`, eventos
`1169e72f…`. OKX was excluded before measuring because its public API only keeps 67
days; Bybit is region locked. The final panel is Binance + Hyperliquid.

## Development (2023-07-01 / 2025-01-01, 1.5 years)

| Variant | Episodes | Ops | Net | PF | Hope | DD | Price | Funding | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **S7-W-12** | 63 | 126 | +6,29 % | 17,52 | 0,0485 R | −0,13 % | +43,63 | +1.924,07 | +1.015,00 |
| S30-W-12 | 51 | 102 | +5,06 % | 11,64 | 0,0484 R | −0,20 % | −29,92 | +1.621,21 | +760,87 |
| S7-D-12 | 78 | 156 | +7,53 % | 22,24 | 0,0465 R | −0,13 % | +26,64 | +2.334,73 | +1.285,71 |
| S7-W-8 | 75 | 150 | +6,58 % | 11,61 | 0,0425 R | −0,18 % | +51,97 | +2.067,18 | +1.078,43 |
| BTC-W-12 | 14 | 28 | +4,16 % | 17,51 | 0,1455 R | −0,36 % | +41,63 | +1.467,14 | +237,76 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variant | Episodes | Ops | Net | PF | Hope | DD | Price | Funding | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **S7-W-12** | **17** | **34** | **+0,32 %** | **10,46** | **0,0094 R** | −0,07 % | +19,20 | +179,90 | +18,85 |
| S30-W-12 | 8 | 16 | +0,14 % | 3,93 | 0,0087 R | −0,10 % | +7,48 | +83,15 | −7,94 |
| S7-D-12 | 26 | 52 | +0,35 % | 2,71 | 0,0066 R | −0,13 % | +23,45 | +244,83 | +11,83 |
| S7-W-8 | 44 | 88 | +0,26 % | 1,55 | 0,0030 R | −0,23 % | +2,96 | +371,14 | −15,16 |
| BTC-W-12 | 3 | 6 | +0,31 % | sin perdedores | 0,0513 R | −0,20 % | +4,37 | +177,61 | −0,03 |

The candidate has 14 winners and 3 losers. All entries are long in
Binance y cortas en Hyperliquid, salvo dos reversiones (XRP abril 2025 y DOGE
octubre 2025). El spread de entrada va de 12,2 % a 41,7 % anualizado.

## Puertas (candidata S7-W-12)

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 34 | **falla** |
| PF OOS | > 1,10 | 10,46 | pasa |
| Esperanza OOS | > 0,05 R | 0,0094 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0140 R | pasa |
| P&L sin top-5 | > 0 | +18,85 | pasa |
| PBO | ≤ 0.20 | not executed | the sample already fails |
| DSR | ≥ 0.95 | not executed | the sample already fails |
| Stress 2× | PF > 1.00 | not executed | the sample already fails |
| CPCV / random | — | not executed | the sample already fails |

No PBO, DSR, stress, CPCV, or random were run: the sample gate and the
of hope fail sooner. The threshold was not lowered nor were variants added to
rescatarla.

## Lectura

- **The Hyperliquid spread exists, but it does not scale.** In development there were 63
  episodes; in 2025-2026 only 17. The compression that Talos anticipated is real:
  The annualized 12% is rarely crossed, and when it is crossed, the net funding is
  de unos 10 USD por episodio.
- **The cost eats up almost everything:** +179.90 USD in funding and +19.20 in price
  against 119 USD costs. The net is +$80.17 over 1.83 years, 0.18% annually.
  It's positive, but it's not an exploitable premium at this size.
- **Lowering the threshold to 8% doesn't fix anything:** it doubles the episodes (44) but the
  hope falls to 0.0030 R and the P&L without top-5 is negative. Neither does the newspaper: 26
  episodios, 0,0066 R. No se prueba un 5 % ni un 6 %.
- **The BTC-only variant has no sample:** 3 episodes and 6 operations. His
  high hope is noise from three operations.
- **High PF is misleading:** 14 winners and 3 losers with average profits
  tiny. The PF does not measure the lack of opportunities; the sample door does.
- **Not a price issue:** the price P&L is +19.20 USD; funding is
  the source, but its magnitude does not compensate for the friction and low frequency.
- **The holdout remains sealed.** Not used 2026-11-01/2027-05-31.

## Nullity due to permutation (2026-11-27)

`python scripts/permutation_families.py --family H8` shuffles the funding of each
(active, venue) in time (50 permutations, seed 20261127). prices,
execution and costs remain real; the only thing that is broken is the relationship between
signal and the spread that is later charged.

| | Esperanza |
|---|---:|
| Observado (S7-W-12) | +0,0094 R |
| Nulidad, mediana | −0,0036 R |
| Nulidad, p5 / p95 | −0,0076 / −0,0006 R |

The observed outperforms **all 50** permutations: two-tailed p 0.020, the minimum
achievable with 50. The spread signal **does distinguish from the noise** —unlike
in H7—and that specifies the verdict rather than changing it: the problem is not that the
spread does not exist, it appears 17 times in 95 weeks and pays 0.0094 R when the
door requires 100 operations and 0.05 R. With 17 episodes the permutation does not give
power—conditions on the episodes that occurred—so it supports the direction
of the signal, not its economic significance.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H8.md`.
- Design revision: `docs/REVISION-DISENO-H8.md`.
- Simulador: `server/funding_spread.py`; pruebas: `tests/test_funding_spread.py`.
- Data: `data/funding_spread/` with `freeze.json` and hashes.
- Salidas: `data/h8_dev.txt`, `data/h8_val.txt`.
- Next: H9 (spot-perp basis) according to `docs/PLAN-2027.md`; is not measured in this
  session.
