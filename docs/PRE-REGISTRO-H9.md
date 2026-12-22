# Pre-registration H9 — spot-perp basis (cash-and-carry)

**Fecha:** 2026-11-27  
**Status:** frozen before downloading the panel and before measuring.
**Hypothesis:** the perpetual is trading above the spot because the demand for
leverage pays a premium; a long position in spot and short in the perpetual
from the same asset it charges that convergence and the funding, without directional exposure.
The basis is not the funding of H5 nor the spread between venues of H8: it is the price
relative of two instruments from the **same venue**.

## Why would there be an advantage?

The arbitrageur who buys spot and sells the perpetual immobilizes capital in spot,
pays fees and assumes margin and settlement on the short leg. This friction prevents
the basis is closed completely. Chi (2023) finds that the basis factor is the
strongest cross-sectional predictor (t=7.10); the BIS documents an average carry
greater than 10% annualized. The premium is not a price law: it rises when the
Leverage is scarce and is compressed when arbitrage capital arrives.

**Dato nuevo:** precios spot diarios de 20 alts de Binance, que no se usaron en
H1-H8. The funding and the perpetual already exist, but the signal is the premium
spot-perp, not the level of funding or the price of the perpetual.

## Data and windows

| Bloque | Periodo | Uso |
|---|---|---|
| warmup | 2023-05-12 / 2023-07-01 | cover 30 day lookbacks |
| Desarrollo | 2023-07-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sellado, no se abre |

- **Activos (20):** BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, LINK, DOT, LTC,
  BCH, TRX, ATOM, NEAR, ETC, FIL, UNI, AAVE, SAND. They are the perpetual 20 of the panel
  H5 con spot USDT en Binance.
- **Spot:** klines diarias de Binance (`data.binance.vision`, mercado `spot`,
  interval `1d`). UTC close of each day, verified against `.CHECKSUM`
  monthly. It is public and free data.
- **Perpetual:** `data/funding_xs/perp_1d_panel.csv`, already frozen in H5.
- **Funding:** `data/funding_xs/funding_panel.csv`, daily sum of events.
- **Panel window:** 2023-05-12 / 2026-11-01 exclusive. It does not download or
  usa nada posterior al 2026-10-31.
- **Hash:** `data/basis/freeze.json` guarda SHA-256 de `spot_daily.csv`,
  `perp_daily.csv` and `funding_daily.csv`, row count and coverage by
  asset. The panel is populated **before** running the simulator and does not change
  after seeing results.
- **Alignment:** spot and perpetual use daily candles with the same `open_time`
  (00:00 UTC); Their closures are comparable without interpolating. If the closure is missing
  an asset, that asset does not enter that day.

## Reglas exactas

| Campo | Regla |
|---|---|
| Basis diario | `perp_close / spot_close − 1` |
| Daily Funding | sum of the day's funding events (decimal) |
| Signal | average basis and average funding in `L` days, with data up to t-1 |
| Signal coverage | at least 80% non-null days in window `L` |
| Score | `media_basis + media_funding`, expected carry per day |
| Annualized | `score × 365` (reporting only) |
| Entry | score ≥ `entry` and the asset in the top quintile (or decile, depending on the variant) |
| Output | score < `exit`, drop out of top 40%, or `max_hold` met |
| Moment | signal with data up to t-1; execution at the close of t |
| Rebalancing | weekly (Monday) or daily, depending on variant |
| Positions | maximum 4 (Q20) or 2 (Q10), one per asset |
| Size | 25,000 USD gross per variant, divided equally among its maximum positions: Q20 = 6,250 per position (3,125 per leg); Q10 = 12,500 (6,250 per leg) |
| Capital | 25,000 USD; spot paid, perpetual with collateral; no additional leverage |
| Costs | 7 sc per leg and side (6 sc taker/slippage + 1 sc collateral management) |
| Funding | is collected/paid every day; short in perpetual receives positive funding |
| R | 1 % del capital = 250 USD |

The two legs open with the same notional and are **not rebalanced daily**; the
delta derivative is second order because the basis is small. a position
open at closing t does not accrue funding from t; starts at t+1. The P&L separates
price, funding and costs. The price is calculated with the spot return minus the
return of the perpetual; The funding is added separately.

## Variantes pre-registradas (5)

| ID | Lookback | Rebalancing | Universe | Entry | Output | Max. hold |
|---|---:|---|---:|---:|---:|---:|
| **H9-C7-Q20-W-25** | 7d | weekly | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C30-Q20-W-25 | 30d | weekly | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q20-D-25 | 7d | diary | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q10-W-25 | 7d | weekly | decile (2) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q20-W-10 | 7d | weekly | quintile (4) | 1.0 bp/day | 0.5 bp/day | 28d |

The candidate is **H9-C7-Q20-W-25**. The thresholds come from the cost, not the
result: a full trip costs 28 bp (4 sides × 7 bp), so 2.5 bp/day
recover the cost in 11 days and leave margin for 28; 1.0 bp/day is exactly the
equilibrium point at 28 days and serves as a sensitivity test. The lookback of 7
days captures recent carry without reacting to a single day; the weekly reduces
churn; the quintile diversifies between four assets. It was not chosen by P&L.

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

They are applied in order. If the candidate fails sample, PF, hope or top-5,
archive without spending time on PBO/DSR; the file should say so. If you pass the
simple tests, PBO is calculated with the 5 variants, DSR with **50 trials**
(45 priors + 5 from H9), 2× stress, CPCV, random and benchmark. It is not changed
no threshold and no variants added after viewing results.

## Controles de robustez

- **PBO:** CSCV with 10 blocks on the five daily curves.
- **DSR:** Annualized Sharpe of the candidate against the 50 declared tests.
- **CPCV:** contiguous blocks with 5-day purge; fraction of roads with
  retorno neto positivo.
- **Random:** same dates, same number of positions and duration, assets
  chosen at random from those available; 1,000 replicas.
- **Stress:** double the costs (14 bp per leg and side) on the same OOS.
- **Benchmark:** cash (0%) and BTC buy-and-hold; the carry must be positive
  after costs, not only beat BTC.

## Sesgos declarados

- The 20 assets are the largest with spot and perpetual on Binance; does not include
  unlisted tokens. Survival bias favors the test.
- A single venue: there is no risk of transfer between exchanges, but neither
  counterparty diversification. A Binance crash does not appear in the P&L.
- The spot is bought, not borrowed: the strategy does not exploit basis
  negative (short spot / long perp), which would require a loan.
- Margin, short leg liquidation or collateral calls are not modeled. He
  backtest asume colateral suficiente y preposicionado.
- The spot close (23:59:59 UTC) and the perpetual close may differ in seconds; he
  basis diario absorbe ese ruido.
- Funding is added per day, not per event; the exact moment of payment is not
  models. The size of 3,125-6,250 USD per leg is small and does not prove capacity.

## Acceptance criteria

Pre-registration in `master` before downloading the panel and measuring; hashedpanel;
frozen rules and variants; no execution until closing this document. The
measurement is made on 2026-11-27, filed the same day and updated
`docs/TRIALS.md` a 50 variantes. Si falla, H10 (on-chain de stablecoins) queda
as the next family, subject to the quarterly review on 01-08-2027.
