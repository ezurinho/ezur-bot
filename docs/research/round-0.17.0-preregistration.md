# Round 0.17.0 pre-registration: the native research agent on the 0.6.0 baseline with new families

Paper research only. No account, no key, no order. Written before the gate runs.

- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to
  2027-05-31 is never opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,
  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.
- Baseline: the 0.6.0 shipped construction (channel_trend channel 30, stop 3 ATR,
  trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1% risk, ADX 14 above 25,
  200-bar trend filter, no Sunday fills, BTC volatility percentile at most 90; rule
  year_pf16_n75_dd30_core; construction corr0_vol048_085; brake 20/100/125) plus the
    round 0.15.0 promotion (chandelier_mode confirm) and the round 0.16.0 promotion (Know Sure Thing confirms the trade).
  - 7 years: 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none.
  - Without the best trade: net 474,883.00 (replay without it: 459,655.30).
  - 2024-2026 fresh: 451 trades, net 90,104.48, closed drawdown 13.38%, marked drawdown 24.69%, losing years none.
  - Daily Sharpe of the baseline replay: 0.1406 (563 days).

## What the agent read

- The deterministic attribution over 868 closed trades. Every feature is read on the entry bar from the 4h candles: weekday, month, hour, ADX(14), RSI(14), ATR(14) as a percent of the close, breakout distance in ATR, volume against its 20-bar average, close strength in the bar range, BTC against its SMA(200), BTC 30-day volatility, market breadth over the five profile coins, ETH/BTC against its SMA(200), correlation with BTC, funding at entry, MFE and MAE in R.
- New families in this round, none touched by an earlier round: the Hurst exponent, the return entropy, the Garman-Klass volatility, the Relative Vigor Index, the Center of Gravity, the Stochastic RSI, the z-score, HYG against its SMA(50), SLV against its SMA(50), SMH against its SMA(50), USDJPY against its SMA(50) and the VXN/VIX ratio.
- HYG, SLV, SMH, USDJPY and VXN are Yahoo daily closes; the Hurst exponent, return entropy, Garman-Klass volatility, Relative Vigor Index, Center of Gravity, Stochastic RSI and z-score values are computed from the coin's own 4h candles. Every daily value is stamped at the next day 00:00 UTC, so a signal on day D never reads a close that was not known yet.
- The memory: 134 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0 and 0.16.0 already tested and failed. The agent never proposes a signature already in memory, and leaves a family alone after two failures. The catalog now maps the Hurst exponent, the return entropy, the Garman-Klass volatility, the Relative Vigor Index, the Center of Gravity, the Stochastic RSI, the z-score, HYG, SLV, SMH, USDJPY and the VXN/VIX ratio to engine params, so the agent can propose ideas no earlier round tested.

### Top mistakes in the baseline book

- CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02
- Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43
- VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73

### Top wins in the baseline book

- funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07
- close streak: none: 6 trades, 17% wins, +1.26 R each, PF 11.27, net +14,553.09
- month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70

## Proposals (pre-registered before the gate)

### 1. Only trade when the return entropy is below 0.9

- Rule: Skip entries when the 50-bar return entropy sits above 0.9 (noisy tape).
- Params: `{"entropy_bars": 50, "entropy_max": 0.9, "entropy_mode": "confirm"}`
- Why: Trades when the return entropy was high lost money: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43.
- Expected: Trading only while the return entropy is below 0.9 raises the 7-year CAGR above 42.21% with drawdowns at or below 14.86% / 18.95%.
- Signature: `18270e1af55115155882799e`

## New family probes (pre-registered before the gate)

The journal had no negative bucket for the new families, so the agent did not propose them. The round still tests one fixed probe per new family through the same gate, so every new family is measured directly instead of only read in the attribution.

### P1. Only trade when the Hurst exponent is above 0.5

- Family: hurst
- Rule: Skip entries when the 100-bar Hurst exponent of returns is below 0.5 (anti-persistent tape).
- Params: `{"hurst_mode": "confirm"}`
- Why: The Hurst exponent from rescaled range analysis reads whether moves persist (above 0.5) or fade (below 0.5); the round tests entries only on a persistent tape.
- Signature: `5caf520e9d2287ba17e74d5f`

### P2. Only trade when the return entropy is below 0.9

- Family: entropy
- Rule: Skip entries when the 50-bar return entropy is above 0.9 (noisy tape).
- Params: `{"entropy_mode": "confirm"}`
- Why: Shannon entropy of the last 50 log returns measures how spread the moves are across bins; low entropy means an ordered tape, high entropy means noise.
- Signature: `1d743b11aec7ce7a6cd425cb`

### P3. Only trade when the Garman-Klass volatility is below 2%

- Family: gk
- Rule: Skip entries when the 20-bar Garman-Klass volatility is above 2% per bar.
- Params: `{"gk_max": 2.0, "gk_mode": "below"}`
- Why: The Garman-Klass estimator uses open, high, low and close to read volatility more efficiently than close-to-close; the round tests entries only in calmer bars.
- Signature: `de249e42f3bfdb92f8a79c0b`

