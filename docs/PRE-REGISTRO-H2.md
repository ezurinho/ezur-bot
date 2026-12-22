# Pre-registration H2 — BTC funding carry (delta-neutral)

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** the positive funding of the BTC perpetual is a premium that it charges
who is short of perpetual and long of spot; after costs and
basis variation, there remains a positive and stable net return.

## Why would there be an advantage?

The perpetual needs to anchor to the spot. When the funding is positive, the
leveraged longs pay shorts to maintain exposure; the carry
delta-neutral collects that income without betting on the direction. It is not arbitration
risk-free: the basis can move, liquidity can be lacking and the venue
can change the rules. It is a service premium (giving the short that the market
needs), not a prediction.

## Estudio de viabilidad (exploratorio, no es un test)

Before freezing rules, the distribution of BTCUSDT funding was measured
(Binance Vision, 2020-01-01/2026-10-31, 7.488 pagos de 8 h, SHA-256
`35cec5b7…`): average 0.0106% per 8 h (11.6% annually), 86.0% positive payments,
median 0.0089%. A carry with a window of 21 payments and a threshold of 0.005% gives 84
tickets and 6.8 years, 75.3% gross and 54.3% net with 0.25% for round trip
(7.95% annually). **This study reported the threshold; the formal test is still
OOS and the rule is frozen here.**

## Reglas exactas

| Campo | Regla |
|---|---|
| Venue | BTC spot + perpetual BTC-USDT-SWAP (OKX for prices; historical Binance funding as declared proxy) |
| Position | Long spot 1× + short perpetual 1×, delta-neutral, gross 2×, net 0 |
| Signal | average of the last `W` funding payments (8 h) > `umbral` → enter; < 0 → exit |
| Execution | in the next funding payment (8h grid), at the close of that 1h candle |
| Funding | is collected/paid in each payment while the position is open, on the notional of the perpetual |
| Costes | 0,25 % por ida y vuelta: 4 piernas × 5 pb + 5 pb de spread/slippage |
| Capital | 25,000 USD; notional 25,000 USD (spot serves as collateral for the short) |
| Basis | It is measured with the closing of spot and perpetual at the entry and exit; the price P&L of the two legs is added |
| Without | additional leverage, no pyramid, no spot shorts, no forced negative funding |

## Universo pre-registrado (5 variantes)

| ID | W (pagos) | Umbral (por 8 h) | Papel |
|---|---:|---:|---|
| H2-9-05 | 9 | 0,005 % | ventana corta |
| **H2-21-05** | **21** | **0,005 %** | **candidata a priori** |
| H2-63-05 | 63 | 0,005 % | ventana larga |
| H2-21-10 | 21 | 0,010 % | umbral alto |
| H2-9-025 | 9 | 0,0025 % | umbral bajo |

The candidate is H2-21-05 for economic reasons: 0.005% for 8 h is ~5.5%
annual, the minimum that amortizes 0.25% of the cost in less than a month; 21 payments
(7 days) they smooth out the noise without reacting to a single payment.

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

**Stated risk:** A low turnover carry does not produce 100 trades in
22 months. With 21 payments and 0.005% ~27 OOS entries are expected, well below
of 100. The gate remains: if it does not arrive, H2 is filed per sample, although
the net is positive. "Operation" is not redefined to disguise the count.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, and no backtest execution until closing this
document. The simulator will be deterministic and separate from the command engine; No
toca `live_enabled` ni el holdout.
