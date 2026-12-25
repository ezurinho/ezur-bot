# Round 0.9.0 pre-registration: the native research agent on the 0.6.0 baseline with new families

Paper research only. No account, no key, no order. Written before the gate runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Baseline: the 0.6.0 shipped construction (channel_trend channel 30, stop 3 ATR,
  trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1% risk, ADX 14 above 25,
  200-bar trend filter, no Sunday fills, BTC volatility percentile at most 90; rule
  year_pf16_n75_dd30_core; construction corr0_vol048_085; brake 20/100/125).
  - 7 years: 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none.
  - Without the best trade: net 474,883.00 (replay without it: 459,655.30).
  - 2024-2026 fresh: 451 trades, net 90,104.48, closed drawdown 13.38%, marked drawdown 24.69%, losing years none.
  - Daily Sharpe of the baseline replay: 0.1406 (563 days).

## What the agent read

- The deterministic attribution over 868 closed trades. Every feature is read on the entry bar from the 4h candles: weekday, month, ADX(14), RSI(14), ATR(14) as a percent of the close, breakout distance in ATR, volume against its 20-bar average, close strength in the bar range, BTC against its SMA(200), BTC 30-day volatility, market breadth over the five profile coins, ETH/BTC against its SMA(200), correlation with BTC, funding at entry, MFE and MAE in R.
- New families in this round, none touched by an earlier round: the volatility squeeze (the 20-bar high-low range as a percentile of the last 200 bars), cross-sectional momentum among the 28 base coins (30-day return percentile), the 30-day correlation with the S&P 500, the dollar index against its 50-day average, the 30-day change of the total stablecoin supply, the 5-day net flow of the US spot BTC ETFs, the 24-hour change of BTC open interest and its one-year percentile, and the funding rate at entry in basis points.
- The memory: 60 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0 and 0.8.0 already tested and failed. The agent never proposes a signature already in memory, and leaves a family alone after two failures. The catalog now maps the squeeze, cross-sectional momentum, SPX correlation, DXY regime, stablecoin flow, ETF flow, open interest and extreme funding to engine params, so the agent can propose ideas no earlier round tested.

### Top mistakes in the baseline book

- RSI: mid: 83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03
- coin: AVAX: 22 trades, 18% wins, -0.21 R each, PF 0.43, net -4,612.09
- month: March: 59 trades, 24% wins, -0.15 R each, PF 0.59, net -8,796.12

### Top wins in the baseline book

- month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70
- month: January: 69 trades, 48% wins, +0.99 R each, PF 5.47, net +101,727.00
- channel side: above: 125 trades, 40% wins, +0.93 R each, PF 2.68, net +81,532.41

## Proposals (pre-registered before the gate)

### 1. ATR ratio cap 1.2

- Rule: Skip entries when ATR(14) is above 1.2 times its 50-bar average (atr_ratio_max 1.2).
- Params: `{"atr_ratio_max": 1.2}`
- Why: Quiet ATR entries did much better: low ATR 199 trades, 32% wins, +0.77 R each, PF 2.54, net +308,532.00; mid 489 trades, 32% wins, +0.25 R each, PF 2.00, net +224,734.69; high 180 trades, 32% wins, +0.31 R each, PF 2.82, net +59,819.72.
- Expected: Skipping entries when ATR jumps above 1.2 times its average raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `c8761c40f284843fe03fbe04`

### 2. Trend filter slope 20 bars

- Rule: Only take a trade when the trend filter slopes the same way over the last 20 bars (filter_slope_bars 20).
- Params: `{"filter_slope_bars": 20}`
- Why: Entries far below the trend filter did worse: 274 trades, 35% wins, +0.19 R each, PF 2.41, net +163,729.91 vs 343 trades, 32% wins, +0.44 R each, PF 2.30, net +286,087.97 near it.
- Expected: Requiring the trend filter to slope the right way over 20 bars raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `98b954e4f72d44dbfd33e940`

### 3. Volume filter 1x

- Rule: Only take breakouts when volume is at least 1 times its 20-bar average.
- Params: `{"vol_mult": 1.0, "vol_period": 20}`
- Why: Low volume breakouts did worse: 131 trades, 33% wins, +0.29 R each, PF 1.99, net +61,477.04 vs 398 trades, 32% wins, +0.43 R each, PF 1.92, net +200,562.16 on high volume.
- Expected: Requiring 1x volume raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `23431beeaa3b412eeb8c0f83`

