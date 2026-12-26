# Round 0.13.0 pre-registration: the native research agent on the 0.6.0 baseline with new families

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

- The deterministic attribution over 868 closed trades. Every feature is read on the entry bar from the 4h candles: weekday, month, hour, ADX(14), RSI(14), ATR(14) as a percent of the close, breakout distance in ATR, volume against its 20-bar average, close strength in the bar range, BTC against its SMA(200), BTC 30-day volatility, market breadth over the five profile coins, ETH/BTC against its SMA(200), correlation with BTC, funding at entry, MFE and MAE in R.
- New families in this round, none touched by an earlier round: the MACD histogram, the stochastic oscillator, Bollinger %B, the Money Flow Index, the Commodity Channel Index, the Supertrend direction, the Ichimoku cloud, WTI crude oil against its SMA(50), the AUD/JPY carry pair against its SMA(50), the VIX/VIX3M term structure and the days since the last Bitcoin halving.
- WTI crude oil is the Yahoo CL=F close, the AUD/JPY pair is the Yahoo AUDJPY=X close and the 3-month VIX is the Yahoo ^VIX3M close; the VIX/VIX3M ratio divides the VIX close by the VIX3M close; the halving days count from the known Bitcoin halving dates (2012-11-28, 2016-07-09, 2020-05-11 and 2024-04-19); the MACD, stochastic, Bollinger, MFI, CCI, Supertrend and Ichimoku values are computed from the coin's own 4h candles. Every daily value is stamped at the next day 00:00 UTC, so a signal on day D never reads a close that was not known yet.
- The memory: 97 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0 and 0.12.0 already tested and failed. The agent never proposes a signature already in memory, and leaves a family alone after two failures. The catalog now maps the MACD, the stochastic, Bollinger %B, the MFI, the CCI, the Supertrend, the Ichimoku cloud, WTI oil, the AUD/JPY carry pair, the VIX term structure and the halving cycle to engine params, so the agent can propose ideas no earlier round tested.

### Top mistakes in the baseline book

- CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02
- Bollinger %B: mid: 57 trades, 16% wins, -0.40 R each, PF 0.12, net -60,263.56
- RSI: mid: 83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03

### Top wins in the baseline book

- funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07
- close streak: none: 6 trades, 17% wins, +1.26 R each, PF 11.27, net +14,553.09
- month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70

## Proposals (pre-registered before the gate)

### 1. CCI confirms the trade

- Rule: Longs need CCI above 0; shorts need CCI below 0.
- Params: `{"cci_mode": "confirm"}`
- Why: Trades when CCI was mid lost money: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02.
- Expected: Trading only with CCI on the trade side raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `6f6452661229878f310a4de8`

### 2. Bollinger %B confirms the trade

- Rule: Longs need Bollinger %B at or above 0.5; shorts need it at or below 0.5.
- Params: `{"bb_mode": "confirm"}`
- Why: Trades when Bollinger %B was mid lost money: 57 trades, 16% wins, -0.40 R each, PF 0.12, net -60,263.56.
- Expected: Trading only with Bollinger %B on the trade side raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `df58e32d5f06697a0d5ed160`

### 3. Ichimoku confirms the trade

- Rule: Longs need the close above the Ichimoku cloud (9, 26, 52); shorts need it below.
- Params: `{"ichi_mode": "confirm"}`
- Why: Trades when the close was inside the cloud lost money: 46 trades, 24% wins, -0.07 R each, PF 0.89, net -3,198.49.
- Expected: Trading only with the close outside the Ichimoku cloud on the trade side raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `cb8b462fe88d6e1149db4a0b`

## New family probes (pre-registered before the gate)

The journal had no negative bucket for the new families, so the agent did not propose them. The round still tests one fixed probe per new family through the same gate, so every new family is measured directly instead of only read in the attribution.

### P1. MACD confirms the trade

- Family: macd
- Rule: Longs need the MACD histogram (12, 26, 9) above 0; shorts need it below 0.
- Params: `{"macd_mode": "confirm"}`
- Why: The MACD histogram shows whether the fast EMA is pulling away from the slow EMA on the trade side; a breakout with the histogram against it is often a fake. The journal had no MACD bucket, so the round tests the idea directly.
- Signature: `4bcc6eeaa10040be63202d59`