### P4. Relative Vigor Index confirms the trade

- Family: rvi
- Rule: Longs need the Relative Vigor Index (10 bars) above its signal line; shorts need it below.
- Params: `{"rvi_mode": "confirm"}`
- Why: The Relative Vigor Index compares the close-to-open move with the bar range; in an uptrend closes sit near the top of the range and the oscillator stays above its signal.
- Signature: `fc0f8b28e0966ece3ae074c0`

### P5. Center of Gravity confirms the trade

- Family: cog
- Rule: Longs need the Center of Gravity (10 bars) above its signal line; shorts need it below.
- Params: `{"cog_mode": "confirm"}`
- Why: Ehlers Center of Gravity oscillator weights recent prices; it turns before the price and the round tests entries only when it agrees with the trade side.
- Signature: `0881f72abb64e3aeac120599`

### P6. Stochastic RSI confirms the trade

- Family: stochrsi
- Rule: Longs need the Stochastic RSI %K above its %D; shorts need it below.
- Params: `{"stochrsi_mode": "confirm"}`
- Why: The Stochastic RSI applies the stochastic formula to RSI; the round tests entries only when %K is on the trade side of %D.
- Signature: `555b198d8b257f8db7cab779`

### P7. Z-score confirms the trade side

- Family: zscore
- Rule: Longs need the close above its 50-bar mean (z-score above 0); shorts need it below.
- Params: `{"zscore_mode": "confirm"}`
- Why: The z-score reads how far the close sits from its 50-bar mean in standard deviations; the round tests entries only when the price is on the trade side of its mean.
- Signature: `8de4db97d5c10f245432f278`

### P8. Only trade when HYG is above its SMA(50)

- Family: hyg
- Rule: Skip entries when the high yield credit ETF is below its SMA(50).
- Params: `{"hyg_days": 50, "hyg_mode": "all_above"}`
- Why: HYG is the high yield credit ETF; credit risk appetite usually leads or confirms risk assets like crypto.
- Signature: `dfdc9b5f5cc944ac133a5d8c`

### P9. Only trade when SLV is above its SMA(50)

- Family: slv
- Rule: Skip entries when the silver ETF is below its SMA(50).
- Params: `{"slv_days": 50, "slv_mode": "all_above"}`
- Why: Silver is a hard-asset and reflation proxy; the round tests entries only while SLV trends above its SMA(50).
- Signature: `08d5ca460a8bc1b3c8f5787b`

### P10. Only trade when SMH is above its SMA(50)

- Family: smh
- Rule: Skip entries when the semiconductor ETF is below its SMA(50).
- Params: `{"smh_days": 50, "smh_mode": "all_above"}`
- Why: Semiconductors are the high-beta growth sleeve of the equity market; the round tests entries only while SMH trends above its SMA(50).
- Signature: `1e68a7cdf094d8830dd0b338`

### P11. Only trade when USDJPY is above its SMA(50)

- Family: usdjpy
- Rule: Skip entries when the dollar-yen pair is below its SMA(50).
- Params: `{"usdjpy_days": 50, "usdjpy_mode": "all_above"}`
- Why: The dollar-yen pair is the carry-trade gauge; a rising dollar against the yen usually goes with risk-on.
- Signature: `e8744f0f335e275c6257d705`

### P12. Only trade when the VXN/VIX ratio is below 1

- Family: vxn
- Rule: Skip entries when the tech implied volatility ratio is above 1.
- Params: `{"vxn_min": 1.0, "vxn_mode": "below"}`
- Why: VXN is the Nasdaq implied volatility index; when it sits above VIX the options market expects more stress in tech than in the broad market.
- Signature: `e81df8b48d890373379804da`

## The gate (every bar must pass)

