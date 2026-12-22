# Research note - round 0.2.64 (2026-12-22)

Question: can a simple risk, exit or filter change raise the out-of-sample net of the
current OKX 4h `channel_trend` paper profile (0.5% risk, 5 bps per side)?

## Method

- Data: committed OKX 4h CSVs for BTC, ETH and SOL (2020-01-03..2026-11-30).
- Split: fit/selection 2020-01-01..2023-12-31 (in-sample sectors); validation
  2024-01-01..2026-12-01 (out-of-sample); sealed holdout from 2026-12-01 never opened.
- Canonical out-of-sample numbers: `split.out_of_sample` of each `split` run (trades
  closed from 2024-01-01, indicators warmed from 2020-01). Every PF, net, DD, trade
  count, positive-year count and drop-top-5 figure in the main table comes from that one
  object.
- Costs: 5 bps taker per side, explicit commission 0, one tick slippage, next-open fills,
  25,000 USDT start. `fee x2` repeats each candidate on 2024-01-01..2026-12-01 starting
  fresh at 10 bps per side (`oos_fee2` rows); compare those rows with each other, not
  with the warmed split rows. `fee_x2` is a split candidate at 10 bps.
- Robustness: `drop top 5` is `pnl_without_top5` from the same out-of-sample object.
- Script: `tools/run_round264_experiments.py` (45 runs, 0 errors); raw rows:
  `docs/research/round-0.2.64-report.json` (schema `ezur-bot.round264.v2`).

## Results by candidate (validation = out-of-sample 2024-2026-11, 5 bps)

| Candidate | Coin | IS PF (n) | OOS PF (n) | OOS net | OOS max DD | OOS positive years | OOS drop top 5 | OOS fee x2 PF / net (trades) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline (0.5%, 5 bps) | BTC | 2.21 (50) | 1.67 (44) | +3708 | 1283 | 3/3 (2024 +1565, 2025 +556, 2026 +1587) | -1827 | 1.71 / +2595 (37) |
| baseline (0.5%, 5 bps) | ETH | 1.01 (49) | 1.06 (35) | +106 | 1025 | 2/3 (2025, 2026) | -1499 | 1.17 / +271 (31) |
| baseline (0.5%, 5 bps) | SOL | 1.58 (43) | 1.55 (42) | +63 | 32 | 2/3 (2025, 2026) | -59 | 1.48 / +56 (42) |
| break-even at 1R | BTC | 1.90 (74) | 2.30 (60) | +6395 | 1414 | 3/3 (2024 +2613, 2025 +525, 2026 +3257) | +600 | 2.00 / +3937 (58) |
| break-even at 1R | ETH | 0.89 (78) | 1.38 (57) | +555 | 498 | 2/3 (2025, 2026) | -851 | 1.47 / +648 (54) |
| break-even at 1R | SOL | 1.52 (64) | 1.11 (63) | +13 | 40 | 2/3 (2025, 2026) | -87 | 1.15 / +18 (60) |
| channel 50, RR 4 | BTC | 1.37 (77) | 1.41 (64) | +2859 | 1321 | 3/3 (2024, 2025, 2026) | -1400 | 1.45 / +2540 (58) |
| channel 50, RR 4 | ETH | 0.85 (69) | 1.65 (50) | +1310 | 801 | 2/3 (2025, 2026) | -112 | 1.74 / +1409 (47) |
| channel 50, RR 4 | SOL | 1.51 (60) | 1.09 (54) | +14 | 36 | 2/3 (2025, 2026) | -80 | 1.09 / +14 (53) |
| fees x2 (10 bps) | BTC | 2.16 (50) | 1.61 (44) | +3324 | 1301 | 3/3 (2024, 2025, 2026) | -1927 | — (is fee_x2) |
| fees x2 (10 bps) | ETH | 1.00 (49) | 1.04 (35) | +75 | 1041 | 2/3 (2025, 2026) | -1526 | — (is fee_x2) |
| fees x2 (10 bps) | SOL | 1.57 (43) | 1.53 (42) | +61 | 32 | 2/3 (2025, 2026) | -61 | — (is fee_x2) |
| risk 1% + trailing 2R | BTC | 1.46 (108) | 1.20 (97) | +4180 | 2989 | 2/3 (2024, 2026) | -1263 | 1.16 / +2469 (96) |
| risk 1% + trailing 2R | ETH | 0.98 (98) | 1.21 (71) | +512 | 585 | 2/3 (2025, 2026) | -521 | 1.27 / +622 (68) |
| risk 1% + trailing 2R | SOL | 1.31 (97) | 0.97 (84) | -6 | 55 | 1/3 (2026) | -76 | 0.96 / -8 (81) |
| risk 1% | BTC | 2.37 (50) | 1.69 (44) | +9156 | 3098 | 3/3 (2024, 2025, 2026) | -4810 | 1.67 / +5263 (37) |
| risk 1% | ETH | 0.93 (49) | 1.02 (35) | +41 | 1025 | 2/3 (2025, 2026) | -1564 | 1.12 / +206 (31) |
| risk 1% | SOL | 1.58 (43) | 1.55 (42) | +63 | 32 | 2/3 (2025, 2026) | -59 | 1.48 / +56 (42) |
| trailing 2R gap 0.5R | BTC | 1.50 (109) | 1.22 (97) | +1958 | 1311 | 2/3 (2024, 2026) | -446 | 1.17 / +1260 (96) |
| trailing 2R gap 0.5R | ETH | 1.04 (98) | 1.21 (71) | +513 | 585 | 2/3 (2025, 2026) | -520 | 1.27 / +624 (68) |
| trailing 2R gap 0.5R | SOL | 1.31 (97) | 0.97 (84) | -6 | 55 | 1/3 (2026) | -76 | 0.96 / -8 (81) |
| ADX 35 + ATR 0.5% + vol x1 | BTC | 2.27 (41) | 1.38 (40) | +1895 | 1098 | 2/3 (2024, 2026) | -2959 | 1.24 / +935 (37) |
| ADX 35 + ATR 0.5% + vol x1 | ETH | 1.14 (39) | 0.68 (39) | -602 | 1031 | 0/3 | -1773 | 0.69 / -575 (37) |
| ADX 35 + ATR 0.5% + vol x1 | SOL | 2.69 (36) | 1.47 (28) | +35 | 41 | 2/3 (2025, 2026) | -49 | 1.35 / +25 (26) |