### P2. Stochastic confirms the trade

- Family: stochastic
- Rule: Longs need stochastic %K above %D; shorts need %K below %D.
- Params: `{"stoch_mode": "confirm"}`
- Why: The stochastic oscillator reads where the close sits in the recent range; the round tests entries only when %K is on the trade side of %D.
- Signature: `43442c5f261670fc6015029d`

### P3. Bollinger %B cap 1

- Family: bollinger
- Rule: Skip entries when the close is above the upper Bollinger band (20 bars, 2 sigma).
- Params: `{"bb_max": 1.0, "bb_mode": "below"}`
- Why: A close above the upper Bollinger band is stretched; breakouts taken there give back more. The round caps Bollinger %B at 1.
- Signature: `7d5bd8c0140881fe9bc1e421`

### P4. MFI cap 80

- Family: mfi
- Rule: Skip entries when the Money Flow Index (14) is above 80.
- Params: `{"mfi_max": 80.0, "mfi_mode": "below"}`
- Why: The Money Flow Index weights the RSI by volume; above 80 the move is crowded. The round caps MFI at 80.
- Signature: `48d585ffb75315b1dbf54d6b`

### P5. CCI cap 100

- Family: cci
- Rule: Skip entries when the Commodity Channel Index (20) is above 100.
- Params: `{"cci_max": 100.0, "cci_mode": "below"}`
- Why: A CCI above 100 means the close is far from its average; the round skips entries when the move is already stretched.
- Signature: `aaadfa1f7778e04269f3f28a`

### P6. Supertrend confirms the trade

- Family: supertrend
- Rule: Longs need the Supertrend (10, 3) up; shorts need it down.
- Params: `{"supertrend_mode": "confirm"}`
- Why: Supertrend trails an ATR band and flips when the close crosses it; the round tests entries only with the Supertrend on the trade side.
- Signature: `fd53ab7cbf5b57bb21d65d55`

### P7. Ichimoku confirms the trade

- Family: ichimoku
- Rule: Longs need the close above the Ichimoku cloud (9, 26, 52); shorts need it below.
- Params: `{"ichi_mode": "confirm"}`
- Why: The Ichimoku cloud is a classic trend filter; the round tests entries only when the close sits outside the cloud on the trade side.
- Signature: `cb8b462fe88d6e1149db4a0b`

### P8. Only trade when WTI oil is above its SMA(50)

- Family: oil_trend
- Rule: Skip entries when WTI crude oil is below its SMA(50).
- Params: `{"oil_days": 50, "oil_mode": "all_above"}`
- Why: Crude oil is a growth and inflation gauge; the round tests entries only while WTI sits above its 50-day average.
- Signature: `073a2921c81627995ba59a4f`

### P9. Only trade when AUD/JPY is above its SMA(50)

- Family: carry
- Rule: Skip entries when the AUD/JPY carry pair is below its SMA(50).
- Params: `{"carry_days": 50, "carry_mode": "all_above"}`
- Why: AUD/JPY is the classic carry-trade risk gauge; the round tests entries only while the pair sits above its 50-day average.
- Signature: `62c520eb6b483e92cc952f31`

### P10. Only trade when the VIX/VIX3M ratio is below 1

- Family: vix_term
- Rule: Skip entries when the VIX is above the 3-month VIX (inverted term structure).
- Params: `{"vix_term_min": 1.0, "vix_term_mode": "below"}`
- Why: An inverted VIX term structure (VIX above VIX3M) marks stress; the round skips entries while the curve is backwardated.
- Signature: `bc95463a8e2836949d019b88`

### P11. Only trade 180 days after a halving

- Family: halving
- Rule: Skip entries in the first 180 days after a Bitcoin halving.
- Params: `{"halving_days": 180, "halving_mode": "above"}`
- Why: The months right after a halving are often choppy while the supply cut is absorbed; the round tests entries only 180 days after a halving.
- Signature: `9b1f107efa5c633ef704d001`

## The gate (every bar must pass)

