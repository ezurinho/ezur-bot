# Pre-registration H3 — cross-sectional momentum on perpetuals

**Date:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** within liquid perpetuals, the assets with the best return
from the last 2-8 weeks continue to outperform the worst; a long-short
dollar-neutral captures that continuation after costs.

## Why would there be an advantage?

Crypto literature finds continuation of returns to horizons of
1-4 weeks (Liu, Tsyvinski, & Wu, 2022; Liu & Tsyvinski, 2021): attention
limited and staggered adoption mean that news is incorporated slowly,
and the retail flow reinforces the winners. It is an attention risk premium,
not a prophecy: it may disappear when the market matures or when the cost
of rotation exceeds the continuation.

**New data:** This hypothesis does not use the H1/H2 BTC dataset. Use a panel
of 7 Binance USDT perpetuals (BTC, ETH, BNB, XRP, ADA, LTC, LINK), 17,363
daily closes 2020-01-01/2026-10-31, SHA-256 `c31a916a…`. The universe is fixed
by 2020 liquidity, not by the survivors of 2026; even so there is survivorship
bias and it is declared.

## Exact rules

| Field | Rule |
|---|---|
| Universe | 7 USDT perpetuals: BTC, ETH, BNB, XRP, ADA, LTC, LINK |
| Signal | close-to-close return of the last `L` days on the rebalancing date |
| Wallet | long the 2 best, short the 2 worst, equal weighted; dollar-neutral |
| Exposure | 1× gross: 12.5% of capital per leg, 50% long + 50% short |
| Rebalancing | every `H` days (Monday 00:00 UTC), with closing signal day |
| Execution | at the close of the next day (`t+1`), never with the signal price |
| Costs | 7 bp per leg and side: 5 bp taker + 2 bp slippage; charged on turnover |
| Funding | not modeled in the base case; stressed with 2 bp/day on gross |
| Capital | 25,000 USD; no additional leverage, no pyramid |
| Filter | If an asset does not have `L+1` closures, this rebalancing is excluded |

## Pre-registered universe (5 variants)

| ID | L (days) | H (days) | Legs | Role |
|---|---:|---:|---:|---|
| H3-14-7 | 14 | 7 | 2/2 | short lookback |
| **H3-28-7** | **28** | **7** | **2/2** | **a priori candidate** |
| H3-56-7 | 56 | 7 | 2/2 | long lookback |
| H3-28-14 | 28 | 14 | 2/2 | less rotation |
| H3-28-7-3 | 28 | 7 | 3/3 | more diversification |

Candidate H3-28-7 is the median of the literature (4 weeks of training,
1 week of maintenance) and the one that adds the fewest parameters.

## Windows

| Block | Period | Use |
|---|---|---|
| Development | 2020-01-01 / 2025-01-01 | PBO, DSR, stability |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once, frozen rules |
| Holdout | 2026-12-01 / 2027-05-31 | sealed |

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

**Unit of operation:** each open or closed leg in a rebalance counts
as a trade; with 4 legs and 52 rebalances a year there are ~200 a year, very much
over 100 in 22 months. **Unit of R:** 1% of capital ($250); it is declared
because the portfolio has no stop per operation.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no backtest execution until closing this document.
The simulator is deterministic and separate from the command engine; does not touch
`live_enabled` or the holdout.
