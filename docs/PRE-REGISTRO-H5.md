# Pre-registration H5 — cross-sectional funding carry

**Date:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** Perpetuals with very high funding are loaded with longs
leveraged and pay to maintain that position; those with low or negative funding
They are loaded with shorts. A long dollar-neutral wallet of seconds and
short of the former charges that premium, if the relative price does not move in
against more than what the funding pays.

## Why would there be an advantage?

Funding is a cash payment between longs and shorts, not a commission. When the
long side becomes saturated, funding rises to compensate the short side for the risk
of squeeze; when the short side becomes saturated, it goes down. The premium exists due to a shortage of
arbitrage capital and retail leverage, and is dollar-neutral: it
does not depend on market beta. The literature documents it (BIS WP 1087;
Franz-Schmeling 2021) and warns of two things that this pre-registration assumes:
the carry level no longer pays and high funding can be a sign of momentum, not
of reversal.

## Data

20 Binance USD-M perpetuals, 2020-01-01/2026-10-31: 141,980 funding payments
(8 h) and 47,255 daily closes. Funding SHA-256 `36956d1c…`, closes
`53c169aa…`. Universe chosen by 2026 liquidity: **survivorship bias
declared**; it does not include delisted perpetuals.

## Exact rules

| Field | Rule |
|---|---|
| Universe by week | symbols with ≥ 90 days of funding and price on date |
| Signal | average of daily funding for the last 7 days, standardized against its 90-day average/deviation |
| Eligibility | at least 10 symbols; if there is less, the previous portfolio is maintained |
| Wallet | long the bottom quintile of signal, short the top, same notional by position |
| Exhibition | 25,000 USD gross (12,500 long / 12,500 short), dollar-neutral |
| Rebalancing | Monday at UTC close; stays for a week |
| Execution | at the close of Monday, with the sign of Sunday |
| Funding | collected/paid at each 8 h event; short receives positive funding |
| Costs | 6 bp per position and side (5 bp taker + 1 bp slippage) |
| Capital | 25,000 USD; no leverage |
| R | 1% of capital ($250) per trade |

## Pre-registered variants (5)

| ID | Quintile | Signal | Rebalancing |
|---|---|---|---|
| **H5-Q20-Z90-W** | 20% | z-score 90 d | weekly |
| H5-Q30-Z90-W | 30% | z-score 90 d | weekly |
| H5-Q20-RAW-W | 20% | 7 d average funding without z | weekly |
| H5-Q20-Z90-D | 20% | z-score 90 d | daily |
| H5-Q20-Z30-W | 20% | z-score 30 d | weekly |

The candidate is the first: quintile, 90-day z-score and weekly rebalancing,
which is the version with the least documented fragility.

## Windows

| Block | Period | Use |
|---|---|---|
| Development | 2020-01-01 / 2025-01-01 | PBO, DSR, stability |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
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

## Mandatory diagnosis: price vs funding

The literature warns that a "carry" can be positive funding offset by
a greater relative price loss. That is why the simulator reports separately
the price P&L, the funding and the costs. If the net depends on the funding
but the relative price outweighs it, it is not accepted as a carry even if the
PF comes out high.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no execution until closing this document.
