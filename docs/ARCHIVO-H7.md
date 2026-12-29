# H7 file — taker flow imbalance

**Verdict:** archived on 2026-11-27, the same day of the measure. The candidate
loses -27.33% in OOS (PF 0.9355, expectancy -0.0111 R); the +328.7% from
development did not survive the regime change. No variant passes the
gates.

## What was tested

20 USD-M perpetual, 47,255 daily bars with volume and `taker_buy_base`
Flow = aggressive buy / volume; z-score over
20 days; mean of 3 z; signal at closing t-1; execution at closing t; quintiles
dollar-neutral; rebalancing every 3 days; 6 sc per position and side; funding
included. Five variants; candidate H7-Z20-3D.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variant | Episodes | Net | PF | Expectancy | DD | Price | Funding | Top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Z20-3D** | 3.138 | +328,71 % | 1,1080 | 0,0263 R | -45,79 % | +52.236 | +1.842 | +61.871 |
| Z5-1D | 10.483 | -92,13 % | 0,9269 | -0,0107 R | -93,54 % | -14.178 | +653 | -46.503 |
| Z60-3D | 2.856 | +174,16 % | 1,0868 | 0,0213 R | -31,02 % | +38.910 | +3.179 | +23.718 |
| Z20-3D-T | 4.502 | +124,64 % | 1,0698 | 0,0111 R | -35,85 % | +33.955 | +1.554 | +18.130 |
| BTC-TS | 71 | +41,59 % | 1,4704 | 0,3079 R | -22,67 % | +13.939 | -878 | -5.564 |

## OOS validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variant | Trades | Net | PF | Expectancy | DD | Price | Funding | Top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Z20-3D** | 2.652 | **-27,33 %** | 0,9355 | -0,0111 R | -35,85 % | -2.224 | -140 | -11.152 |
| Z5-1D | 8.540 | -64,21 % | 0,8867 | -0,0116 R | -66,15 % | -8.817 | +12 | -19.772 |
| Z60-3D | 2.412 | -27,97 % | 0,9291 | -0,0124 R | -32,82 % | -3.025 | +44 | -12.638 |
| Z20-3D-T | 3.738 | -0,17 % | 1,0042 | 0,0004 R | -19,83 % | +4.536 | -92 | -6.262 |
| BTC-TS | 52 | -5,69 % | 0,8110 | -0,0991 R | -17,48 % | -395 | -113 | -5.220 |

## Gates (candidate Z20-3D)

| Gate | Threshold | Result | Status |
|---|---:|---:|---|
| OOS trades | ≥ 100 | 2.652 | pass |
| PF OOS | > 1,10 | 0,9355 | **fail** |
| OOS expectancy | > 0,05 R | -0,0111 R | **fail** |
| Weighted cost | < 0,25 R | 0,0075 R | pass |
| P&L without top-5 | > 0 | -11.152,13 | **fail** |
| PBO | ≤ 0,20 | not run | OOS PF already fails |
| DSR | ≥ 0,95 | not run | OOS PF already fails |
| Stress 2× | PF > 1.00 | not executed | PF OOS already fails |
| CPCV / random entries | — | not run | OOS PF already fails |

## Reading

- **3-day non-paying taker flow in 20 majors.** Development captures
  2020-2021, when aggressive flow preceded strong rises; in 2025-2026
  the sign reverses and the dollar-neutral portfolio loses.
- **The cost is not the cause:** 0.0075 R per operation, the gross is already negative
  (-2,224 USD from price and -140 from funding).
- **The tertile variant is the only one that does not lose** (-0.17%, PF 1.0042),
  but it doesn't win either: it's noise, not an advantage.
- **BTC-TS has no sample:** 52 OOS operations, below 100, and in addition
  PF 0.8110.
- **The literature anticipated it:** the predictive power of order flow is real,
  but at high frequencies the edge is on the order of cost; within 3 days it fades
  or reverses.

## Nullity due to permutation (2026-11-27)

`python scripts/permutation_families.py --family H7` shuffles the flow ratio of
each symbol over time (50 permutations, seed 20261127); prices, volume
and funding stay real.

| | Expectancy |
|---|---:|
| Observed (Z20-3D) | −0.0111 R |
| Null, median | −0.0089 R |
| Null, p5 / p95 | −0.0230 / +0.0032 R |

two-tailed p 0.37; the observed falls in 64% of the null distribution. **The
result of H7 is not distinguished from the noise.** That does not absolve it: the candidate
archives because it has no edge to deploy —PF 0.9355, negative expectation and
none of the five variants above 1.10—not because it has been demonstrated
let the flow destroy money. With 1,326 episodes the estimate is accurate; it
There is no signal, and after 3 days the edge of the order flow is around the cost.

## Artifacts

- Pre-registration: `docs/PRE-REGISTRO-H7.md`.
- Simulator: `server/taker_flow.py`; tests: `tests/test_taker_flow.py`.
- Data: `data/flow/taker_flow_1d.csv` (hash `baa1a7bd…`).
- Outputs: `data/h7_dev.txt`, `data/h7_val.txt`.
