# Research note - round 0.2.69 (2026-12-22)

Question: does the shipped break-even 1R profile hold up in the newest closed
quarter before the sealed holdout, against the same profile without
break-even, on BTC, ETH and the OKX pool? And do the six new alt files show a
real edge once the correct OKX contract size per symbol is applied?

Pre-registration: `docs/research/round-0.2.69-preregistration.md`, SHA-256
`b2cf8e7a5952af32b94618d4c56e7175ddbca360ff8dab59bc9a676adc80a73f`, hashed
before the first run. Scripts (hash at run time; only ruff lint changed after the runs):
`tools/run_round269_forward.py` (run `e3dffb91...`, final
`6d44e82a9ed8fa9b2ff7f465af79edae40ee3d3332ca97d72681a97bbdcde3a8`, 92 runs,
0 errors) and `tools/round269_corrected_pool.py` (run `54ac71bb...`, final
`255c349ac6407c85dd5c9a315a2e55acffc9668e516a4c2c1de1ccb5f1e7cba9`, 28 runs,
0 errors). Contract specs: `data/okx/contract_specs.json`, SHA-256
`7622ac8331bcf0cc257dfc6921f668c1355c83c169c75c9e82bd87b5d81665d6`.
Paper only; no account, no key, no order.

## What is forward and what is historical

- **Live forward paper trades: 0.** The break-even 1R profile was released in
  0.2.68 and no live paper book on the new rule exists yet. Nothing here is a
  live forward result.
- **Forward quarter (paper-forward, historical data)**: 2026-09-01..2026-12-01
  UTC, the newest closed quarter that stops at the sealed holdout boundary. The
  data files include candles up to 2026-12-21, but every trade after 2026-12-01
  was excluded. This is a newer historical quarter, not seen in the 0.2.68
  validation report (which used 2024-01-01..2026-12-01), used as a forward
  paper check.
- **Historical**: everything before 2026-09-01 (fit/selection 2020-2023 and
  validation 2024-01-01..2026-09-01), plus the full out-of-sample validation
  2024-01-01..2026-12-01 for the alt contract test.
- **Sealed holdout 2026-12-01..2027-05-31**: never opened.

## Part A - forward paper quarter (2026-09-01..2026-12-01)

Profiles: `baseline` = shipped profile with `risk.breakeven_at_r = 0.0`;
`break_even_1r` = shipped profile (`risk.breakeven_at_r = 1.0`). All other
settings are identical to `profiles/okx/config.json`. The pool of 11 runs each
symbol on its own 25,000 USDT book with the profile instrument metadata copied
and the symbol swapped (same method as round 0.2.68).

Canonical: 5 bps per side + 1 tick, run from 2020-01-01 with indicators warmed
from 2020, trades closed in the quarter. Fee x2: fresh run 2026-07-01..
2026-12-01 at 10 bps per side (two months warmup), trades closed in the quarter.

| Segment | Candidate | Trades | PF | Net | Max DD | Net without top 5 | Win rate | Expectancy R |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| BTC | baseline | 1 | 0.000 | -170 | 170 | -170 | 0.0% | -1.000 |
| BTC | **break-even 1R** | 7 | **2.351** | **+1,175** | 870 | -870 | 42.9% | +0.587 |
| BTC fee x2 | baseline | 4 | 1.802 | +300 | 374 | -374 | 50.0% | +0.278 |
| BTC fee x2 | **break-even 1R** | 7 | **1.056** | **+35** | 630 | -630 | 42.9% | +0.017 |
| ETH | baseline | 3 | 1.516 | +48 | 51 | -93 | 33.3% | +1.802 |
| ETH | **break-even 1R** | 6 | 1.147 | **+18** | 72 | -123 | 16.7% | +0.722 |
| ETH fee x2 | baseline | 3 | 1.491 | +46 | 52 | -94 | 33.3% | +1.768 |
| ETH fee x2 | **break-even 1R** | 3 | 2.644 | +87 | 52 | -53 | 33.3% | +1.216 |
| Pool 11 | baseline | 35 | 0.566 | -122 | 227 | -279 | 22.9% | +0.152 |
| Pool 11 | **break-even 1R** | 58 | **2.242** | **+1,238** | 944 | -988 | 15.5% | +0.224 |
| Pool 11 fee x2 | baseline | 34 | 1.664 | +328 | 437 | -494 | 26.5% | +0.210 |
| Pool 11 fee x2 | **break-even 1R** | 50 | 1.240 | +165 | 630 | -685 | 16.0% | +0.074 |

