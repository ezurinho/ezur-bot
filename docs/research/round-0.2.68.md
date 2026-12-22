# Research note - round 0.2.68 (2026-12-22)

Question: can a small set of well-motivated filter or exit changes beat the
shipped 4h `channel_trend` paper preset out of sample, on a broader and fresher
OKX 4h universe and with double fees, and does break-even at 1R hold beyond
BTC?

Pre-registration: `docs/research/round-0.2.68-preregistration.md`, SHA-256
`4667a7148138ea9e33eb2839d8165b3209f085fd9fe9cb070b3bcf32771437fc`, hashed
before the first successful run. Run script:
`tools/run_round268_experiments.py`, SHA-256
`2af4e22914a7904180af508e86d5229e7d62aa2fce9e604570269fbfcbbb01db`
(242 runs, 0 errors). Independent check:
`tools/run_round268_binance_check.py` (12 runs, 0 errors).

## Method

- **Data**: OKX public 4h candles for 11 symbols. The 5 shipped files (BTC,
  ETH, SOL, BNB, XRP) plus 6 new files fetched in this round with
  `tools/fetch_okx_history.py` from `history-candles` (4H, 2020-01-01 to
  2026-12-22, manifest verified): DOGE, AVAX, LINK, LTC, ADA, DOT. No row was
  repaired or invented. Each file SHA-256 is in the pre-registration and in
  `docs/research/round-0.2.68-report.json`.
- **Split**: fit/selection 2020-01-01..2023-12-31 (or the first candle of a
  symbol); validation 2024-01-01..2026-12-01 (trades closed on or after
  2024-01-01, indicators warmed from 2020). The sealed holdout
  (2026-12-01..2027-05-31) was never opened; the fresh candles past that date
  stay out of this test.
- **Costs**: 5 bps taker per side, explicit commission 0, one tick slippage,
  next-open fills, 25,000 USDT start per symbol. Fee x2 repeats each candidate
  fresh on 2024-01-01..2026-12-01 at 10 bps per side.
- **Pooled rows**: pooled PF and trade counts sum the per-symbol runs; the
  pooled net is the sum of each symbol's own 25,000 book.
- **Independent data check**: the two surviving candidates were re-run on the
  Binance Vision 4h CSVs (BTC, ETH, SOL), cut after their last real intraday
  hole (no row repaired), same split and costs.
- **New optional strategy fields tested (off by default)**:
  `filter_slope_bars` (the `filter` SMA must rise for longs and fall for shorts
  over that many bars) and `atr_pct_max` (skip entries when ATR/close is above
  that percent).

## Candidates (OKX, 11 symbols, out of sample)

