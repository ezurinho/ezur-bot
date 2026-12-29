# Pre-registration H4 — spot pair reversal against BTC

**Date:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** When an altcoin deviates greatly from its historical relationship with
BTC, spread reverses; a long-short dollar-neutral captures between the two legs
that reversal after costs.

## Why would there be an advantage?

Spot pairs against BTC share the market factor; what fluctuates is the
relative relationship. If the flow of a particular alt pushes it out of its range
(sector rotation, lists, news), the market maker who takes the other side
demands a liquidity premium and the spread returns. It is not arbitrage: the relationship
can change regime and the time stop is the only protection.

**New data:** 6 Binance spot pairs (ETHBTC, BNBBTC, ADABTC, LINKBTC,
LTCBTC, XRPBTC), 10,962 daily closes 2020-01-01/2026-10-31, SHA-256
`52c9c96b…` (parsing correction: 2025 files have microseconds). The H3 perpetual panel and the BTC dataset are not used.
H1/H2 are not used. Declared survivorship bias: pairs are chosen for liquidity of
2026, although they all existed in 2020.

## Exact rules

| Field | Rule |
|---|---|
| Universe | 6 spot pairs against BTC |
| Signal | z-score of the logarithm of the price of the pair against its mean and deviation of `L` days |
| Entry | `|z| > umbral`: if z>0, short the alt and long BTC; if z<0, the other way around |
| Exit | `|z| < 0.5` or 30 calendar days from entry |
| Wallet | 6 pairs, distributed capital; each dollar-neutral pair, 2,083 USD per leg |
| Exhibition | 25,000 USD total gross (1× capital), net 0 |
| Execution | at the close of the day following the signal, never with the signal price |
| Costs | 7 bp per leg and side: 5 bp taker + 2 bp slippage |
| Funding | not applicable: both legs are spot |
| Capital | 25,000 USD; no additional leverage |

## Pre-registered universe (5 variants)

| ID | L (days) | Threshold | Paper |
|---|---:|---:|---|
| H4-20-2 | 20 | 2.0 | short window |
| **H4-30-2** | **30** | **2.0** | **a priori candidate** |
| H4-60-2 | 60 | 2.0 | long window |
| H4-30-15 | 30 | 1.5 | more entries |
| H4-30-25 | 30 | 2.5 | fewer entries |

Candidate H4-30-2 uses the classic z-score of 30 days and 2 deviations; it was
chosen not because of the result, but because it was the standard for spread reversal.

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

**Operation:** each open or closed leg counts; a complete turn is 4
operations. With ~108 OOS episodes (6 pairs) that is ~432 operations.
**R:** 1% of capital ($250) per trade, declared because the portfolio does not
have a stop per trade.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no backtest execution until closing this document.
The simulator is deterministic and separate from the command engine.
