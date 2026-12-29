# Pre-registration H8 — funding spread between venues

**Date:** 2026-11-27  
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** the funding of the same asset differs between venues because the capital
arbitrageur is segmented by counterparty, collateral and latency risk. A
delta-neutral position, long the venue with low funding and short the venue with
high funding, charges that difference after costs.

## Why would there be an advantage?

Funding is the price that leveraged traders pay for each book. If two venues
liquidate the same asset with different premiums, an arbitrageur with capital in both
you can collect the difference without directional exposure. The premium persists because
transferring collateral between venues takes time, costs and adds counterparty risk; it
is not a single pricing law. Lau (2026, SSRN 6993978) finds 14.7% annualized
in 2024 and 4.6% in 2025 with HAC t 4-8 and 4-5 walk-forward folds.

**New data:** funding and prices of the same asset on **Binance and Hyperliquid**,
not another pricing/funding transformation of a single venue.

## Data and windows

| Block | Period | Use |
|---|---|---|
| warmup | 2023-05-12 / 2023-07-01 | cover 30 day lookbacks |
| Development | 2023-07-01 / 2025-01-01 | PBO, DSR, stability |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sealed, not opened |

- **Assets:** BTC, ETH, SOL, XRP, DOGE.
- **Venues:** Binance USD-M (`BTCUSDT`) and Hyperliquid (`BTC`).
- **Funding:** UTC daily sum of the events of each venue. Hyperliquid pays every
  hour; Binance every 8 hours. Event rates and daily aggregates are saved.
- **Prices:** UTC daily closing of each venue. If the entrance closure is missing or
  output, that position is not opened/closed.
- **Bybit:** excluded by geo-blocking from its API; it is not avoided.
- **OKX:** downloaded and excluded before measuring: its public API only keeps 67
  funding days (2026-08-26/2026-10-31). A partial section is not used.
- **Hash:** `data/funding_spread/freeze.json` saves SHA-256 of the CSV and the
  event count. Funding `6dec74d1…`, prices `e594cd7e…`, events
  `1169e72f…`. The panel has 168,144 events, 12,653 daily funding queues and
  12,690 closures. It is completed before running the simulator; the rules of this
  document do not change afterwards.

## Coverage amendment (before measuring)

The original pre-registration provided for three venues. When checking coverage, OKX
turned out to be unusable for 2023-2026: its public endpoint returns only 67 days and
a direct query to 2025 returns empty. It is excluded **before running the
simulator and without having seen P&L**. The hypothesis, the rules, the five variants
and the gates do not change; the panel used is Binance + Hyperliquid. The evidence
from Lau compares Hyperliquid against Binance/Bybit, so the Binance-HL pair follows
being the core of the hypothesis, with less venue diversification.

## Exact rules

| Field | Rule |
|---|---|
| Signal | moving average of daily funding per venue in `L` days |
| Signal coverage | at least 80% non-null days in window `L` |
| Spread | `(max(mean) - min(mean)) * 365`, annualized |
| Entry | spread ≥ `entry`; long at the minimum average venue, short at the maximum |
| Exit | spread < `exit`, extreme venue change, or `max_hold` reached |
| Moment | signal with funding up to t-1; execution at the close of t |
| Rebalancing | weekly (Monday) or daily, depending on variant |
| Size | 25,000 USD gross; 5,000 USD per asset (2,500 per leg); in BTC-only, 25,000 USD in BTC |
| Positions | maximum one per asset, maximum five |
| Capital | 25,000 USD; no leverage; pre-positioned collateral |
| Costs | 7 bp per leg and side (6 bp taker/slippage + 1 bp transfer/collateral) |
| Funding | collected/paid at each event; short receives positive funding |
| R | 1% of capital = 250 USD |

The sum of funding is done on real events, not on an interpolation. The
P&L separates price, funding and costs. A position open at closing t does not accrue
funding from t; it starts at t+1.

## Pre-registered variants (5)

| ID | Lookback | Rebalancing | Entry | Exit | Universe | Max. hold |
|---|---:|---|---:|---:|---|---:|
| **H8-S7-W-12** | 7d | weekly | 12% | 3% | 5 assets | 4 weeks |
| H8-S30-W-12 | 30d | weekly | 12% | 3% | 5 assets | 4 weeks |
| H8-S7-D-12 | 7d | daily | 12% | 3% | 5 assets | 4 weeks |
| H8-S7-W-8 | 7d | weekly | 8% | 3% | 5 assets | 4 weeks |
| H8-BTC-W-12 | 7d | weekly | 12% | 3% | only BTC | 4 weeks |

The candidate is **H8-S7-W-12**: 7 days capture the recent funding without reacting
a single payment; weekly rebalancing reduces costs; 12% is the midpoint of the
range 10-15% of the literature. It was not chosen based on results.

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

They are applied in order. If the candidate fails PF, expectancy or top-5, it is archived without
spending time on PBO/DSR; the file should say so. If it passes the simple tests, it will
calculate PBO with the 5 variants, DSR with **45 trials** (40 previous + 5 of H8),
2× stress, CPCV, random and benchmark. No threshold is changed.

## Robustness controls

- **PBO:** CSCV with 10 blocks on the five daily curves.
- **DSR:** Annualized Sharpe of the candidate against the 45 declared tests.
- **CPCV:** contiguous blocks with 5-day purge; the fraction of
paths with positive net return.
- **Random:** same dates, same number of positions and duration, pairs of
  venues chosen at random from those available; 1,000 replicas.
- **Stress:** double the costs (14 bp per leg and side) on the same OOS.
- **Benchmark:** cash (0%) and BTC buy-and-hold; the carry must be positive
  after costs, not only beat BTC.

## Declared biases

- The five assets are the largest and most liquid from 2023-2026; does not include venues or
  unlisted tokens. Survival bias favors the test.
- Only two venues: the spread is a single pair per asset, without choice
cross-sectional of venues. The result depends on Binance and Hyperliquid, not
on a three-exchange consensus.
- Hyperliquid has less depth outside of BTC/ETH; the size of 5,000 USD per
  asset is small, but does not demonstrate institutional capacity.
- Risk of bankruptcy, withdrawal freeze or rule change is not modeled
  funding of a venue. It is a qualitative risk, not a backtest number.
- Prices for each venue may differ; the price P&L includes it, but the
model does not execute transfers or call margin.
- Hyperliquid funding is hourly and Binance funding is 8 hours; the daily sum
  align the cash, not the exact moment of payment. OKX is out due to coverage.

## Acceptance criteria

Pre-registration in `master` before implementing and measuring; hashed panel; rules and
frozen variants; no execution until closing this document. The measure is
made on 2026-11-27, archived the same day and updated `docs/TRIALS.md` to 45
variants. If it fails, H9 (basis spot-perp) is the next family.