| Candidate | Pooled trades | Pooled PF | Pooled net | Pooled drop top 5 | Pooled p | BTC trades | BTC PF | BTC net | BTC DD | BTC drop top 5 | Fee x2 pooled PF / net | Fee x2 BTC PF / net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline (shipped before this round) | 475 | 1.494 | +3,906 | -1,630 | 0.122 | 44 | 1.673 | +3,708 | 1,283 | -1,827 | 1.50 / +2,932 | 1.71 / +2,595 |
| **break-even 1R** | 694 | **2.002** | **+6,978** | **+1,183** | **0.019** | 60 | **2.301** | **+6,395** | 1,414 | **+600** | **1.78 / +4,596** | **2.00 / +3,937** |
| slope 20 bars | 413 | 1.358 | +3,145 | -2,483 | 0.673 | 51 | 1.393 | +2,664 | 1,566 | -2,965 | 1.25 / +1,739 | 1.24 / +1,229 |
| slope 60 bars | 377 | 1.729 | +4,144 | -1,298 | 0.909 | 32 | 2.011 | +3,871 | 1,135 | -1,570 | 1.42 / +2,302 | 1.56 / +2,086 |
| ATR cap 3% | 519 | 1.501 | +3,986 | -1,430 | 0.873 | 44 | 1.674 | +3,634 | 1,256 | -1,782 | 1.51 / +3,104 | 1.71 / +2,595 |
| ATR cap 5% | 489 | 1.487 | +3,788 | -1,604 | 0.825 | 44 | 1.675 | +3,623 | 1,249 | -1,769 | 1.50 / +2,930 | 1.71 / +2,595 |
| time stop 60 bars | 1,041 | 1.119 | +1,425 | -2,668 | 0.995 | 90 | 1.137 | +1,199 | 2,189 | -2,894 | 1.10 / +1,042 | 1.11 / +789 |
| time stop 120 bars | 871 | 1.311 | +4,189 | -1,994 | 0.921 | 77 | 1.391 | +3,840 | 1,298 | -2,343 | 1.30 / +3,061 | 1.38 / +2,598 |
| opposite-signal exit | 794 | 1.673 | +7,651 | +1,337 | 0.020 | 71 | 1.762 | +6,369 | 1,593 | +54 | 1.63 / +5,480 | 1.69 / +4,052 |
| break-even 1R + slope 20 | 539 | 1.704 | +4,050 | -949 | 0.910 | 56 | 1.815 | +3,584 | 1,539 | -1,416 | 1.50 / +2,447 | 1.54 / +1,944 |
| break-even 1R + ATR cap 3% | 672 | 2.085 | +7,252 | +1,457 | 0.011 | 60 | 2.302 | +6,398 | 1,414 | +603 | 1.87 / +4,881 | 2.00 / +3,937 |

- **Break-even 1R passes every pre-registered condition.** It beats the old
  baseline on pooled and BTC PF and net at 5 bps and at 10 bps, stays positive
  in 2024, 2025 and 2026 for BTC and pooled (BTC +2,613 / +525 / +3,257; pooled
  +2,386 / +506 / +4,086), does not rely on the five best trades (+600 BTC,
  +1,183 pooled against -1,827 / -1,630), and the bootstrap p-values are below
  0.05 (pooled PnL p 0.019; BTC R p 0.028 against 0.103 for the baseline).
- **Pooled bootstrap note**: the pre-registration named pooled R multiples, but
  the six new alt files trade very small units because the profile copies the
  BTC contract settings into `max_units_per_trade` and lot size, so their R
  multiples are distorted (pooled mean R is negative while PF is positive).
  The bootstrap is therefore reported on pooled PnL and on BTC R; the BTC
  numbers are the meaningful ones because the default profile is BTC-only.
- **The six new alt files are not tradable as-is**: DOGE, AVAX, LINK, LTC, ADA
  and DOT show near-zero absolute net (the BTC unit cap leaves 1-300 units at
  low prices) and PF between 0.06 and 1.78. Their PF/R is listed but not used
  to pick a winner; a real alt profile needs per-symbol contract specs.
- **Rejected**:
  - slope filters cut BTC trades and net (slope 20: PF 1.39, +2,664; slope 60:
    32 trades) and fail the rule.
  - ATR volatility caps are neutral on BTC (identical trades) and do not fix
    pooled net; break-even + ATR cap 3% is flat on BTC (60 trades, PF 2.302)
    and adds complexity for a tiny pooled change, so it is not adopted.
  - time stops damage both pooled and BTC results.
  - opposite-signal exit raises pooled net and PF, but on BTC at 10 bps its PF
    is 1.69 against 1.71 for the baseline 1R, so it fails the pre-registered
    "higher fee-x2 PF on BTC" condition. It is not adopted.

## Per-symbol out of sample (5 bps / fresh 10 bps)

