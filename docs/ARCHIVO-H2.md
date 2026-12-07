# Archivo H2 — carry de funding BTC (delta-neutral)

**Verdict:** Filed 2026-11-27 for the sample door, not the
economy. The carry wins in OOS, but with 4 episodes in 22 months there is no way
to distinguish the premium from luck; the plan requires ≥100 OOS operations and is not
relaja.

## What was tested

Larga spot + corta perpetuo, delta-neutral, nocional constante de 25.000 USD y
2× gross (1× spot, 1× perpetual). Entry when the average of the last `W`
funding payments exceed `umbral`; output when it falls below zero.
Execution in the next 8h payment, at the close of that candle. Round trip cost
vuelta 0,25 % (4 piernas × 5 pb + 5 pb de spread/slippage), estresado a 0,5 % y
1,0 %.

Cinco variantes pre-registradas; candidata H2-21-05 (ventana de 21 pagos, 7
days; threshold 0.005% for 8 h, ~5.5% annually). Pre-registration in
`docs/PRE-REGISTRO-H2.md`.

## Data

| Serie | Fuente | Filas | SHA-256 |
|---|---|---:|---|
| Funding BTCUSDT 8 h | Binance Vision, mensual 2020-01/2026-10 | 7.488 | `35cec5b7…` |
| Perpetuo BTC-USDT-SWAP 1 h | OKX `/market/history-candles` | 59.904 | `1d0b0c67…` |
| Spot BTC 5m | canonical dataset `90d33bd1…` | 718,386 | — |

**Declared limit:** funding is from Binance and prices from OKX. In the month
of overlap (95 payments) the correlation is 0.65 and the mean differs -0.00026 % by
8 h: The proxy is reasonable but it is not the funding that would be charged on OKX. A test
formal on OKX needs your full history, which the public API does not expose further
beyond ~1 month.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variante | Episodios | Neto | Anual | Funding | Basis | Costes |
|---|---:|---:|---:|---:|---:|---:|
| 9 / 0,005 % | 31 | +60,7 % | 12,14 % | 17.114,91 | 7,97 | 1.937,50 |
| **21 / 0,005 %** | **14** | **+64,9 %** | **12,97 %** | **16.936,61** | **154,11** | **875,00** |
| 63 / 0,005 % | 6 | +64,1 % | 12,82 % | 16.443,12 | -38,81 | 375,00 |
| 21 / 0,010 % | 7 | +61,1 % | 12,21 % | 15.713,50 | -1,15 | 437,50 |
| 9 / 0,0025 % | 39 | +59,7 % | 11,93 % | 17.292,05 | 61,88 | 2.437,50 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variante | Episodios | Neto | Anual | Funding | Basis | Costes |
|---|---:|---:|---:|---:|---:|---:|
| 9 / 0,005 % | 7 | +5,32 % | 2,91 % | 1.756,51 | 11,92 | 437,50 |
| **21 / 0,005 %** | **4** | **+4,30 %** | **2,35 %** | **1.320,06** | **5,92** | **250,00** |
| 63 / 0,005 % | 1 | +4,78 % | 2,61 % | 1.247,04 | 9,81 | 62,50 |
| 21 / 0,010 % | 0 | 0,00 % | 0,00 % | 0,00 | 0,00 | 0,00 |
| 9 / 0,0025 % | 11 | +4,88 % | 2,66 % | 1.879,08 | 28,10 | 687,50 |

Candidata: 4 episodios, 3 ganadores, +1.075,98 USD (+4,30 %), 2,35 % anual,
95.5 days on average. Cost stress: 0.5% → +3.30% (1.81% annually); 1.0% →
+1,30 % (0,71 % anual). Bootstrap de episodios (10.000 remuestreos): neto
+4.30%, CI80 [1.85%, 6.75%], p(net ≤ 0) = 0.005. The premium is positive, but
the sample is tiny and the OOS return is less than a Treasury bill.

## Puertas

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 4 | **falla** |
| PF OOS | > 1,10 | 34,33 | pasa (degenerado: 3 ganadores y 1 perdedor) |
| OOS Hope | > 0.05 R | +0.7173 R | happens with R = 1.5% of the notional (declared) |
| Coste ponderado | < 0,25 R | 0,1667 R | pasa |
| P&L without top-5 | > 0 | 0.00 | **glitch** (4 episodes: removing 5 leaves it empty) |
| PBO | ≤ 0,20 | no ejecutado | puerta de muestra fallida |
| DSR | ≥ 0,95 | no ejecutado | puerta de muestra fallida |
| Stress 2× | PF > 1.00 | net +1.81% annually | passes in net, degenerate PF |
| CPCV positivos | > 50 % | no ejecutado | puerta de muestra fallida |
| Entradas aleatorias | p < 0,05 | no ejecutado | puerta de muestra fallida |

## Lectura

- **Premium exists.** The average funding from 2020-2026 is 0.0106% per 8 hours
  (11.6% annually) and 86% of payments are positive. The carry collects that rent
  no direction; The basis contributes little (±154 USD in 5 years).
- **OOS return is too thin.** 2.35% per year before taxes and with
  A single venue does not compensate the operational risk (margin, liquidation of the
  perpetuo, cambio de reglas, retiradas). A 2× costes queda en 1,81 % anual.
- **The sample does not allow conclusion.** 4 episodes are not a sample; the PF of
  34 is an artifact of having only one loser. The door of 100 operations
  It exists precisely so as not to confuse a bonus with a streak.
- **The door frame does not fit with low rotation.** A carry that remains
  months invested cannot produce 100 operations in 22 months. If you want
  estudiar carry en serio, hace falta una puerta propia (episodios ≥ 30,
  historical ≥ 5 years, net > Treasury bill + 2%, top-5 concentration) and a
  OKX funding history, not a Binance proxy. That's a change of plan
  and is not applied without authorization.

## Disclosure

Before freezing the rules, the distribution of funding was measured and tested
windows/thresholds (feasibility study). The 0.005% threshold and window 21
they came out of that study, not from pure conjecture. The 2025-2026 validation is
OOS for the frozen rule, but it is not a pristine experiment: the bias would be
optimistic and yet the return is 2.35% per year.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H2.md`.
- Simulador: `server/carry.py`; pruebas: `tests/test_carry.py`.
- Salidas: `data/h2_dev.txt`, `data/h2_val.txt`.
- Freeze: `data/BTC-USDT-SWAP_1h.freeze.json`,
  `data/funding/BTCUSDT_funding_binance.freeze.json`.