1. Strategy backtest on the 28 base coins with the real engine (4h candles, 2020-01-01 to 2026-12-01, 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP).
2. Portfolio replay with the shipped construction and brake.
3. Bars: 7-year CAGR above 40.45%; closed drawdown at most 15.93%; marked drawdown at most 20.00%; no losing year; at least 300 trades; net without the best trade above 188,730.64; 2024-2026 fresh net above 73,631.16 with closed drawdown at most 15.93% and marked drawdown at most 23.11%; no fresh losing year.
4. Re-run on the 40-coin pool with the same bars.
5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% (or the difference is explained by the live engine's slot cap, the same rule the research rounds use).
6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing year at most 10%, median return above 0, p95 drawdown at most 20%.
7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds positive and the out-of-sample profit factor at least 1.3.
8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal tested and the 147 ideas of rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0 and 0.12.0 (161 or more trials); Bonferroni p below 0.05 / trials.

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
- `macro/BTC_BASIS_1d.csv`: `46cf46ee033c944adda6ae913ad8c6288772962767ca6f61b9a7e9750aa1eaac`
- `macro/BTC_OI_1d.csv`: `b0268c2d17b3cff67817bcba79727fdc826344af55ec0e3dd559c12d7675d39c`
- `macro/CARRY_1d.csv`: `b0c7ff8d629314951dea997008f6d43414d670b6fd6046b6e7a2dfe5b97c404f`
- `macro/COPPER_GOLD_1d.csv`: `b48220b6e693dc94a292e88bb13d42f8c962c9ea91e7d56c9d49bc5bd6b1ebd8`
- `macro/CREDIT_1d.csv`: `f67b95f0980ef8708a573c5b2e4153b58c4e2b3d79168bab75c6e948a6a2ece6`
- `macro/DVOL_1d.csv`: `ae84695012a07259bd9bfbdab34c5a841a998ad856ac150f7002bdd9f58e825f`
- `macro/DXY_1d.csv`: `f7caeb44e1aff1442f22fc1897ed70c104de1afd81b70162ab0a3f38b8efe347`
- `macro/ETF_FLOW_1d.csv`: `126720c3f57f121dc333134a7f8d01ed98324667a95f5d921336b3ab4d1d2244`
- `macro/GOLD_1d.csv`: `67ed0e9acf37ae63d73f331ea95d3e5ee0f4695ab986672d734fe0bc035e49af`
- `macro/OIL_1d.csv`: `445c76b7ab5099457b0ba5328b7cb3504dcc2598bf59b6cdeb5faff59e864869`
- `macro/SPX_1d.csv`: `2992f10a420066f4de3ec234ff53aa27ba184e4984943058c38b0d6abaad8764`
- `macro/STABLES_1d.csv`: `87021b9170a218d8bc53a487e0ba7906753d9536850074b687d8df6ac8c096aa`
- `macro/TAKER_RATIO_1d.csv`: `46e0a9207566b0de0269997732c81d159153409095370c36f2cf2c568c18a88a`
- `macro/TNX_1d.csv`: `34c465365deb57a09b749312bfd073c1d90cd3c5d5ce857721702c9f5f282119`
- `macro/TOP_TRADER_1d.csv`: `b954d581ed37f438fbf5cd0261dc5f2a3c4b9a4f8c636b4f01d715336b4bfc8a`
- `macro/VIX3M_1d.csv`: `2074c371e27b6fa4591f2ca7f25149bf300f9849080cdfc68466b92c988fd7aa`
- `macro/VIX_1d.csv`: `93c35db79b8c9781aa2177ad575de580aa31a77329eb96150bca3792c20bcad9`
- `macro/YIELD_CURVE_1d.csv`: `12fceeec261f91511bb5982963bde9c35aad3fecc40fec7a15b53083f0a375e6`
- `BTC`: `0cb0e8f87796d53b381808fb173eb635e89d67c35c25487b7b0d356b8db097c3`
- `ETH`: `c5d8e24ae08e10bfd3685c9611096fb3ee07b9dd1d9416c7c5c4b4fe7d91d055`
- `SOL`: `84f3758640ba2b580e41209033cbb16c42f05de1343ff3eb12ee7b0bd303817f`
- `XRP`: `93516b658b35734eb532696fca582a8115f6022aa280e295e231068ae403c1fa`

