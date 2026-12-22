# Pre-registration - round 0.2.69 (2026-12-22)

Hash this file with SHA-256 before the first run; the hash is recorded in the
report note. Paper research only: no account, no key, no order, no real money.
The sealed holdout 2026-12-01..2027-05-31 is never opened.

## Question

1. Does the updated default 4h BTC preset (break-even 1R) hold up in the most
   recent closed quarter before the sealed holdout boundary, against the same
   preset without break-even, on BTC, ETH and the 11-symbol OKX pool?
2. The six new alt files (DOGE, AVAX, LINK, LTC, ADA, DOT) traded tiny size
   because the profile copied the BTC contract settings. Does each alt show
   an edge after its real OKX contract value, lot and tick size are applied,
   and which alts stay in the pool?

## Data (SHA-256 of each CSV, OKX public 4h candles)

| Symbol | Rows | Last candle (UTC) | SHA-256 |
|---|---:|---|---|
| BTC | 15276 | 2026-12-20T20:00 | 438e72d4d85c0256a0cae45696e6383b07fbdd3d6153e423e6c2e9ae95647d15 |
| ETH | 15276 | 2026-12-20T20:00 | 752af96e8ece0633b087802db00d8bf46bdd1c674281756a43363517ae607e0c |
| SOL | 13636 | 2026-12-20T20:00 | 495f5b28f269e729266a3ce92d53ecd3b4eaeba0c9f833be3cfead92880b4ae7 |
| BNB | 8766 | 2026-12-20T20:00 | bb4776df5cb8d1f6c352740b83a0e5b6fae336eb53cabf0e14919d3a4ed0b04f |
| XRP | 15276 | 2026-12-20T20:00 | ca88d9e805edea6d7cec215805b8579755da5f24c426d4e540c8d7193ccfcc2e |
| DOGE | 14136 | 2026-12-21T20:00 | df841b34ecaf73156730191c44887e2eafb83f4cc1b8368f7952b18a8effef92 |
| AVAX | 13685 | 2026-12-21T20:00 | 9506debf0bb041c810af468c08a67ffafebd1a8e877443aec58aa7e611b29f90 |
| LINK | 14890 | 2026-12-21T20:00 | 73f81fe32d485d7c18e70957067f57685beaa1a4f9d64db04f3997bf3ca2cce6 |
| LTC | 15282 | 2026-12-21T20:00 | 4db061462be8affd33b2929523fcf08ce8c119158d813a64df58d574f785b26d |
| ADA | 14866 | 2026-12-21T20:00 | 63c4d88ad70babd3a308ae2f853adc57ff5dfad56673dd6087eac2ab21bd5506 |
| DOT | 13859 | 2026-12-21T20:00 | 71fe1e32c1c31130393b0354b7daea7fa64ba29c66c7879afaceedf4645ad14a |

Contract specs file: `data/okx/contract_specs.json`, SHA-256
`7622ac8331bcf0cc257dfc6921f668c1355c83c169c75c9e82bd87b5d81665d6`,
fetched on 2026-12-22 from OKX public
`GET https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=<SYMBOL>-USDT-SWAP`.

## Part A - forward paper quarter (most recent closed quarter)

- **Window**: trades closed between 2026-09-01 00:00 UTC and 2026-12-01 00:00
  UTC (91 days, September-November 2026). This is the newest quarter that does
  not cross the sealed holdout boundary. It is still historical data; no live
  forward trades exist because the updated preset was only just released.
- **Profiles**: `baseline` = shipped profile with `risk.breakeven_at_r = 0.0`;
  `break_even_1r` = shipped profile (`risk.breakeven_at_r = 1.0`). Everything
  else (channel 30, SMA 200, ADX(14) >= 25, 3 ATR stop, 6R target, 0.5% risk,
  6 trades/day, 25,000 USDT start, 5 bps taker, 1 tick slippage) is identical
  to `profiles/okx/config.json`.
- **Symbols**: BTC, ETH, and the 11-symbol OKX pool (BTC, ETH, SOL, BNB, XRP,
  DOGE, AVAX, LINK, LTC, ADA, DOT). The pool runs each symbol on its own
  25,000 book with the profile instrument metadata copied and the symbol
  swapped, the same method as round 0.2.68; pooled sums across symbols.
- **Runs**: 5 bps canonical = full-history run 2020-01-01..2026-12-01 with
  indicators warmed from 2020, then keep trades closed in the quarter. Fee x2
  = fresh run 2026-07-01..2026-12-01 at 10 bps per side (two months warmup),
  then keep trades closed in the quarter.
- **Metrics**: trades, PF, net, max drawdown, `pnl_without_top5`, win rate,
  expectancy R, and each month (Sep, Oct, Nov).

## Part B - real OKX contract size for the six new alts

- For DOGE, AVAX, LINK, LTC, ADA and DOT set, from `contract_specs.json`:
  `tick_size = tick_sz`, `tick_value = tick_sz * ct_val`,
  `contract_size = ct_val`, `lot_size = 1` (the engine only accepts integer
  units; OKX `lotSz` is below 1 contract, so one whole contract is a valid
  order and at or above `minSz`). `max_units_per_trade` stays 300.
- Compare `baseline` and `break_even_1r` with these specs on:
  - full out-of-sample validation 2024-01-01..2026-12-01 (warmed from 2020)
    at 5 bps, and a fresh 10 bps run on 2024-01-01..2026-12-01;
  - the forward quarter 2026-09-01..2026-12-01 (5 bps canonical and fresh
    10 bps from 2026-07-01), using the same warmup rules as Part A.
- **Pool inclusion rule (fixed before the run)**: an alt stays in the
  corrected pool only if the `break_even_1r` result with real specs has
  at least 20 out-of-sample trades, profit factor above 1.10, positive net,
  and fee-x2 profit factor above 1.00 with positive fee-x2 net over
  2024-01-01..2026-12-01. Any alt below that is reported as no edge and
  removed from the corrected pool. No parameter tuning to rescue a symbol.

## Decision rule for a release (fixed before the run)

Bump to 0.2.69 and publish a signed release only if all of these hold:

1. BTC forward quarter (5 bps): `break_even_1r` PF and net are at least the
   `baseline` PF and net, and PF is above 1.00.
2. BTC forward quarter fee x2: `break_even_1r` PF is above 1.00.
3. ETH and the corrected pool forward quarter: `break_even_1r` net is
   positive or at least not worse than the baseline.
4. The corrected pool changes are documented (any dropped alt named).

If a condition fails, no version bump: the report states why and what is left.
The default BTC preset is not changed in this round (break-even 1R stays).
