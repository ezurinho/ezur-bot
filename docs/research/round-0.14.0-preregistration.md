# Round 0.14.0 pre-registration: the native research agent on the 0.6.0 baseline with new families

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
- New families in this round, none touched by an earlier round: the Parabolic SAR, the Keltner channel, Williams %R, the rate of change, the Aroon oscillator, Chaikin Money Flow, the Awesome Oscillator, Parkinson range volatility, the MOVE index against its SMA(50), the SKEW index against its SMA(50), the Russell 2000 against its SMA(200) and ARKK against its SMA(50).
- The MOVE index is the Yahoo ^MOVE close, the SKEW index is the Yahoo ^SKEW close, the Russell 2000 is the Yahoo ^RUT close and ARKK is the Yahoo ARKK close; the Parabolic SAR, Keltner, Williams %R, rate of change, Aroon, Chaikin Money Flow, Awesome Oscillator and Parkinson volatility values are computed from the coin's own 4h candles. Every daily value is stamped at the next day 00:00 UTC, so a signal on day D never reads a close that was not known yet.
- The memory: 110 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0 and 0.13.0 already tested and failed. The agent never proposes a signature already in memory, and leaves a family alone after two failures. The catalog now maps the Parabolic SAR, the Keltner channel, Williams %R, the rate of change, the Aroon oscillator, Chaikin Money Flow, the Awesome Oscillator, Parkinson volatility, the MOVE index, the SKEW index, the Russell 2000 and ARKK to engine params, so the agent can propose ideas no earlier round tested.

### Top mistakes in the baseline book

- CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02
- Bollinger %B: mid: 57 trades, 16% wins, -0.40 R each, PF 0.12, net -60,263.56
- RSI: mid: 83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03

### Top wins in the baseline book

- funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07
- close streak: none: 6 trades, 17% wins, +1.26 R each, PF 11.27, net +14,553.09
- month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70

## Proposals (pre-registered before the gate)

### 1. Only trade when the close is above the Ichimoku cloud

- Rule: Skip entries when the close is not above the Ichimoku cloud (9, 26, 52).
- Params: `{"ichi_mode": "above"}`
- Why: Trades when the close was inside the cloud lost money: 46 trades, 24% wins, -0.07 R each, PF 0.89, net -3,198.49.
- Expected: Trading only above the Ichimoku cloud raises the 7-year CAGR above 40.45% with drawdowns at or below 15.93% / 20.00%.
- Signature: `90848552dfc14ab9a2fd98f8`

## New family probes (pre-registered before the gate)

The journal had no negative bucket for the new families, so the agent did not propose them. The round still tests one fixed probe per new family through the same gate, so every new family is measured directly instead of only read in the attribution.

### P1. Parabolic SAR confirms the trade

- Family: psar
- Rule: Longs need the Parabolic SAR (0.02, 0.2) below the close; shorts need it above.
- Params: `{"psar_mode": "confirm"}`
- Why: Parabolic SAR trails the price with an accelerating stop; a breakout against the SAR dots is often a fake. The journal had no Parabolic SAR bucket, so the round tests the idea directly.
- Signature: `8dffa3eec13a57c443f47ea6`

### P2. Keltner channel confirms the trade

- Family: keltner
- Rule: Longs need the close at or above the Keltner midline; shorts need it at or below.
- Params: `{"keltner_mode": "confirm"}`
- Why: The Keltner channel wraps an EMA in ATR bands; the round tests entries only when the close sits on the trade side of the midline.
- Signature: `a39e2bd27e38ff1a4e214661`

### P3. Williams %R confirms the trade

- Family: williams_r
- Rule: Longs need Williams %R (14) at or above -50; shorts need it at or below -50.
- Params: `{"willr_mode": "confirm"}`
- Why: Williams %R reads where the close sits in the 14-bar range; the round tests entries only when the oscillator is on the trade side of -50.
- Signature: `07a01b82406f2c17b9f5e00e`

### P4. Rate of change confirms the trade

- Family: roc
- Rule: Longs need the 20-bar rate of change above 0%; shorts need it below 0%.
- Params: `{"roc_mode": "confirm"}`
- Why: The rate of change measures the 20-bar momentum in percent; the round tests entries only when the move is on the trade side.
- Signature: `ca0ac7cf1b6f68fb73407c1d`

### P5. Aroon confirms the trade

- Family: aroon
- Rule: Longs need the Aroon oscillator (25) above 0; shorts need it below 0.
- Params: `{"aroon_mode": "confirm"}`
- Why: The Aroon oscillator compares how recently the high and the low were set; the round tests entries only when the recent extreme is on the trade side.
- Signature: `4c4192906bd231c000283c5a`

### P6. Chaikin Money Flow confirms the trade

- Family: cmf
- Rule: Longs need Chaikin Money Flow (20) above 0; shorts need it below 0.
- Params: `{"cmf_mode": "confirm"}`
- Why: Chaikin Money Flow weights the close position in each bar by volume; the round tests entries only when the money flow is on the trade side.
- Signature: `b226eae2e09b70b7d3d58f0b`

### P7. Awesome Oscillator confirms the trade

- Family: awesome_oscillator
- Rule: Longs need the Awesome Oscillator (5, 34) above 0; shorts need it below 0.
- Params: `{"ao_mode": "confirm"}`
- Why: The Awesome Oscillator compares the 5-bar and 34-bar median price; the round tests entries only when the fast median is on the trade side.
- Signature: `4e9ea63107d8f5408363b7b0`

