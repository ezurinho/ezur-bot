# H9 file — spot-perp basis (cash-and-carry)

**Verdict:** archived on 2026-11-27, the same day of the measure. The candidate
loses -0.21% in OOS with PF 0.1356 and -0.0047 R, and only has 22 episodes
(44 trades). **Sample, PF, expectancy and P&L fail without top-5.** All five
variants lose in validation. The 2025-2026 basis is too small
compared to the 28 bp round trip cost. The holdout is not opened.

## What was tested

20 Binance alts (BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, LINK, DOT, LTC,
BCH, TRX, ATOM, NEAR, ETC, FIL, UNI, AAVE, SAND). For each one: daily basis
`perp/spot - 1`, daily funding and score = average of 7 or 30 days of both, with data
until t-1. If the score exceeds 2.5 bp/day and the asset is in the top quintile,
spot is bought and the perpetual is sold with the same notional (3,125 USD per leg,
4 positions). Exit with score < 1 bp/day, fall outside the top 40% or 28
days. Cost 7 bp per leg per side. The sensitivity variant lowers the input to
1 bp/day and the exit at 0.5 bp/day.

**Data:** 20 active × 1,269 days, 2023-05-12/2026-10-31. 25,380 rows in each
panel (spot, perpetual and funding). SHA-256 spot `35f2699e…`, perpetual
`e3cc492d…`, funding `63123020…`. Binance Vision spot verified against the
monthly `.CHECKSUM`; perpetual and funding from panel H5. The holdout was not downloaded.

## Development (2023-07-01 / 2025-01-01, 1.5 years)

| Variant | Episodes | Trades | Net | PF | Expectancy | DD | Price | Funding | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **C7-Q20-W-25** | 67 | 134 | +4,78 % | 8,24 | 0,0349 R | −0,40 % | +22,53 | +1.732,60 | +722,54 |
| C30-Q20-W-25 | 39 | 78 | +5,54 % | 35,82 | 0,0692 R | −0,15 % | +27,24 | +1.663,62 | +871,76 |
| C7-Q20-D-25 | 100 | 200 | +4,22 % | 5,33 | 0,0207 R | −0,49 % | +56,78 | +1.853,02 | +640,44 |
| C7-Q10-W-25 | 40 | 80 | +4,48 % | 5,59 | 0,0549 R | −0,63 % | +45,50 | +1.752,10 | +371,10 |
| C7-Q20-W-10 | 74 | 148 | +4,84 % | 7,19 | 0,0319 R | −0,44 % | +23,43 | +1.806,10 | +712,16 |

The candidate wins 43 episodes and loses 24, with an average of 15.6 days and a score of
average entry of 10.8 bp/day. Already in development its expectancy (0.0349 R) does not reach
0.05 R; the 30-day variant does (0.0692 R), but it is the one that degrades the most
afterwards.

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variant | Episodes | Trades | Net | PF | Expectancy | DD | Price | Funding | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **C7-Q20-W-25** | **22** | **44** | **−0,21 %** | **0,1356** | **−0,0047 R** | −0,24 % | +18,39 | +122,37 | **−59,50** |
| C30-Q20-W-25 | 12 | 24 | −0,13 % | 0,2323 | −0,0056 R | −0,19 % | +3,84 | +67,52 | −42,63 |
| C7-Q20-D-25 | 35 | 70 | −0,55 % | 0,1285 | −0,0079 R | −0,56 % | +5,49 | +162,58 | −157,80 |
| C7-Q10-W-25 | 18 | 36 | −0,41 % | 0,0670 | −0,0114 R | −0,43 % | +21,70 | +190,90 | −108,03 |
| C7-Q20-W-10 | 33 | 66 | −0,46 % | 0,0657 | −0,0070 R | −0,50 % | +19,52 | +153,84 | −122,97 |

The candidate wins 4 episodes and loses 18. The funding contributes +122.37 USD and the
price +18.39, but costs are 192.50 USD: net is -51.73 USD. The cost
average per episode is 8.75 USD and the average funding is only 5.56 USD. The score of
average entry falls from 10.8 bp/day in development to 4.9 bp/day in OOS.

## Gates (candidate C7-Q20-W-25)

