# Research note - round 0.2.64 (2026-12-22)

Question: can a simple risk, exit or filter change raise the out-of-sample net of the
current OKX 4h `channel_trend` paper profile (0.5% risk, 5 bps per side)?

## Method

- Data: committed OKX 4h CSVs for BTC, ETH and SOL (2020-01-03..2026-11-30).
- Split: fit/selection 2020-01-01..2023-12-31 (in-sample); validation 2024-01-01..2026-12-01
  (out-of-sample, three unseen years); sealed holdout from 2026-12-01 never opened.
- Costs: 5 bps taker per side, explicit commission 0, one tick slippage, next-open fills,
  25,000 USDT start. `fee_x2` repeats the same candidate with 10 bps taker per side.
- Robustness: `drop top 5` is `pnl_without_top5` from a validation-only run (2024-01-01..2026-12-01).
- Script: `tools/run_round264_experiments.py`; raw rows: `docs/research/round-0.2.64-report.json`.

## Results by candidate (validation = out-of-sample 2024-2026-11)

| Candidate | Coin | IS PF (n) | OOS PF (n) | OOS net | OOS max DD | OOS positive years | OOS drop top 5 | OOS fees x2 PF / net |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline (0.5%, 5 bps) | BTC | 2.21 (50) | 1.67 (44) | +3708 | 1283 | 3/3 (2024,2025,2026) | -1687 | 1.61 / +3324 |
| baseline (0.5%, 5 bps) | ETH | 1.01 (49) | 1.06 (35) | +106 | 1025 | 2/3 (2025,2026) | -1306 | 1.04 / +75 |
| baseline (0.5%, 5 bps) | SOL | 1.58 (43) | 1.55 (42) | +63 | 32 | 2/3 (2025,2026) | -64 | 1.53 / +61 |
| break-even at 1R | BTC | 1.90 (74) | 2.30 (60) | +6395 | 1414 | 3/3 (2024,2025,2026) | -394 | — |
| break-even at 1R | ETH | 0.89 (78) | 1.38 (57) | +555 | 498 | 2/3 (2025,2026) | -713 | — |
| break-even at 1R | SOL | 1.52 (64) | 1.11 (63) | +13 | 40 | 2/3 (2025,2026) | -79 | — |
| channel 50, RR 4 | BTC | 1.37 (77) | 1.41 (64) | +2859 | 1321 | 3/3 (2024,2025,2026) | -1007 | — |
| channel 50, RR 4 | ETH | 0.85 (69) | 1.65 (50) | +1310 | 801 | 2/3 (2025,2026) | +24 | — |
| channel 50, RR 4 | SOL | 1.51 (60) | 1.09 (54) | +14 | 36 | 2/3 (2025,2026) | -78 | — |
| fees x2 (10 bps) | BTC | 2.16 (50) | 1.61 (44) | +3324 | 1301 | 3/3 (2024,2025,2026) | -1759 | — |
| fees x2 (10 bps) | ETH | 1.00 (49) | 1.04 (35) | +75 | 1041 | 2/3 (2025,2026) | -1330 | — |
| fees x2 (10 bps) | SOL | 1.57 (43) | 1.53 (42) | +61 | 32 | 2/3 (2025,2026) | -66 | — |
| risk 1% + trailing 2R | BTC | 1.46 (108) | 1.20 (97) | +4180 | 2989 | 2/3 (2024,2026) | -816 | — |
| risk 1% + trailing 2R | ETH | 0.98 (98) | 1.21 (71) | +512 | 585 | 2/3 (2025,2026) | -353 | — |
| risk 1% + trailing 2R | SOL | 1.31 (97) | 0.97 (84) | -6 | 55 | 1/3 (2026) | -75 | — |
| risk 1% | BTC | 2.37 (50) | 1.69 (44) | +9156 | 3098 | 3/3 (2024,2025,2026) | -3605 | — |
| risk 1% | ETH | 0.93 (49) | 1.02 (35) | +41 | 1025 | 2/3 (2025,2026) | -1370 | — |
| risk 1% | SOL | 1.58 (43) | 1.55 (42) | +63 | 32 | 2/3 (2025,2026) | -64 | — |
| trailing 2R gap 0.5R | BTC | 1.50 (109) | 1.22 (97) | +1958 | 1311 | 2/3 (2024,2026) | -320 | — |
| trailing 2R gap 0.5R | ETH | 1.04 (98) | 1.21 (71) | +513 | 585 | 2/3 (2025,2026) | -353 | — |
| trailing 2R gap 0.5R | SOL | 1.31 (97) | 0.97 (84) | -6 | 55 | 1/3 (2026) | -75 | — |
| ADX 35 + ATR 0.5% + vol x1 | BTC | 2.27 (41) | 1.38 (40) | +1895 | 1098 | 2/3 (2024,2026) | -2758 | — |
| ADX 35 + ATR 0.5% + vol x1 | ETH | 1.14 (39) | 0.68 (39) | -602 | 1031 | 0/3 () | -1716 | — |
| ADX 35 + ATR 0.5% + vol x1 | SOL | 2.69 (36) | 1.47 (28) | +35 | 41 | 2/3 (2025,2026) | -55 | — |

## What it says

- **Baseline BTC 4h**: OOS PF 1.67, +3,708 USDT, 44 trades, max DD 1,283, positive in 2024, 2025 and 2026. Doubling the fee to 10 bps keeps it positive (PF 1.61, +3,324). Removing the five best validation trades makes it **negative (-1,687)**: the edge is concentrated in a few large winners.
- **Break-even at 1R** is the only candidate that improves the validation total: BTC PF 2.30 / +6,395 / DD 1,414 / 60 trades, ETH PF 1.38 / +555 / DD 498, but SOL drops from PF 1.55 / +63 to PF 1.11 / +13. Under 10 bps fees BTC still makes +4,369 (PF 2.11), and drop-top-5 improves from -1,687 to -394, still negative. It is a real lead, not a free win; it is not adopted in this round.
- **Risk 1%** raises BTC net to +9,156 but max DD rises to 3,098 (net/DD 2.95 vs 2.89) and ETH gets worse (PF 1.02, +41). It does not improve risk-adjusted return.
- **Trailing 2R / 0.5R**, **ADX 35 + ATR 0.5% + volume x1**, and **channel 50 / RR 4** cut BTC validation net to +1,958, +1,895 and +2,859. **Trend/vol filter** turns ETH negative (-602). None is adopted.
- **ETH and SOL** stay weak in every candidate: baseline ETH PF 1.06 (+106), SOL PF 1.55 (+63); the 4h channel strategy is a BTC edge, not a three-coin edge.
- **Fees x2 and drop-top-5**: no candidate improves out-of-sample and also survives both stress tests on all three coins. Nothing is adopted into `profiles/okx/config.json`; the shipped 0.5% profile stays as it is.

## What was not tested

- **1h and 2h timeframes**: the OKX public `history-candles` endpoint returned HTTP 403 from this machine, and no committed 1h/2h datasets exist. No number was invented for them.
- **Partial exits, pyramiding and re-entries**: the paper engine has trailing stop, break-even and opposite-signal exit, but no scale-out or position-add rules; testing those needs engine work first.
- **1d timeframe**: the same candidate grid was not repeated on the 1d `donchian` profile in this round.

## Next action

Run break-even 1R as a separate paper-only profile on BTC 4h for a full quarter, and add scale-out/pyramiding support only after the risk engine models those exits; keep live money off.