## New family probes (pre-registered before the gate)

The journal had no negative bucket for the new families, so the agent did not propose them. The round still tests one fixed probe per new family through the same gate, so every new family is measured directly instead of only read in the attribution.

### P1. Squeeze cap 30

- Family: squeeze
- Rule: Only take breakouts when the 20-bar range is in the lowest 30% of the last 200 bars.
- Params: `{"squeeze_bars": 20, "squeeze_max": 30.0}`
- Why: A compressed range before a breakout is the classic squeeze setup (Bollinger bandwidth percentile). The journal had no negative squeeze bucket, so the round tests the idea directly.
- Signature: `bef9a98eab201e8ad7659401`

### P2. Cross-sectional momentum top 50%

- Family: xs_momentum
- Rule: Only take longs in the top half and shorts in the bottom half of the 28 base coins by 30-day return.
- Params: `{"xs_mode": "with", "xs_momentum_days": 30, "xs_momentum_min": 50.0}`
- Why: Coins that beat the other coins over 30 days tend to keep leading over the next week (Drogen, Hoffstein and Otte, SSRN 4322637). The journal had no negative bucket, so the round tests the idea directly.
- Signature: `f732176074b8e0492b420330`

### P3. SPX correlation cap 0.5

- Family: spx_corr
- Rule: Skip breakouts when the 30-day correlation with the S&P 500 is above 0.5.
- Params: `{"spx_corr_days": 30, "spx_corr_max": 0.5}`
- Why: When crypto trades as a macro risk asset its own breakout says less; capping the SPX correlation keeps the trades where the coin moves on its own.
- Signature: `d744829cbed87a4ff73f16f6`

### P4. Longs only with DXY below its SMA50

- Family: dxy
- Rule: Only take longs when the dollar index is below its 50-day average.
- Params: `{"dxy_days": 50, "dxy_mode": "longs_below"}`
- Why: A rising dollar tightens global liquidity and has weighed on crypto; longs with a weak dollar are the cleaner side.
- Signature: `d6e41047862f1c101a79bf70`

### P5. Stablecoin supply rising over 30 days

- Family: stables
- Rule: Only take entries when the total stablecoin supply is above its level 30 days ago.
- Params: `{"stables_days": 30, "stables_mode": "all_above"}`
- Why: Stablecoin supply is the dry powder of crypto; new supply has been read as money coming in (Griffin and Shams 2020; the 2026 Granger study finds the link weak, so the gate decides).
- Signature: `49a593f7720ca179b5b01275`

### P6. ETF net inflow over 5 days

- Family: etf_flow
- Rule: Only take entries when the US spot BTC ETFs had a net inflow over the last 5 days.
- Params: `{"etf_days": 5, "etf_mode": "all_above"}`
- Why: US spot BTC ETF flows are a new demand channel since 2024; inflows over 5 days mark demand (the 2026 Finance Research Letters study finds a modest link after aligning timestamps).
- Signature: `50c0177608cbe4d5c0ee67ce`

### P7. Open interest 24h change cap 3%

- Family: oi
- Rule: Skip entries when BTC open interest grew more than 3% in 24 hours.
- Params: `{"oi_change_max": 3.0}`
- Why: A fast build in open interest is leverage piling in; crowded breakouts are prone to squeezes (MetaMask, open interest and funding skew).
- Signature: `a687136a60e7e5a8f118fc6d`

### P8. Funding cap 3 bps

- Family: funding_extreme
- Rule: Skip longs when the funding rate at entry is above 3 bps and shorts when it is below -3 bps.
- Params: `{"funding_max_bps": 3.0}`
- Why: Extreme funding marks the crowded side of the book; this filter reads the funding rate at the signal bar instead of the 8h risk filter of the earlier round.
- Signature: `7f38855a775421465edc4d63`

## The gate (every bar must pass)