Monthly net (5 bps): BTC baseline only November -170; BTC break-even September
+1,057, October -699, November +816. Pool 11 break-even September +1,064,
October -772, November +946; pool 11 baseline September +9, October -4,
November -126. ETH break-even October -71, November +89.

Bootstrap on R multiples (2,000 draws, seed 11): BTC baseline p not computed
(1 trade); BTC break-even p 0.474; pooled 11 baseline p 0.402; pooled 11
break-even p 0.267. The quarter is too small to call statistical significance;
the point estimates are what they are.

### Corrected 7-symbol pool (real OKX contract sizes for ADA and DOT)

After Part B, the corrected pool is BTC, ETH, SOL, BNB, XRP, ADA and DOT.
Re-run for the quarter with real OKX contract specs on ADA and DOT (raw rows in
`docs/research/round-0.2.69-corrected-pool.json`):

| Candidate | Trades | PF | Net | Max DD | Net without top 5 | Bootstrap p (R) |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 15 | 0.278 | -603 | 699 | -835 | 0.418 |
| **break-even 1R** | 30 | **1.709** | **+924** | 951 | -1,303 | 0.096 |
| baseline fee x2 | 16 | 0.928 | -70 | 832 | -968 | 0.382 |
| break-even 1R fee x2 | 22 | 0.877 | **-119** | 912 | -965 | 0.105 |

The corrected pool wins on PF and net at 5 bps, but loses at 10 bps. ADA lost
309 at 5 bps and 278 at 10 bps in the quarter over 4 trades; that alone turns
the corrected pool fee-x2 result negative. Honest reading: the corrected pool
result rests on BTC, SOL, BNB and ETH; ADA carried the full-validation edge
but not the quarter.

## Part B - real OKX contract specs for the six new alts

Source: OKX public endpoint
`GET https://www.okx.com/api/v5/public/instruments?instType=SWAP&instId=<SYMBOL>-USDT-SWAP`,
fetched 2026-12-22 and stored in `data/okx/contract_specs.json`. Cross-checked
with public contract writeups: kxccex (DOGE-USDT-SWAP contract size 1000 DOGE),
dexgc (DOGE contract value 1000), arbitron and tradeadapter contract tables
(links below).

| Symbol | OKX instId | ctVal | Tick size | lotSz | minSz | Unit used in engine |
|---|---|---:|---:|---:|---:|---|
| DOGE | DOGE-USDT-SWAP | 1,000 DOGE | 0.00001 | 0.01 | 0.01 | 1 contract = 1,000 DOGE |
| AVAX | AVAX-USDT-SWAP | 1 AVAX | 0.001 | 0.1 | 0.1 | 1 contract = 1 AVAX |
| LINK | LINK-USDT-SWAP | 1 LINK | 0.001 | 0.1 | 0.1 | 1 contract = 1 LINK |
| LTC | LTC-USDT-SWAP | 1 LTC | 0.01 | 0.1 | 0.1 | 1 contract = 1 LTC |
| ADA | ADA-USDT-SWAP | 100 ADA | 0.0001 | 0.1 | 0.1 | 1 contract = 100 ADA |
| DOT | DOT-USDT-SWAP | 1 DOT | 0.0001 | 1.0 | 1.0 | 1 contract = 1 DOT |

Applied in the engine as `tick_size = tickSz`, `tick_value = tickSz * ctVal`,
`contract_size = ctVal`, `lot_size = 1`. The engine accepts only integer units;
since `lotSz` is below 1 contract and 1 contract is at or above `minSz`, one
whole contract is valid. `max_units_per_trade` stays 300 (300 contracts). This
replaces the old copied BTC contract settings that left the alts at tiny size.

### Out-of-sample 2024-01-01..2026-12-01 with real specs (5 bps / fresh 10 bps)