### P8. Parkinson volatility cap 2%

- Family: parkinson
- Rule: Skip entries when the 14-bar Parkinson range volatility is above 2% per bar.
- Params: `{"parkinson_max": 2.0, "parkinson_mode": "below"}`
- Why: Parkinson volatility reads the high-low range instead of closes; above 2% per 4h bar the move is already wild. The round caps it at 2%.
- Signature: `b4801509ddff1d183599b382`

### P9. Only trade when the MOVE index is below its SMA(50)

- Family: move_index
- Rule: Skip entries when the MOVE bond volatility index is above its SMA(50).
- Params: `{"move_days": 50, "move_mode": "all_below"}`
- Why: The MOVE index is the bond market's fear gauge; the round tests entries only while it sits below its 50-day average.
- Signature: `40a5bcb4459f85888e4e9089`

### P10. Only trade when the SKEW index is below its SMA(50)

- Family: skew_index
- Rule: Skip entries when the CBOE SKEW index is above its SMA(50).
- Params: `{"skew_days": 50, "skew_mode": "all_below"}`
- Why: The SKEW index prices tail risk in the S&P 500; the round tests entries only while it sits below its 50-day average.
- Signature: `de44d197a14093a12c5081de`

### P11. Only trade when the Russell 2000 is above its SMA(200)

- Family: russell_2000
- Rule: Skip entries when the Russell 2000 small caps index is below its SMA(200).
- Params: `{"rut_days": 200, "rut_mode": "all_above"}`
- Why: Small caps lead risk appetite; the round tests entries only while the Russell 2000 sits above its 200-day average.
- Signature: `838b4a3c7c4ff1c6b6ee8d40`

### P12. Only trade when ARKK is above its SMA(50)

- Family: arkk
- Rule: Skip entries when the ARK Innovation ETF is above its SMA(50).
- Params: `{"arkk_days": 50, "arkk_mode": "all_above"}`
- Why: ARKK is a proxy for high-beta growth appetite; the round tests entries only while it sits above its 50-day average.
- Signature: `a42da8959f1aee2371139cfc`

## The gate (every bar must pass)

1. Strategy backtest on the 28 base coins with the real engine (4h candles, 2020-01-01 to 2026-12-01, 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP).
2. Portfolio replay with the shipped construction and brake.
3. Bars: 7-year CAGR above 40.45%; closed drawdown at most 15.93%; marked drawdown at most 20.00%; no losing year; at least 300 trades; net without the best trade above 188,730.64; 2024-2026 fresh net above 73,631.16 with closed drawdown at most 15.93% and marked drawdown at most 23.11%; no fresh losing year.
4. Re-run on the 40-coin pool with the same bars.
5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% (or the difference is explained by the live engine's slot cap, the same rule the research rounds use).
6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing year at most 10%, median return above 0, p95 drawdown at most 20%.
7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds positive and the out-of-sample profit factor at least 1.3.
8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal tested and the 161 ideas of rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0 and 0.13.0 (174 or more trials); Bonferroni p below 0.05 / trials.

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
- `macro/ARKK_1d.csv`: `f8df092841e0ebc9c2f55baab37937c64fd982761c95e4e9f956cf3d31a96c7d`
- `macro/BTC_BASIS_1d.csv`: `46cf46ee033c944adda6ae913ad8c6288772962767ca6f61b9a7e9750aa1eaac`
- `macro/BTC_OI_1d.csv`: `b0268c2d17b3cff67817bcba79727fdc826344af55ec0e3dd559c12d7675d39c`
- `macro/CARRY_1d.csv`: `b0c7ff8d629314951dea997008f6d43414d670b6fd6046b6e7a2dfe5b97c404f`
- `macro/COPPER_GOLD_1d.csv`: `b48220b6e693dc94a292e88bb13d42f8c962c9ea91e7d56c9d49bc5bd6b1ebd8`
- `macro/CREDIT_1d.csv`: `f67b95f0980ef8708a573c5b2e4153b58c4e2b3d79168bab75c6e948a6a2ece6`
- `macro/DVOL_1d.csv`: `ae84695012a07259bd9bfbdab34c5a841a998ad856ac150f7002bdd9f58e825f`
- `macro/DXY_1d.csv`: `f7caeb44e1aff1442f22fc1897ed70c104de1afd81b70162ab0a3f38b8efe347`
- `macro/ETF_FLOW_1d.csv`: `126720c3f57f121dc333134a7f8d01ed98324667a95f5d921336b3ab4d1d2244`
- `macro/GOLD_1d.csv`: `67ed0e9acf37ae63d73f331ea95d3e5ee0f4695ab986672d734fe0bc035e49af`
- `macro/MOVE_1d.csv`: `29c6f5e4da20fe029eabd66868e18418bacce0bc24db344b6046deb09f3f3bfc`
- `macro/OIL_1d.csv`: `445c76b7ab5099457b0ba5328b7cb3504dcc2598bf59b6cdeb5faff59e864869`
- `macro/RUT_1d.csv`: `2041cb3220521238e1b1ac5ac81f805778c9c8d7c0f5aaf0911d124a237f7640`
- `macro/SKEW_1d.csv`: `e04f3650612817db5e7cc3af04086abce0a611371f42747b9270eb0577f30ec1`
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