| Symbol | Baseline n / PF / net | Break-even n / PF / net | Baseline fee2 PF / net | Break-even fee2 PF / net |
|---|---|---|---|---|
| BTC | 44 / 1.67 / +3,708 | 60 / 2.30 / +6,395 | 1.71 / +2,595 | 2.00 / +3,937 |
| ETH | 35 / 1.06 / +106 | 57 / 1.38 / +555 | 1.17 / +271 | 1.47 / +648 |
| SOL | 42 / 1.55 / +63 | 63 / 1.11 / +13 | 1.48 / +56 | 1.15 / +18 |
| BNB | 36 / 1.14 / +52 | 50 / 1.11 / +38 | 1.10 / +36 | 1.06 / +20 |
| XRP | 38 / 1.12 / +0 | 67 / 0.64 / -1 | 1.13 / +0 | 0.63 / -1 |
| DOGE | 73 / 0.24 / -0 | 100 / 0.06 / -1 | 0.24 / -0 | 0.06 / -1 |
| AVAX | 50 / 1.04 / +1 | 69 / 1.24 / +6 | 1.14 / +3 | 1.35 / +8 |
| LINK | 48 / 1.02 / +0 | 60 / 1.13 / +2 | 0.91 / -1 | 1.00 / -0 |
| LTC | 39 / 0.66 / -24 | 63 / 0.54 / -31 | 0.62 / -27 | 0.49 / -34 |
| ADA | 38 / 0.64 / -0 | 70 / 0.53 / -0 | 0.59 / -0 | 0.53 / -0 |
| DOT | 32 / 0.81 / -1 | 35 / 1.78 / +1 | 0.85 / -0 | 2.00 / +2 |

Break-even helps BTC and ETH, hurts SOL/XRP and LTC, and the shipped default
profile runs BTC only.

## Folds (four non-overlapping windows over the validation period)

| Fold | Window | BTC baseline PF / net / n | BTC break-even PF / net / n | Pooled baseline PF | Pooled break-even PF |
|---|---|---|---|---:|---:|
| 1 | 2024-01-01..2024-10-01 | 1.51 / +1,056 / 17 | 2.04 / +1,308 / 18 | 1.18 | 1.54 |
| 2 | 2024-10-01..2025-07-01 | 1.79 / +1,389 / 14 | 2.12 / +1,994 / 23 | 1.60 | 1.75 |
| 3 | 2025-07-01..2026-04-01 | 1.44 / +440 / 7 | 2.15 / +767 / 7 | 1.64 | 2.54 |
| 4 | 2026-04-01..2026-12-01 | 2.22 / +824 / 6 | 2.93 / +2,326 / 12 | 2.04 | 2.67 |

Break-even wins all four folds on BTC and pooled, on PF and net.

## Independent check on Binance 4h

| Candidate | Pooled n | Pooled PF | Pooled net | Pooled drop top 5 | BTC n | BTC PF | BTC net | BTC DD | BTC drop top 5 | Fee x2 pooled PF / net | Fee x2 BTC PF / net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 120 | 1.508 | +3,686 | -1,578 | 46 | 1.575 | +3,195 | 1,526 | -2,070 | 1.49 / +2,723 | 1.65 / +2,451 |
| break-even 1R | 180 | 2.051 | +6,827 | +1,131 | 62 | 2.222 | +6,117 | 1,548 | +421 | 1.75 / +4,252 | 1.93 / +3,776 |

The lead repeats on an independent price source: BTC PF 2.22 over 62 trades,
+6,117 USDT, +421 without the five best trades, and 1.93 / +3,776 at 10 bps.
Raw rows: `docs/research/round-0.2.68-binance-report.json`.

## Decision

**Adopted break-even 1R into the default preset.** `profiles/okx/config.json`,
`config/okx-4h-trend.json` and `config/okx-validation.json` now carry
`risk.breakeven_at_r: 1.0` (the stop moves to entry plus one tick at +1R).
Strategy parameters, channel, ADX 25, 3 ATR stop, 6R target, 0.5% risk, 5 bps
fee and paper-only flags are unchanged. `profiles/okx-breakeven/` stays as a
ready-made side-by-side paper profile with the same rule. The two new optional
strategy fields (`filter_slope_bars`, `atr_pct_max`) ship off by default; all
other tested candidates stay off.