| Gate | Threshold | Result | Status |
|---|---:|---:|---|
| OOS trades | ≥ 100 | 44 | **fail** |
| PF OOS | > 1,10 | 0,1356 | **fail** |
| OOS expectancy | > 0,05 R | −0,0047 R | **fail** |
| Weighted cost | < 0,25 R | 0,0175 R | pass |
| P&L without top-5 | > 0 | −59,50 | **fail** |
| PBO | ≤ 0.20 | not executed | the sample already fails |
| DSR | ≥ 0.95 | not executed | the sample already fails |
| Stress 2× | PF > 1.00 | not executed | the sample already fails |
| CPCV / random | — | not executed | the sample already fails |

No PBO, DSR, stress, CPCV or random were executed: the sample, the PF, the
expectancy and the top-5 fail before. The threshold was not lowered nor were
variants added to rescue it.

## Reading

- **The carry was compressed, it did not disappear completely.** The score is in development
  average input was 10.8 bp/day; in 2025-2026 it is 4.9. Funding per episode
  falls from about $12.9 to $5.56, below the $8.75 cost. The price
  contributes little and positively; the problem is the magnitude of the carry, not the sign.
- **Lowering the threshold does not fix anything.** The 1 bp/day variant generates 33
episodes, but loses -0.46% and its top-5 is -122.97: more trades only
spread the same cost over a smaller carry.
- **Neither does the daily or the decile.** Daily: 35 episodes, -0.55%; decile: 18
episodes, -0.41%. None of the five variants comes close to 100 trades
or PF 1.10.
- **The portfolio is BNB in disguise.** 13 of the 22 episodes are BNB and contribute
  -36.69 USD. The top quintile of basis is almost always occupied by the same asset;
  there is no real cross-sectional diversification.
- **Entries with negative basis.** The score adds funding and basis, so some
  entries (FIL -9.2 bp, SAND -7.5 bp, ETC -4.6 bp) bought spot expensive against the
  perpetual and lost on convergence. Funding did not compensate.
- **Development is deceiving again.** +4.78% with PF 8.24 and 67 episodes
  becomes -0.21% with 22 episodes. It is the same pattern as H5-H8: the gross
  it vanishes when changing regimes and the cost is exposed.
- **The holdout remains sealed.** Not used 2026-11-01/2027-05-31.

## Consequence for the plan

H7, H8 and H9 are three consecutive failed families. Before H10 it's time to pause
of two weeks and the design review of 2027-01-08 that the plan marks; no new family is
pre-registered until it is closed. The hard research gate of
2027-02-26 does not change.

## Permutation null (2026-11-27)

`python scripts/permutation_families.py --family H9` permutes **both
score components** (50 permutations, seed 20261127): it shuffles the funding of
each symbol and, through the `basis_override` hook of the engine, the basis that enters
in the signal. Price, execution and payoff remain the real ones. The hook is
optional: with its default value the engine reproduces the figures exactly
archived. For the carry leg, `perp = spot` (zero basis) is also run.

| | Episodes | Expectancy | PF |
|---|---:|---:|---:|
| Observed (C7-Q20-W-25) | 22 | −0.0047 R | 0.1356 |
| Null basis+funding, median | 96 | −0.0104 R | — |
| Null basis+funding, p5 / p95 | — | −0.0121 / −0.0095 R | — |
| Null only funding, median | — | −0.0161 R | — |
| Funding only (basis = 0) | 40 | +0.0004 R | 1.0681 |

The observed one outperforms all **50** complete permutations (one-sided p 0.02, the
minimum achievable with 50): the real score loses 0.006 R less per episode than
one with the two components shuffled, so the sorting is not noise. The carry leg
in isolation remains at zero (+0.0004 R, PF 1.07): the carry is not negative, it is
compressed.

Two warnings not to read too much. **The null is not a portfolio of the same size:**
the random score crosses the threshold much more often (median 96 episodes
versus 22), so the comparison is valid per episode and not as an attribution between
components — with only the funding shuffled the null is more negative (−0.0161), but
with another portfolio structure. And **the sample is still 22 episodes**: the
test says that the signal orders better than chance, not that the strategy has an edge
to deploy. The verdict does not change — PF 0.1356, BNB in 13 of 22, 28 bp of round-trip
cost — and it holds on the gates, not on this permutation.

## Artifacts

- Pre-registration: `docs/PRE-REGISTRO-H9.md`.
- Simulator: `server/basis_carry.py`; tests: `tests/test_basis_carry.py`.
- Download: `scripts/fetch_h9_data.py`.
- Data: `data/basis/` with `freeze.json` and hashes; CSVs are not tracked.
- Outputs: `data/h9_dev.txt`, `data/h9_val.txt`.
- Next: H10 (stablecoin on-chain), subject to review on 2027-01-08.
