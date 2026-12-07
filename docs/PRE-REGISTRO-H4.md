# Pre-registration H4 — spot pair reversal against BTC

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** When an altcoin deviates greatly from its historical relationship with
BTC, spread reverses; a long-short dollar-neutral cobra between the two legs
that reversal after costs.

## Why would there be an advantage?

Spot pairs against BTC share the market factor; what fluctuates is the
relative relationship. If the flow of a particular alt pushes it out of its range
(sector rotation, lists, news), the market maker who takes the other side
demands a liquidity premium and the spread returns. It is not arbitration: the relationship
It can change regime and the temporary stop is the only protection.

**New data:** 6 Binance spot pairs (ETHBTC, BNBBTC, ADABTC, LINKBTC,
LTCBTC, XRPBTC), 10.962 cierres diarios 2020-01-01/2026-10-31, SHA-256
`52c9c96b…` (parsing correction: 2025 files have microseconds). The H3 perpetual panel and the BTC dataset are not used.
H1/H2. Declared survivorship bias: pairs are chosen for liquidity of
2026, although they all existed in 2020.

## Reglas exactas

| Campo | Regla |
|---|---|
| Universo | 6 pares spot contra BTC |
| Signal | z-score of the logarithm of the price of the pair against its mean and deviation of `L` days |
| Entry | `|z| > umbral`: if z>0, short the alt and long BTC; if z<0, the other way around |
| Output | `|z| < 0,5` or 30 calendar days from entry |
| Wallet | 6 pairs, distributed capital; each dollar-neutral pair, 2,083 USD per leg |
| Exhibition | 25,000 USD total gross (1× capital), net 0 |
| Execution | at the close of the day following the signal, never with the signal price |
| Costes | 7 pb por pata y lado: 5 pb taker + 2 pb slippage |
| Funding | not applicable: both legs are spot |
| Capital | 25.000 USD; sin apalancamiento adicional |

## Universo pre-registrado (5 variantes)

| ID | L (days) | Threshold | Paper |
|---|---:|---:|---|
| H4-20-2 | 20 | 2,0 | ventana corta |
| **H4-30-2** | **30** | **2,0** | **candidata a priori** |
| H4-60-2 | 60 | 2,0 | ventana larga |
| H4-30-15 | 30 | 1.5 | more entries |
| H4-30-25 | 30 | 2,5 | menos entradas |

Candidate H4-30-2 uses the classic z-score of 30 days and 2 deviations; I don't know
chosen not because of the result, but because it was the standard for spread reversal.

## Ventanas

| Bloque | Periodo | Uso |
|---|---|---|
| Desarrollo | 2020-01-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once, frozen rules |
| Holdout | 2026-12-01 / 2027-05-31 | sellado |

## Hard doors (those in the plan, unchanged)

| Criterio | Umbral |
|---|---:|
| Operaciones OOS | ≥ 100 |
| PF OOS | > 1,10 |
| Esperanza OOS | > 0,05 R |
| Coste ponderado | < 0,25 R |
| PBO | ≤ 0,20 |
| DSR | ≥ 0,95 |
| Stress 2× | PF > 1.00 |
| CPCV positivos | > 50 % |
| Entradas aleatorias | p < 0,05 |
| P&L sin top-5 | > 0 |

**Operation:** each open or closed leg counts; a complete turn is 4
operations. With ~108 OOS episodes (6 pairs) that is ~432 operations.
**A:** 1% of capital ($250) per trade, declared because the portfolio does not
has stop per operation.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no backtest execution until closing this document.
The simulator is deterministic and separate from the command engine.