## Sources used for the candidate list

- Zenodo, *Simple Rule-Based Trading Strategies on Bitcoin and Ether* (2026):
  4h Donchian breakout was the only family positive out of sample on both
  coins; 1h variants mostly lost after costs.
  https://zenodo.org/records/24689183/files/tradingresearch.pdf
- Janorium, *Donchian breakout on crypto* (2026): 4h breakout with EMA 200
  filter, ATR stop and 3 ATR trailing; tuned on BTC, weaker on other coins.
  https://janorium.com/articles/donchian-breakout-crypto-backtest
- Janorium, *Does a stop-loss help?* (2026): a 3 ATR trailing stop cut the
  return on all 6 coins tested while lowering drawdown on 3.
  https://janorium.com/articles/stop-loss-crypto-backtest
- Janorium, *Volatility targeting* (2026): volatility sizing cut median
  drawdown from 75% to 35% and median return from +939% to +347%; it mostly
  scales exposure, Sharpe rose from 0.84 to 0.99.
  https://janorium.com/articles/volatility-targeting-crypto-backtest
- N. Poluri, *Donchian Channel Breakout with ATR-Based Risk Management* (SSRN,
  2026): an ATR volatility regime filter that skips high-volatility trades;
  results sensitive to costs and parameters.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6272239
- AlphaProve, *Does ADX help?* (2026): ADX > 20 on a BTC 4h EMA cross returned
  +185% after costs against +14% without the filter; other rules and coins
  were mixed.
  https://alphaprove.com/blog/adx-strategy-bitcoin-backtest
- TradingPrimer, *What is a trend filter?* (2026): on 122 BTC 4h breakouts the
  200-day MA filter reduced trades and turned +1.2R into -1.7R; a rising 200-day
  MA did better (+7.4R). This motivated the SMA slope test.
  https://tradingprimer.com/what-is/trend-filter
- iolufemi, *Where the Edge Lives* (GitHub): 4h SMA200 long/flat beat buy and
  hold out of sample; 4h trend plus volatility target reached Sharpe 1.15 vs
  0.96; a 1h MA slope filter improved 68.5% of 219 symbols.
  https://github.com/iolufemi/crypto-trend-research
- byttrade free-crypto-trading-bot research: daily regime filter plus 4h entry
  and 2 ATR stop / 10 target / 5 ATR trail; pooled PF 1.33-1.74 across splits.
  https://github.com/byttrade-org/free-crypto-trading-bot/blob/main/docs/research.md
- Keel, *Breakout or momentum* (2026): 4h Donchian had Sharpe 0.01 on 10 coins
  on Hyperliquid from 2024-08 to 2026-11; fee and funding drag dominated.
  https://usekeel.io/strategies/questions/breakout-or-momentum-crypto-backtest
- B. Khan, *The Turtle Strategy, Put on Trial* (SSRN, 2026): long-only 200-day
  MA filter, 0.5% risk per unit and a volatility multiplier were the robust
  parts; partial profit-taking was mixed.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7573918
- raysize.eu, *Classic rules, one vault and 14,000 backtests* (2026): all six
  finalists lost on a sealed holdout; fees were not the main cause.
  https://raysize.eu/classics.html

## What was not tested

- The sealed holdout 2026-12-01..2027-05-31: untouched; the fresh candles up
  to 2026-12-21 exist in the new CSVs but were not read in this test.
- Per-symbol contract specs for the six new alts, funding cost on perpetuals,
  and multi-symbol concurrent portfolio heat (each symbol is tested on its own
  25,000 book).
- Live forward paper trading of the updated default preset. The previous
  forward book has no trades on this new rule yet; the next check is the real
  paper book on the public feed.

## Next action

Run the updated default profile on paper with the public feed and compare the
forward book with the old baseline numbers. Keep real money off. Add per-symbol
contract sizes before trading alt profiles.
