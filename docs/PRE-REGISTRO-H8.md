# Pre-registration H8 — funding spread between venues

**Fecha:** 2026-11-27  
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** the funding of the same asset differs between venues because the capital
arbitrageur is segmented by counterparty, collateral and latency risk. A
delta-neutral position, long the venue with low funding and short the venue with
high funding, charges that difference after costs.

## Why would there be an advantage?

Funding is the price that those leveraged pay for each book. Yes two venues
liquidate the same asset with different premiums, an arbitrageur with capital in both
you can collect the difference without directional exposure. The premium persists because
transferring collateral between venues takes time, costs and adds counterparty risk; No
It is a unique pricing law. Lau (2026, SSRN 6993978) finds 14.7% annualized
en 2024 y 4,6 % en 2025 con t HAC 4-8 y 4-5 folds walk-forward.

**New data:** funding and prices of the same asset on **Binance and Hyperliquid**,
not another pricing/funding transformation of a single venue.

## Data and windows

| Bloque | Periodo | Uso |
|---|---|---|
| warmup | 2023-05-12 / 2023-07-01 | cover 30 day lookbacks |
| Desarrollo | 2023-07-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sellado, no se abre |

- **Activos:** BTC, ETH, SOL, XRP, DOGE.
- **Venues:** Binance USD-M (`BTCUSDT`) y Hyperliquid (`BTC`).
- **Funding:** UTC daily sum of the events of each venue. Hyperliquid pays every
  hour; Binance every 8 hours. Event rates and daily aggregates are saved.
- **Prices:** UTC daily closing of each venue. If the entrance closure is missing or
  output, that position is not opened/closed.
- **Bybit:** excluded by geo-blocking from its API; it is not avoided.
- **OKX:** downloaded and excluded before measuring: your public API only keeps 67
  funding days (2026-08-26/2026-10-31). A partial section is not used.
- **Hash:** `data/funding_spread/freeze.json` saves SHA-256 of the CSV and the
  conteo de eventos. Funding `6dec74d1…`, precios `e594cd7e…`, eventos
  `1169e72f…`. The panel has 168,144 events, 12,653 daily funding queues and
  12,690 closures. It is completed before running the simulator; the rules of this
  document do not change afterwards.

## Enmienda de cobertura (previa a la medida)

The original pre-registration provided for three venues. When checking coverage, OKX
turned out to be unusable for 2023-2026: your public endpoint returns only 67 days and
a direct query to 2025 returns empty. Excludes **before running the
simulator and without having seen P&L**. The hypothesis, the rules, the five variants
and the doors do not change; The panel used is Binance + Hyperliquid. The evidence
de Lau compares Hyperliquid against Binance/Bybit, so Binance-HL pair follows
being the core of the hypothesis, with less venue diversification.

## Reglas exactas

| Campo | Regla |
|---|---|
| Signal | moving average of daily funding per venue in `L` days |
| Signal coverage | at least 80% non-null days in window `L` |
| Spread | `(max(media) - min(media)) * 365`, annualized |
| Entry | spread ≥ `entry`; long at the minimum average venue, short at the maximum |
| Salida | spread < `exit`, cambio de venue extremo, o `max_hold` cumplido |
| Moment | signal with funding up to t-1; execution at the close of t |
| Rebalancing | weekly (Monday) or daily, depending on variant |
| Size | 25,000 USD gross; 5,000 USD per asset (2,500 per leg); in BTC-only, 25,000 USD in BTC |
| Positions | maximum one per asset, maximum five |
| Capital | 25.000 USD; sin apalancamiento; colateral preposicionado |
| Costes | 7 pb por pata y lado (6 pb taker/slippage + 1 pb transferencia/colateral) |
| Funding | se cobra/paga cada evento; corto recibe funding positivo |
| R | 1 % del capital = 250 USD |

The sum of funding is done on real events, not on an interpolation. He
P&L separates price, funding and costs. A position open at closing t does not accrue
el funding de t; empieza en t+1.

## Variantes pre-registradas (5)

| ID | Lookback | Rebalancing | Entry | Output | Universe | Max. hold |
|---|---:|---|---:|---:|---|---:|
| **H8-S7-W-12** | 7d | weekly | 12% | 3% | 5 assets | 4 weeks |
| H8-S30-W-12 | 30d | weekly | 12% | 3% | 5 assets | 4 weeks |
| H8-S7-D-12 | 7d | diary | 12% | 3% | 5 assets | 4 weeks |
| H8-S7-W-8 | 7d | weekly | 8% | 3% | 5 assets | 4 weeks |
| H8-BTC-W-12 | 7d | weekly | 12% | 3% | only BTC | 4 weeks |

The candidate is **H8-S7-W-12**: 7 days they capture the recent funding without reacting
a single payment; weekly rebalancing reduces costs; 12% is the midpoint of the
range 10-15% of the literature. It was not chosen based on results.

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

They are applied in order. If the candidate fails PF, hope or top-5, it is archived without
spend time on PBO/DSR; the file should say so. If you pass the simple tests, you will
They calculate PBO with the 5 variants, DSR with **45 trials** (40 previous + 5 of H8),
2× stress, CPCV, random and benchmark. No threshold is changed.

## Controles de robustez

- **PBO:** CSCV with 10 blocks on the five daily curves.
- **DSR:** Annualized Sharpe of the candidate against the 45 declared tests.
- **CPCV:** contiguous blocks with 5-day purge; the fraction of
  caminos con retorno neto positivo.
- **Random:** same dates, same number of positions and duration, pairs of
  venues chosen at random from those available; 1,000 replicas.
- **Stress:** double the costs (14 bp per leg and side) on the same OOS.
- **Benchmark:** cash (0%) and BTC buy-and-hold; the carry must be positive
  after costs, not only beat BTC.

## Sesgos declarados

- The five assets are the largest and most liquid from 2023-2026; does not include venues or
  unlisted tokens. Survival bias favors the test.
- Only two venues: the spread is a single pair per asset, without choice
  cross-sectional de venues. El resultado depende de Binance y Hyperliquid, no
  de un consenso de tres bolsas.
- Hyperliquid has less depth outside of BTC/ETH; the size of 5,000 USD per
  asset is small, but does not demonstrate institutional capacity.
- Risk of bankruptcy, withdrawal freeze or rule change is not modeled
  funding of a venue. It is a qualitative risk, not a backtest number.
- Prices for each venue may differ; the price P&L includes it, but the
  modelo no ejecuta transferencias ni llama a margen.
- Hyperliquid funding is hourly and Binance funding is 8 hours; the daily sum
  align the cash, not the exact moment of payment. OKX is out due to coverage.

## Acceptance criteria

Pre-registration in `master` before implementing and measuring; hashed panel; rules and
frozen variants; no execution until closing this document. The measure is
ago 2026-11-27, archived the same day and updated `docs/TRIALS.md` to 45
variants. If it fails, H9 (basis spot-perp) is the next family.
