# Pre-registration - round 0.2.68 (2026-12-22)

Hash this file with SHA-256 before the first run; the hash is recorded in the
report note. Paper research only: no account, no key, no order, no real money.

## Question

Can a small set of well-motivated filter/exit changes beat the shipped 4h
`channel_trend` paper preset (ADX(14) >= 25, channel 30, SMA 200 filter,
3 ATR stop, 6R target, no break-even, no trailing) on a broader and fresher
OKX 4h universe, out of sample and at double costs?

## Data (SHA-256 of each CSV, OKX public 4h candles)

| Symbol | Rows | First candle (UTC) | Last candle (UTC) | SHA-256 |
|---|---:|---|---|---|
| BTC | 15276 | 2020-01-01T00:00 | 2026-12-20T20:00 | 438e72d4d85c0256a0cae45696e6383b07fbdd3d6153e423e6c2e9ae95647d15 |
| ETH | 15276 | 2020-01-01T00:00 | 2026-12-20T20:00 | 752af96e8ece0633b087802db00d8bf46bdd1c674281756a43363517ae607e0c |
| SOL | 13636 | 2020-09-30T08:00 | 2026-12-20T20:00 | 495f5b28f269e729266a3ce92d53ecd3b4eaeba0c9f833be3cfead92880b4ae7 |
| BNB | 8766 | 2022-12-21T00:00 | 2026-12-20T20:00 | bb4776df5cb8d1f6c352740b83a0e5b6fae336eb53cabf0e14919d3a4ed0b04f |
| XRP | 15276 | 2020-01-01T00:00 | 2026-12-20T20:00 | ca88d9e805edea6d7cec215805b8579755da5f24c426d4e540c8d7193ccfcc2e |
| DOGE | 14136 | 2020-07-10T00:00 | 2026-12-21T20:00 | df841b34ecaf73156730191c44887e2eafb83f4cc1b8368f7952b18a8effef92 |
| AVAX | 13685 | 2020-09-23T04:00 | 2026-12-21T20:00 | 9506debf0bb041c810af468c08a67ffafebd1a8e877443aec58aa7e611b29f90 |
| LINK | 14890 | 2020-03-06T08:00 | 2026-12-21T20:00 | 73f81fe32d485d7c18e70957067f57685beaa1a4f9d64db04f3997bf3ca2cce6 |
| LTC | 15282 | 2020-01-01T00:00 | 2026-12-21T20:00 | 4db061462be8affd33b2929523fcf08ce8c119158d813a64df58d574f785b26d |
| ADA | 14866 | 2020-03-10T08:00 | 2026-12-21T20:00 | 63c4d88ad70babd3a308ae2f853adc57ff5dfad56673dd6087eac2ab21bd5506 |
| DOT | 13859 | 2020-08-25T04:00 | 2026-12-21T20:00 | 71fe1e32c1c31130393b0354b7daea7fa64ba29c66c7879afaceedf4645ad14a |

New in this round: DOGE, AVAX, LINK, LTC, ADA, DOT fetched with
`tools/fetch_okx_history.py` (`history-candles`, `4H`, 2020-01-01..2026-12-22,
manifest verified). The 5 shipped symbols keep their committed files; their
validation tail therefore ends 2026-12-20, two days before the new six.

## Split and costs

- Fit / selection: 2020-01-01..2023-12-31. Validation (out of sample):
  2024-01-01..2026-12-01 (trades closed on or after 2024-01-01, indicators
  warmed from 2020). The sealed holdout 2026-12-01..2027-05-31 is never opened,
  even though the fresh CSV files contain candles past that date. The 5 shipped
  symbols end 2026-12-20, the 6 new symbols end 2026-12-21; the last 20 days
  stay outside this test until the holdout is unsealed with its own permit.
- Costs: 5 bps taker per side, explicit commission 0, one tick slippage,
  next-open fills, 25,000 USDT start. Fee x2: a fresh run on
  2024-01-01..2026-12-01 at 10 bps per side.
- Bootstrap: 2,000 resamples of pooled out-of-sample R multiples, seed 11,
  one-sided p-value of mean R <= 0.

## Candidates (all off by default; bounded list, no grid)

| Name | Change | Source idea |
|---|---|---|
| baseline | none (shipped preset) | reference |
| breakeven_1r | `risk.breakeven_at_r = 1.0` | 0.2.65 lead; confirm on new universe |
| slope20 | `params.filter_slope_bars = 20` | SMA 200 slope filter (TradingPrimer, iolufemi) |
| slope60 | `params.filter_slope_bars = 60` | same, slower slope |
| atr_cap3 | `params.atr_pct_max = 3.0` | volatility regime cap (Poluri SSRN) |
| atr_cap5 | `params.atr_pct_max = 5.0` | looser volatility cap |
| time_stop60 | `risk.max_hold_bars = 60` | time stop (10 days) |
| time_stop120 | `risk.max_hold_bars = 120` | time stop (20 days) |
| exit_opposite | `risk.exit_on_opposite = true` | leave on opposite breakout |
| be1r_slope20 | break-even 1R + slope 20 | pre-registered combination |
| be1r_atrcap3 | break-even 1R + ATR cap 3% | pre-registered combination |

## Adoption rule (fixed before any run)

A candidate is adopted into the shipped preset only if ALL hold:

1. pooled out-of-sample trades >= 100 and BTC out-of-sample trades >= 40;
2. pooled AND BTC out-of-sample profit factor and net are both higher than
   the baseline at 5 bps;
3. pooled AND BTC fee-x2 profit factor and net are both higher than the
   baseline at 10 bps;
4. BTC net is positive in each of 2024, 2025 and 2026; pooled net is positive
   in each of 2024, 2025 and 2026;
5. out-of-sample `pnl_without_top5` is not worse than the baseline on BTC and
   pooled;
6. pooled bootstrap p < 0.05.

If no candidate passes, the shipped preset and engine defaults stay unchanged
and the note says so. If one passes, it is re-checked on the independent
Binance 4h CSVs (BTC, ETH, SOL) and in four time folds before the code and
preset change, then gets engine tests, a commit, a release and an English
README update.