## What it says

- **Baseline BTC 4h**: OOS PF 1.67, +3,708 USDT, 44 trades, max DD 1,283, positive in
  2024, 2025 and 2026. At 10 bps in the split run (`fee_x2`): PF 1.61, +3,324, DD 1,301,
  still 3/3 positive years. Removing the five best validation trades makes it **negative
  (-1,827)**: the edge is concentrated in a few large winners.
- **Break-even at 1R is the strongest lead**: BTC PF 2.30, +6,395, DD 1,414, 60 trades,
  3/3 positive years; ETH PF 1.38, +555, DD 498; fresh OOS at 10 bps BTC PF 2.00,
  +3,937, DD 1,056. On BTC it is also the only candidate whose warmed out-of-sample
  drop-top-5 is positive (+600). Limits: BTC max DD rises 10% (1,283 to 1,414), SOL
  falls from PF 1.55 / +63 to PF 1.11 / +13, and the fresh 10 bps OOS drop-top-5 is
  negative (-611).
- **Risk 1%** raises BTC net to +9,156 but max DD rises to 3,098 (net/DD 2.95 vs 2.89)
  and drops top-5 to -4,810; ETH gets worse (PF 1.02, +41). It does not improve
  risk-adjusted return.
- **Channel 50 / RR 4** helps ETH (PF 1.65, +1,310, +1,409 at 10 bps) but cuts BTC to
  +2,859 and leaves SOL at +14. **Trailing 2R**, **risk 1% + trailing 2R** and
  **ADX/ATR/volume filter** all cut BTC net (+1,958, +4,180, +1,895); trailing makes SOL
  negative (-6), and the filter makes ETH negative (-602, 0/3 years).
- **ETH and SOL** stay weak in every candidate with the baseline: ETH PF 1.06 (+106),
  SOL PF 1.55 (+63); the 4h channel strategy is mainly a BTC edge.
- **Decision**: `profiles/okx/config.json` is unchanged. Break-even at 1R improves BTC
  and ETH out-of-sample and survives the warmed drop-top-5 test on BTC, so it is a real
  lead; it is not wired into the shipped profile this round because it raises BTC DD,
  worsens SOL, and its fresh 10 bps drop-top-5 stays negative. It is the first candidate
  for a separate paper-only profile and forward test; no live money.

## What was not tested

- **1h and 2h timeframes**: the OKX public `history-candles` endpoint returned HTTP 403
  from this machine, and no committed 1h/2h datasets exist. No number was invented.
- **Partial exits, pyramiding and re-entries**: the paper engine has trailing stop,
  break-even and opposite-signal exit, but no scale-out or position-add rules; testing
  those needs engine work first.
- **1d timeframe**: the same candidate grid was not repeated on the 1d `donchian`
  profile in this round.

## Next action

Run break-even 1R as a separate paper-only BTC 4h profile for a full quarter of unseen
data, then decide on `config.json`; add scale-out/pyramiding support only after the risk
engine models those exits. Keep live money off.