1. Strategy backtest on the 28 base coins with the real engine (4h candles, 2020-01-01 to 2026-12-01, 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP).
2. Portfolio replay with the shipped construction and brake.
3. Bars: 7-year CAGR above 40.45%; closed drawdown at most 15.93%; marked drawdown at most 20.00%; no losing year; at least 300 trades; net without the best trade above 188,730.64; 2024-2026 fresh net above 73,631.16 with closed drawdown at most 15.93% and marked drawdown at most 23.11%; no fresh losing year.
4. Re-run on the 40-coin pool with the same bars.
5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% (or the difference is explained by the live engine's slot cap, the same rule the research rounds use).
6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing year at most 10%, median return above 0, p95 drawdown at most 20%.
7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds positive and the out-of-sample profit factor at least 1.3.
8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal tested and the 110 ideas of rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0 and 0.8.0 (113 or more trials); Bonferroni p below 0.05 / trials.

### The bars are the 0.6.0 strategy measured the same way

The bars were measured in round 0.7.0 through this same gate pipeline and the data hashes below are unchanged, so the same baseline applies. They are the 0.6.0 shipped strategy run through this same gate pipeline: the single-symbol engine rows on the 28 base coins with the 0.6.0 params and the shipped replay. That baseline is 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, net without the best trade 188,730.64, 2024-2026 fresh 429 trades and net 73,631.16 with drawdowns 15.93% / 23.11%, daily Sharpe 0.13467 over 472 days.
The 0.6.0 research numbers (868 trades, net 593,086.23, CAGR 58.13%) came from the 0.2.76 rows replay. The engine rows are lower because the engine's 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws down 25%. Comparing a proposal's engine rows to the 0.2.76 replay would be apples to oranges, so the bars are the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 strategy on the same pipeline.

Only a proposal that passes every bar is promoted to the live paper profile (strategy params only; risk is never touched). The rest is recorded as learned in the agent's memory.

## Data hashes

- `AAVE_4h.csv`: `06492f5963d5a7a557826fcca8a496444c3310cba5ab9c745f76da6a419aac23`
- `ADA_4h.csv`: `63c4d88ad70babd3a308ae2f853adc57ff5dfad56673dd6087eac2ab21bd5506`
- `ALGO_4h.csv`: `024a17eb4119a536e636e90f5e0e5f5dc922ea36de325efb4d87bf80810e4e80`
- `APT_4h.csv`: `0945622fdd77d4e2aad34793df8bd01e6a00fa230973ef9263ecd8778b451124`
- `ARB_4h.csv`: `9209cb575c07b2c2a29df7edc37f76807c4f6131c99297e2f00bd2163202aa6d`
- `ATOM_4h.csv`: `0cc77f33827eb1910be4351c50f1f50a19303543ae57247fc2d89b08411a9f29`
- `AVAX_4h.csv`: `9506debf0bb041c810af468c08a67ffafebd1a8e877443aec58aa7e611b29f90`
- `BNB_4h.csv`: `bb4776df5cb8d1f6c352740b83a0e5b6fae336eb53cabf0e14919d3a4ed0b04f`
- `BTC_4h.csv`: `438e72d4d85c0256a0cae45696e6383b07fbdd3d6153e423e6c2e9ae95647d15`
- `DOGE_4h.csv`: `df841b34ecaf73156730191c44887e2eafb83f4cc1b8368f7952b18a8effef92`
- `DOT_4h.csv`: `71fe1e32c1c31130393b0354b7daea7fa64ba29c66c7879afaceedf4645ad14a`
- `ENA_4h.csv`: `f8c5e84d7b5b5bdc7e1804c0549e36ed294a1c3b0299cbdb41f816ec8f115ba8`
- `ETC_4h.csv`: `50172b5009442cb6e29f8c9a5406728c7ed09eecb2747ece90231d8703e9ca8e`
- `ETH_4h.csv`: `752af96e8ece0633b087802db00d8bf46bdd1c674281756a43363517ae607e0c`
- `FIL_4h.csv`: `f499aa20da5f4055fd48253c8c2f8b94ce832e254b6715d7b5adae2cfe017433`
- `HBAR_4h.csv`: `664d28322f0303801a9e11bad582a6edfdef7a86b355374d54ce561d41fadc45`
- `ICP_4h.csv`: `9e81b4cbd1920ae0307ea50938eabf8b0aac6dba9f756af64f8a4f7f3fa33809`
- `INJ_4h.csv`: `3f9c2c4b27efe6824fda201d5edd273152d48dd60032bbe3db03658d2d6d696e`
- `JUP_4h.csv`: `ff62b30c8d10ca9fda55aa9c2ec883be21402c9516c251bcee19e8011b7bf67e`
- `LDO_4h.csv`: `9715578cf81029b5dd7e2b4bd2977de5ba12f9582b36fbd5905140c8bdc6d163`
- `LINK_4h.csv`: `73f81fe32d485d7c18e70957067f57685beaa1a4f9d64db04f3997bf3ca2cce6`
- `LTC_4h.csv`: `4db061462be8affd33b2929523fcf08ce8c119158d813a64df58d574f785b26d`
- `NEAR_4h.csv`: `ca6eaa9804ec4d243c7b9638a1f696633ccfef51d5315d128c237d16779249ae`
- `OP_4h.csv`: `279f85ff609a66ea735601bfcfd6af47f98ee9e3638260a73283df400e69d041`
- `ORDI_4h.csv`: `61391b524a9947b9032605179a898e6714dbc20d6b47233e3971b8fdff5a7f7e`
- `PEPE_4h.csv`: `223c37b79c5ee5075e3d6044c4e702d894c79153b9e40460866593bc9fa95439`
- `PYTH_4h.csv`: `7f27162b2866f47c05b521294e6b8fc73fdb4f16bbfd1cc530b406be08f7b287`
- `RENDER_4h.csv`: `c228cf8864d031480359f72cabf857012af877935c0d79b54c43fc95ac3d7f76`
- `SEI_4h.csv`: `5abb71b70fc2af071ea0a1336fb7ea2eb93cbaabf1f155be4203bbc9842927c0`
- `SHIB_4h.csv`: `d026a4e63ebdfc5a1de11a917823ab520e305a7e651f0012ca9757ea4c5bdc3e`
- `SOL_4h.csv`: `495f5b28f269e729266a3ce92d53ecd3b4eaeba0c9f833be3cfead92880b4ae7`
- `STX_4h.csv`: `282f4734b0624c57127c55bbc493e2406d9b61f41b02b6b41168aa5f608da017`
- `SUI_4h.csv`: `bbe6902aeaa4d8858c2c6c381cd53d2ca80c0fea84d78597fefc768f42663f2c`
- `TIA_4h.csv`: `e599e2a1f383419213f7e14bda855f3d3102aa52e092538f4e8ded319ab75219`
- `TRX_4h.csv`: `a0f954c1e3cc8052a46adc45ef29614a42ef279562af0f977647df24e56e0297`
- `UNI_4h.csv`: `315a11937fdd2d4b571b024272bcbec55cfb9ab777da1dd0e3546c573236fd1f`
- `WIF_4h.csv`: `a289c2b8e14e73ff72db0f974d85c533b6b5c8ecc50877d7b2486c2aefaf6b25`
- `WLD_4h.csv`: `5a415a64627cf5bf8b21dc105091126fafd563d39d0c672ca9cf530bee09bfed`
- `XLM_4h.csv`: `3d450b96705c9c03442653929ded54a88eb5baaa15be3500e25fdf8622883698`
- `XRP_4h.csv`: `ca88d9e805edea6d7cec215805b8579755da5f24c426d4e540c8d7193ccfcc2e`
- `macro/BTC_OI_1d.csv`: `b0268c2d17b3cff67817bcba79727fdc826344af55ec0e3dd559c12d7675d39c`
- `macro/DXY_1d.csv`: `f7caeb44e1aff1442f22fc1897ed70c104de1afd81b70162ab0a3f38b8efe347`
- `macro/ETF_FLOW_1d.csv`: `126720c3f57f121dc333134a7f8d01ed98324667a95f5d921336b3ab4d1d2244`
- `macro/SPX_1d.csv`: `2992f10a420066f4de3ec234ff53aa27ba184e4984943058c38b0d6abaad8764`
- `macro/STABLES_1d.csv`: `87021b9170a218d8bc53a487e0ba7906753d9536850074b687d8df6ac8c096aa`
- `BTC`: `0cb0e8f87796d53b381808fb173eb635e89d67c35c25487b7b0d356b8db097c3`
- `ETH`: `c5d8e24ae08e10bfd3685c9611096fb3ee07b9dd1d9416c7c5c4b4fe7d91d055`
- `SOL`: `84f3758640ba2b580e41209033cbb16c42f05de1343ff3eb12ee7b0bd303817f`
- `XRP`: `93516b658b35734eb532696fca582a8115f6022aa280e295e231068ae403c1fa`