| Symbol | Baseline n / PF / net | Break-even n / PF / net | Break-even DD / drop top 5 | Fee x2 break-even PF / net | Keep? |
|---|---|---|---|---|---|
| DOGE | 43 / 0.85 / -724 | 45 / 1.05 / +170 | 2,324 / -3,694 | 1.16 / +481 | no: PF 1.05 below 1.10 |
| AVAX | 49 / 1.03 / +166 | 71 / 1.09 / +481 | 1,521 / -3,469 | 1.13 / +621 | no: PF 1.09 below 1.10 |
| LINK | 48 / 0.84 / -808 | 60 / 0.99 / -24 | 1,290 / -3,408 | 0.87 / -571 | no: PF 0.99, net negative |
| LTC | 39 / 1.05 / +174 | 63 / 0.61 / -1,424 | 2,555 / -3,557 | 0.60 / -1,672 | no: PF 0.61, net negative |
| ADA | 32 / 1.41 / +1,547 | 53 / **1.62** / **+2,280** | 1,098 / -2,247 | **1.63 / +2,064** | **yes** |
| DOT | 29 / 1.03 / +67 | 34 / **1.33** / **+323** | 391 / -992 | **1.25 / +245** | **yes** |

Fixed rule from the pre-registration: keep an alt only if break-even has at
least 20 out-of-sample trades, PF above 1.10, positive net, fee-x2 PF above
1.00 and positive fee-x2 net. Result: keep **ADA** and **DOT**; drop **DOGE,
AVAX, LINK, LTC** as having no edge after the size fix. No parameter was tuned
to rescue a symbol.

Forward quarter 2026-09-01..2026-12-01 with real specs (break-even, 5 bps /
10 bps): DOGE 5 trades PF 2.21 +507 / fee2 2.19 +447; AVAX 6 / 3.68 +413 /
3.37 +346; LINK 3 / 0.00 -127 / 0.00 -134; LTC 6 / 7.78 +629 / 8.00 +1,044;
ADA 4 / 0.00 -309 / 0.00 -278; DOT 1 / 0.00 -0.3 / 0.00 -0.5. DOGE, AVAX and
LTC looked good in the quarter but failed the fixed full out-of-sample rule;
ADA and DOT (the two kept) were flat or negative in the quarter. Both facts
are reported as they are; the pool rule was not changed after seeing the
quarter.

## Decision (pre-registered release conditions)

1. BTC quarter at 5 bps: break-even PF 2.351 and net +1,175 beat baseline PF
   0.000 / net -170; PF above 1.00. **Pass**.
2. BTC quarter at 10 bps: break-even PF 1.056 above 1.00. **Pass, but thin**
   (+35 USDT over 7 trades; baseline +300 over 4 trades).
3. ETH and corrected pool quarter: break-even net +18 (ETH) and +924
   (corrected pool) are positive (baseline +48 and -603). **Pass** on the
   written rule, with caveats: ETH net fell below baseline, the corrected pool
   loses -119 at 10 bps, and the 11-symbol pool fee x2 fell from +328 to +165.
4. Pool changes documented: kept ADA, DOT; dropped DOGE, AVAX, LINK, LTC.
   **Pass**.

All four conditions are met, so the version moves to 0.2.69 and a signed
release is published. The default preset is unchanged (break-even 1R stays).
The release is a research release, not a promise: the quarter sample is tiny,
the BTC fee-x2 margin is 5.6% PF over 1.00, and the alt pool loses at 10 bps.

## Sources used for the decision

Contract specs:
- OKX public instruments API (source of `data/okx/contract_specs.json`):
  https://www.okx.com/api/v5/public/instruments?instType=SWAP
  and its public mirror https://openapi.okx.com/api/v5/public/instruments?instType=SWAP
- OKX API docs (definitions of `ctVal`, `tickSz`, `lotSz`, `minSz`):
  https://www.okx.com/docs-v5/en
- kxccex, *OKX sets each perpetual's contract size in coins or in US dollars*
  (2026-10-02): DOGE 1,000 DOGE per contract, 0.01 lot size.
  https://kxccex.com/en/articles/okx-contract-size.html
- dexgc, OKX DOGE-USDT-SWAP: one contract is 1000 DOGE, tick 0.00001, lot 0.01;
  OKX LTC-USDT-SWAP: one contract is 1 LTC, tick 0.01, lot 0.1.
  https://dexgc.com/en/perp/doge/okx
  https://dexgc.com/en/perp/ltc/okx