1. Strategy backtest on the 28 base coins with the real engine (4h candles, 2020-01-01 to 2026-12-01, 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP).
2. Portfolio replay with the shipped construction and brake.
3. Bars: 7-year CAGR above 42.21%; closed drawdown at most 14.86%; marked drawdown at most 18.95%; no losing year; at least 300 trades; net without the best trade above 209,119.74; 2024-2026 fresh net above 84,404.17 with closed drawdown at most 14.86% and marked drawdown at most 21.69%; no fresh losing year.
4. Re-run on the 40-coin pool with the same bars.
5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% (or the difference is explained by the live engine's slot cap, the same rule the research rounds use).
6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing year at most 10%, median return above 0, p95 drawdown at most 20%.
7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds positive and the out-of-sample profit factor at least 1.3.
8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal tested and the 198 ideas of rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0 and 0.16.0 (211 or more trials); Bonferroni p below 0.05 / trials.

### The bars are the 0.6.0 strategy plus the 0.15.0 and 0.16.0 promotions measured the same way

The bars were measured in round 0.17.0 through this same gate pipeline: the single-symbol engine rows on the 28 base coins with the 0.6.0 params, the round 0.15.0 promotion (chandelier_mode confirm), the round 0.16.0 promotion (Know Sure Thing confirms the trade) and the shipped replay. That baseline is 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, net without the best trade 209,119.74, 2024-2026 fresh 425 trades and net 84,404.17 with drawdowns 14.86% / 21.69%, daily Sharpe 0.14450 over 452 days.
The 0.6.0 research numbers (868 trades, net 593,086.23, CAGR 58.13%) came from the 0.2.76 rows replay. The engine rows are lower because the engine's 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws down 25%. Comparing a proposal's engine rows to the 0.2.76 replay would be apples to oranges, so the bars are the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 strategy plus the 0.15.0 and 0.16.0 promotions on the same pipeline.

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
- `macro/EEM_1d.csv`: `0540a0ca34781078c56d07c339f2a4869779dde759914c4a349e49e5851af633`
- `macro/ETF_FLOW_1d.csv`: `126720c3f57f121dc333134a7f8d01ed98324667a95f5d921336b3ab4d1d2244`
- `macro/GOLD_1d.csv`: `67ed0e9acf37ae63d73f331ea95d3e5ee0f4695ab986672d734fe0bc035e49af`
- `macro/HYG_1d.csv`: `7ef4bfc3e0fb06ad00c758c74b6b0ccd566fc7685d2ad52dfdac8fda712fea9b`
- `macro/MOVE_1d.csv`: `29c6f5e4da20fe029eabd66868e18418bacce0bc24db344b6046deb09f3f3bfc`
- `macro/OIL_1d.csv`: `445c76b7ab5099457b0ba5328b7cb3504dcc2598bf59b6cdeb5faff59e864869`
- `macro/RUT_1d.csv`: `2041cb3220521238e1b1ac5ac81f805778c9c8d7c0f5aaf0911d124a237f7640`
- `macro/SKEW_1d.csv`: `e04f3650612817db5e7cc3af04086abce0a611371f42747b9270eb0577f30ec1`
- `macro/SLV_1d.csv`: `1adb9e05288d5869f80bf3a0ef8623fafc01f086435e75b818e6cabc89e8f9be`
- `macro/SMH_1d.csv`: `3c9cd32c3a9ac30df0d06f331cb343d7bc4523e529e734f95e9996366c7b947b`
- `macro/SPX_1d.csv`: `2992f10a420066f4de3ec234ff53aa27ba184e4984943058c38b0d6abaad8764`
- `macro/STABLES_1d.csv`: `87021b9170a218d8bc53a487e0ba7906753d9536850074b687d8df6ac8c096aa`
- `macro/TAKER_RATIO_1d.csv`: `46e0a9207566b0de0269997732c81d159153409095370c36f2cf2c568c18a88a`
- `macro/TLT_1d.csv`: `b046e02c21982c62e8c97d834a53a32f48663447fbf16edf0e3f44acdb9f1bc8`
- `macro/TNX_1d.csv`: `34c465365deb57a09b749312bfd073c1d90cd3c5d5ce857721702c9f5f282119`
- `macro/TOP_TRADER_1d.csv`: `b954d581ed37f438fbf5cd0261dc5f2a3c4b9a4f8c636b4f01d715336b4bfc8a`
- `macro/USDJPY_1d.csv`: `dff69500c76cb19e2e6ab3d3b6098139ebbbb9390f3a78ff47409c8a9c1dad15`
- `macro/VIX3M_1d.csv`: `2074c371e27b6fa4591f2ca7f25149bf300f9849080cdfc68466b92c988fd7aa`
- `macro/VIX9D_1d.csv`: `13c44d806cd5535473f24d5abe9b1204efc0bcd64027ebfbfb3d86b497384c1b`
- `macro/VIX_1d.csv`: `93c35db79b8c9781aa2177ad575de580aa31a77329eb96150bca3792c20bcad9`
- `macro/VVIX_1d.csv`: `a17f35339d11806d2b9d15ead77962855110a79c1f5ba634783c3229eefb4ad4`
- `macro/VXN_1d.csv`: `f6e46bedf39288b0e1c2d0bc1d8e00a1161ceae2a3b2ef28ce6804cf53e43dc2`
- `macro/WGMI_1d.csv`: `d1d36877de73e3ea1fa4fc462d4e79ee0a57d1308eb05438c0a95b44f0689c43`
- `macro/YIELD_CURVE_1d.csv`: `12fceeec261f91511bb5982963bde9c35aad3fecc40fec7a15b53083f0a375e6`
- `BTC`: `0cb0e8f87796d53b381808fb173eb635e89d67c35c25487b7b0d356b8db097c3`
- `ETH`: `c5d8e24ae08e10bfd3685c9611096fb3ee07b9dd1d9416c7c5c4b4fe7d91d055`
- `SOL`: `84f3758640ba2b580e41209033cbb16c42f05de1343ff3eb12ee7b0bd303817f`
- `XRP`: `93516b658b35734eb532696fca582a8115f6022aa280e295e231068ae403c1fa`

