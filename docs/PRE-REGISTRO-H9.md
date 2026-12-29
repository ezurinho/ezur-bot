# Pre-registration H9 — spot-perp basis (cash-and-carry)

**Date:** 2026-11-27  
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

**New data:** daily spot prices of 20 Binance alts, which were not used in
H1-H8. The funding and the perpetual already exist, but the signal is the premium
spot-perp, not the level of funding or the price of the perpetual.

## Data and windows

| Block | Period | Use |
|---|---|---|
| warmup | 2023-05-12 / 2023-07-01 | cover 30 day lookbacks |
| Development | 2023-07-01 / 2025-01-01 | PBO, DSR, stability |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sealed, not opened |

- **Assets (20):** BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, LINK, DOT, LTC,
BCH, TRX, ATOM, NEAR, ETC, FIL, UNI, AAVE, SAND. They are the 20 perpetuals of the
H5 panel with USDT spot on Binance.
- **Spot:** daily Binance klines (`data.binance.vision`, market `spot`,
  interval `1d`). UTC close of each day, verified against `.CHECKSUM`
  monthly. It is public and free data.
- **Perpetual:** `data/funding_xs/perp_1d_panel.csv`, already frozen in H5.
- **Funding:** `data/funding_xs/funding_panel.csv`, daily sum of events.
- **Panel window:** 2023-05-12 / 2026-11-01 exclusive. It does not download or
  use anything after 2026-10-31.
- **Hash:** `data/basis/freeze.json` stores SHA-256 of `spot_daily.csv`,
  `perp_daily.csv` and `funding_daily.csv`, row count and coverage by
  asset. The panel is populated **before** running the simulator and does not change
  after seeing results.
- **Alignment:** spot and perpetual use daily candles with the same `open_time`
  (00:00 UTC); their closes are comparable without interpolating. If the close is missing
  for an asset, that asset does not enter that day.

## Exact rules

| Field | Rule |
|---|---|
| Daily basis | `perp_close / spot_close − 1` |
| Daily Funding | sum of the day's funding events (decimal) |
| Signal | average basis and average funding in `L` days, with data up to t-1 |
| Signal coverage | at least 80% non-null days in window `L` |
| Score | `mean_basis + mean_funding`, expected carry per day |
| Annualized | `score × 365` (reporting only) |
| Entry | score ≥ `entry` and the asset in the top quintile (or decile, depending on the variant) |
| Exit | score < `exit`, drop out of top 40%, or `max_hold` met |
| Moment | signal with data up to t-1; execution at the close of t |
| Rebalancing | weekly (Monday) or daily, depending on variant |
| Positions | maximum 4 (Q20) or 2 (Q10), one per asset |
| Size | 25,000 USD gross per variant, divided equally among its maximum positions: Q20 = 6,250 per position (3,125 per leg); Q10 = 12,500 (6,250 per leg) |
| Capital | 25,000 USD; spot paid, perpetual with collateral; no additional leverage |
| Costs | 7 sc per leg and side (6 sc taker/slippage + 1 sc collateral management) |
| Funding | is collected/paid every day; short in perpetual receives positive funding |
| R | 1% of capital = 250 USD |

The two legs open with the same notional and are **not rebalanced daily**; the
delta derivative is second order because the basis is small. a position
open at close t does not accrue funding from t; it starts at t+1. The P&L separates
price, funding and costs. The price is calculated with the spot return minus the
return of the perpetual; funding is added separately.

## Pre-registered variants (5)

| ID | Lookback | Rebalancing | Universe | Entry | Exit | Max. hold |
|---|---:|---|---:|---:|---:|---:|
| **H9-C7-Q20-W-25** | 7d | weekly | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C30-Q20-W-25 | 30d | weekly | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q20-D-25 | 7d | daily | quintile (4) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q10-W-25 | 7d | weekly | decile (2) | 2.5 bp/day | 1.0 bp/day | 28d |
| H9-C7-Q20-W-10 | 7d | weekly | quintile (4) | 1.0 bp/day | 0.5 bp/day | 28d |

The candidate is **H9-C7-Q20-W-25**. The thresholds come from the cost, not the
result: a full trip costs 28 bp (4 sides × 7 bp), so 2.5 bp/day
recover the cost in 11 days and leave margin for 28; 1.0 bp/day is exactly the
equilibrium point at 28 days and serves as a sensitivity test. The lookback of 7
days captures recent carry without reacting to a single day; the weekly reduces
churn; the quintile diversifies between four assets. It was not chosen by P&L.

## Hard gates (those in the plan, unchanged)

| Criterion | Threshold |
|---|---:|
| OOS trades | ≥ 100 |
| PF OOS | > 1.10 |
| OOS expectancy | > 0.05 R |
| Weighted cost | < 0.25 R |
| PBO | ≤ 0.20 |
| DSR | ≥ 0.95 |
| Stress 2× | PF > 1.00 |
| Positive CPCV | > 50 % |
| Random entries | p < 0.05 |
| P&L without top-5 | > 0 |

They are applied in order. If the candidate fails sample, PF, expectancy or top-5,
archive without spending time on PBO/DSR; the file should say so. If it passes the
simple tests, PBO is calculated with the 5 variants, DSR with **50 trials**
simple tests, PBO is calculated with the 5 variants, DSR with **50 trials**
(45 priors + 5 from H9), 2× stress, CPCV, random and benchmark. No threshold is changed

## Robustness controls

- **PBO:** CSCV with 10 blocks on the five daily curves.
- **DSR:** Annualized Sharpe of the candidate against the 50 declared tests.
- **CPCV:** contiguous blocks with 5-day purge; fraction of roads with
  positive net return.
- **Random:** same dates, same number of positions and duration, assets
  chosen at random from those available; 1,000 replicas.
- **Stress:** double the costs (14 bp per leg and side) on the same OOS.
- **Benchmark:** cash (0%) and BTC buy-and-hold; the carry must be positive
  after costs, not only beat BTC.

## Declared biases

- The 20 assets are the largest with spot and perpetual on Binance; does not include
  unlisted tokens. Survival bias favors the test.
- A single venue: there is no risk of transfer between exchanges, but neither
  counterparty diversification. A Binance crash does not appear in the P&L.
- The spot is bought, not borrowed: the strategy does not exploit basis
  negative (short spot / long perp), which would require a loan.
- Margin, short leg liquidation or collateral calls are not modeled. The
  backtest assumes enough pre-positioned collateral.
- The spot close (23:59:59 UTC) and the perpetual close may differ in seconds; the
  daily basis absorbs that noise.
- Funding is added per day, not per event; the exact moment of payment is not
  modeled. The size of 3,125-6,250 USD per leg is small and does not prove capacity.

## Acceptance criteria

Pre-registration in `master` before downloading the panel and measuring; hashed panel;
frozen rules and variants; no execution until closing this document. The
measurement is made on 2026-11-27, filed the same day and updated
`docs/TRIALS.md` to 50 variants. If it fails, H10 (stablecoin on-chain data) remains
as the next family, subject to the quarterly review on 01-08-2027.