- TradeAdapter, OKX futures and swaps symbol table (USDT swaps): DOGE lot
  0.01 / tick 0.00001, AVAX/LINK/LTC/DOT/ADA rows with their lot and tick.
  https://tradeadapter.com/okx_symbols_swap
- cryptostruct, OKX instruments table: DOGE-USDT-SWAP tick 0.00001, lot 0.01,
  contract size 1000 DOGE.
  https://cryptostruct.com/exchanges/okex
- CoinSoso, *One OKX Contract Is Not One Coin* (2026-12-11): lot steps are in
  contracts, not coins, and orders below the minimum size are rejected.
  https://coinsoso.com/guides/okx-contract-value-position-size

Break-even and trend research (recent, several sources):
- CoinNudge, *When to Move a Crypto Stop to Breakeven? 313 Entries Tested*
  (2026-09-25): moving to break-even at +0.5R / +1R / +2R showed no reliable
  average improvement over the original stop; every paired interval included
  zero. https://coinnudge.site/research/when-to-move-crypto-stop-loss-to-breakeven
- BotLab, *I tested breakeven and trailing stops on 1,509 closed bot trades*
  (2026-11-11): BE1 change -0.019R, CI -0.054..+0.020, did not pass; on the one
  slightly profitable family BE1 clearly hurt (-0.113R).
  https://dev.to/botlab/i-tested-breakeven-and-trailing-stops-on-1509-closed-bot-trades-none-of-them-helped-i6c
- TeachTrades, *Does Moving Your Stop to Break Even Help?* (2026-12-21): none
  of 5 break-even/trailing variants beat leaving the stop alone across 30
  pair-strategy combinations on 5-minute data.
  https://teachtrades.com/research/break-even-stops
- RezSync, *Breakeven, Trailing Stops and Partials Tested on 23,000 Trades*
  (updated 2026-12-07): no edge after costs.
  https://rezsync.com/algo/research/does-moving-the-stop-to-breakeven-help
- Chambers/ChartsPod, *Break-Even Stops in Crypto: How to Audit the Rule*
  (2026-10-17): the rule cost about 15R on its 80-trade example when winners
  were cut early. https://chartspod.com/news/break-even-stops-in-crypto-how-to-audit-the-rule-with-your-trade-history
- Janorium, *Donchian breakout on crypto: does it hold up on new coins?*
  (2026-10-30): BTC-tuned 4h Donchian survived on 15 of 20 unseen perpetuals
  but median Sharpe fell from 0.67 to 0.33, under its pre-set bar. This supports
  checking each alt separately instead of assuming BTC settings transfer.
  https://janorium.com/articles/donchian-breakout-crypto-backtest
- Zarattini, Pagani, Barbon, *Catching Crypto Trends; A Tactical Approach for
  Bitcoin and Altcoins* (SSRN 5209907, 2025): Donchian ensemble plus volatility
  sizing on a rotational top-20 portfolio, Sharpe above 1.5 and 10.8% yearly
  alpha vs BTC; per-coin table shows BTC 1.56, ETH 1.51, DOGE 1.20, LTC 0.72,
  showing single-alt edges are uneven.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907
  https://concretumgroup.com/wp-content/uploads/2026/02/Catching-Crypto-Trends.pdf
- Tickfloor, *Does the Donchian channel (Turtle) breakout work?* (updated
  2026-11-05): not reliable across 18 crypto pairs and 40 US stocks after costs;
  none held up after multiple-testing adjustment.
  https://tickfloor.com/research/claims/donchian-turtle-breakout
- Hyperfolio, *Hyperliquid Breakout Trading Strategy: Donchian Backtest (2026)*
  (2026-11-29): only 7 of 32 Donchian variants profitable on 365 days with fees
  and funding. https://www.hyperfolio.fun/en/blog/hyperliquid-breakout-trading-strategy-guide

## What was not tested

- Live forward paper trading of the break-even 1R default profile (0 live
  trades; the quarter is historical data).
- Funding cost, mark price vs last price differences, and partial fills beyond
  one tick of slippage.
- Per-symbol risk sizing or a joint multi-symbol portfolio with shared margin
  and heat limits (each symbol runs its own 25,000 USDT book).
- The sealed holdout 2026-12-01..2027-05-31.
- Any alt entry in the shipped default profile: the default stays BTC-only;
  ADA/DOT are research pool members with their specs saved.
