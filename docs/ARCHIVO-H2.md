# H2 file — BTC funding carry (delta-neutral)

**Verdict:** Archived 2026-11-27 for the sample gate, not the
economy. The carry wins in OOS, but with 4 episodes in 22 months there is no way
to distinguish the premium from luck; the plan requires ≥100 OOS trades and it is not
relaxed.

## What was tested

Long spot + short perpetual, delta-neutral, constant notional of 25,000 USD and
2× gross (1× spot, 1× perpetual). Entry when the average of the last `W`
funding payments exceeds `threshold`; exit when it falls below zero.
Execution at the next 8h payment, at the close of that candle. Round-trip cost
0.25% (4 legs × 5 bp + 5 bp of spread/slippage), stressed to 0.5% and
1.0%.

Five pre-registered variants; candidate H2-21-05 (window of 21 payments, 7
days; threshold 0.005% for 8 h, ~5.5% annually). Pre-registration in
`docs/PRE-REGISTRO-H2.md`.

## Data

| Series | Source | Rows | SHA-256 |
|---|---|---:|---|
| Funding BTCUSDT 8 h | Binance Vision, monthly 2020-01/2026-10 | 7,488 | `35cec5b7…` |
| Perpetual BTC-USDT-SWAP 1 h | OKX `/market/history-candles` | 59,904 | `1d0b0c67…` |
| Spot BTC 5m | canonical dataset `90d33bd1…` | 718,386 | — |

**Declared limit:** funding is from Binance and prices from OKX. In the month
of overlap (95 payments) the correlation is 0.65 and the mean differs -0.00026 % by
8 h: the proxy is reasonable but it is not the funding that would be charged on OKX. A formal
test on OKX needs its full history, which the public API does not expose
beyond ~1 month.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variant | Episodes | Net | Annual | Funding | Basis | Costs |
|---|---:|---:|---:|---:|---:|---:|
| 9 / 0,005 % | 31 | +60,7 % | 12,14 % | 17.114,91 | 7,97 | 1.937,50 |
| **21 / 0,005 %** | **14** | **+64,9 %** | **12,97 %** | **16.936,61** | **154,11** | **875,00** |
| 63 / 0,005 % | 6 | +64,1 % | 12,82 % | 16.443,12 | -38,81 | 375,00 |
| 21 / 0,010 % | 7 | +61,1 % | 12,21 % | 15.713,50 | -1,15 | 437,50 |
| 9 / 0,0025 % | 39 | +59,7 % | 11,93 % | 17.292,05 | 61,88 | 2.437,50 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variant | Episodes | Net | Annual | Funding | Basis | Costs |
|---|---:|---:|---:|---:|---:|---:|
| 9 / 0,005 % | 7 | +5,32 % | 2,91 % | 1.756,51 | 11,92 | 437,50 |
| **21 / 0,005 %** | **4** | **+4,30 %** | **2,35 %** | **1.320,06** | **5,92** | **250,00** |
| 63 / 0,005 % | 1 | +4,78 % | 2,61 % | 1.247,04 | 9,81 | 62,50 |
| 21 / 0,010 % | 0 | 0,00 % | 0,00 % | 0,00 | 0,00 | 0,00 |
| 9 / 0,0025 % | 11 | +4,88 % | 2,66 % | 1.879,08 | 28,10 | 687,50 |

Candidate: 4 episodes, 3 winners, +1,075.98 USD (+4.30%), 2.35% annually,
95.5 days on average. Cost stress: 0.5% → +3.30% (1.81% annually); 1.0% →
+1.30% (0.71% annually). Episode bootstrap (10,000 resamples): net
+4.30%, CI80 [1.85%, 6.75%], p(net ≤ 0) = 0.005. The premium is positive, but
the sample is tiny and the OOS return is less than a Treasury bill.

## Gates

| Gate | Threshold | Result | Status |
|---|---:|---:|---|
| OOS trades | ≥ 100 | 4 | **fail** |
| PF OOS | > 1,10 | 34,33 | pass (degenerate: 3 winners and 1 loser) |
| OOS expectancy | > 0.05 R | +0.7173 R | passes with R = 1.5% of the notional (declared) |
| Weighted cost | < 0,25 R | 0,1667 R | pass |
| P&L without top-5 | > 0 | 0.00 | **glitch** (4 episodes: removing 5 leaves it empty) |
| PBO | ≤ 0,20 | not run | sample gate failed |
| DSR | ≥ 0,95 | not run | sample gate failed |
| Stress 2× | PF > 1.00 | net +1.81% annually | passes on net, degenerate PF |
| Positive CPCV | > 50 % | not run | sample gate failed |
| Random entries | p < 0,05 | not run | sample gate failed |

## Reading

- **Premium exists.** The average funding from 2020-2026 is 0.0106% per 8 hours
  (11.6% annually) and 86% of payments are positive. The carry collects that rent
  no direction; The basis contributes little (±154 USD in 5 years).
- **OOS return is too thin.** 2.35% per year before taxes and with
  A single venue does not compensate the operational risk (margin, liquidation of the
  perpetual, rule changes, withdrawals). At 2× costs it stays at 1.81% annually.
- **The sample does not allow conclusion.** 4 episodes are not a sample; the PF of
  34 is an artifact of having only one loser. The gate of 100 trades
  exists precisely so as not to confuse a bonus with a streak.
- **The gate frame does not fit low rotation.** A carry that stays
  invested for months cannot produce 100 trades in 22 months. To
  study carry seriously, it needs its own gate (episodes ≥ 30,
  history ≥ 5 years, net > Treasury bill + 2%, top-5 concentration) and an
  OKX funding history, not a Binance proxy. That is a change of plan
  and is not applied without authorization.

## Disclosure

Before freezing the rules, the distribution of funding was measured and tested
windows/thresholds (feasibility study). The 0.005% threshold and window 21
came from that study, not from pure conjecture. The 2025-2026 validation is
OOS for the frozen rule, but it is not a pristine experiment: the bias would be
optimistic and yet the return is 2.35% per year.

## Artifacts

- Pre-registration: `docs/PRE-REGISTRO-H2.md`.
- Simulator: `server/carry.py`; tests: `tests/test_carry.py`.
- Outputs: `data/h2_dev.txt`, `data/h2_val.txt`.
- Freeze: `data/BTC-USDT-SWAP_1h.freeze.json`,
  `data/funding/BTCUSDT_funding_binance.freeze.json`.
