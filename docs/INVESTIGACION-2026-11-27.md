# Research — what advantages have real evidence in crypto

**Date:** 2026-11-27
**Use:** input to decide the next family in the laboratory. It is not a
investment recommendation; it is a map of evidence with its biases.

## Executive summary

Eight families reviewed. Only two have out-of-sample evidence with costs:
the **carry cross-sectional funding** (modest, Sharpe ~0.4, high PBO) and the
**TSMOM long-only** (Sharpe ~1.5 in a wide basket, but it is beta and is
concentrated in bullish markets). The rest either have no peer-reviewed evidence
(Coinbase premium), or the effect is real but not payable after costs
(order flow, 15m reversal, waterfalls), or depends on proprietary data
(on-chain) or options surfaces that cannot be reconstructed for free.

## 1. Funding carry and basis

- **BIS WP 1087 / Management Science 2026 (Schmeling, Schrimpf, Todorov):** carry
  average >10% annually, peaks 40-60%, sample 2019-2022; cash-and-carry Sharpe
  0.59 before costs; high carry predicts crashes and liquidations.
  https://www.bis.org/publ/work1087.htm
- **Chi (2023, Journal of Futures Markets):** factor basis high-minus-low
  +329% annualized gross, +305% net of 5 bp, t=7.10, Sharpe 3.82; max DD
  99.9%; the effect disappears at weekly/monthly horizons.
  https://onlinelibrary.wiley.com/doi/full/10.1002/fut.22425
- **Franz & Schmeling (2021):** funding carry predicts BTC returns and in
  the cross section of 51 coins; it is a short WP, without costs or formal OOS.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3774118
- **Bryan Vine (2026, not reviewed):** 30 perpetuals, 2023-2026; level carry
  gives +5.6%/year and dies in 2026; the cross-sectional long-low/short-high factor
  has Sharpe OOS 0.39, PBO 0.81, DSR 0.63. It is the best direct test and still
  does not pass a serious threshold.
  https://bryanvine.github.io/alpha-research/paper2.html
- **Ichikawa & Nakagawa (2026):** 28 Hyperliquid perpetuals, 2024-2026; pure carry
  -2.9%/year before costs: funding +11.7% eaten by price -14.6%.
  https://www.jstage.jst.go.jp/article/jsaisigtwo/2026/FIN-037/2026_168/_pdf/-char/ja
- **Mtrinkner (2026):** point-in-time panel, net -78.9%; 77% of the
  loss comes from 10 weeks of alt rally; the IC is nullified when correcting
  survivorship. https://github.com/mtrinkner/crypto-funding
- **Talos (2026):** annualized BTC funding went from 20-40% in 2024 to 3-5%
  in 2026, near or below T-bills.
  https://www.talos.com/insights/following-the-funding-the-shift-towards-the-equity-basis-trade

**Reading:** carry level no longer pays; the cross-sectional survives with
Sharpe ~0.4 and PBO 0.81, and its short leg is a short-momentum that suffers in the
rallies. If tested, z-score by contract, vol-targeting and measure price and
funding separately.

## 2. Momentum

- **Han, Kang & Ryu (2024):** 2013-2023, 28 days/5 days, 15 bp per trade;
  TSMOM long-only Sharpe 1.51 net vs. 0.85 of the market, in position only the
  48% of the time, best in 8 out of 10 years. The short leg loses money.
  https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf
- **Grobys & Sapkota (2019):** cross-sectional momentum not significant in 143
  coins, 2014-2018.
- **Springer (2025):** all momentum strategies failed in 2022-2023.
- **Han et al. (2024):** of 21 cross-sectional portfolios, 5 are liquidated and only 6
  they beat the market; the top-5% stops working from 2021.
- **Arefev (2026):** net replication of costs in 832 perpetuals; the spread
  gross 0.573%/week is on the order of the cost 0.40 pp/week and disappears.
  https://papers.ssrn.com/sol3/Delivery.cfm?abstractid=7404139

**Reading:** the TSMOM long-only is the only piece with clean evidence, but it is
beta and depends on the regimen; cross-sectional is dead after 2021.

## 3. Coinbase premium and ETF flows

- **Fabus et al. (2026):** ETF flow appears to predict returns only if
  misalign the timestamp; with a window after the public flow, the
  coefficient falls to 1.67 and the R² to 0.036; the inverse relationship (past return →
  flow) is the significant one.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7545019
- **Ashish (2026):** VAR 2024-2025; ETF flows **do not** Granger-predict
  BTC (p=0.325-0.943); BTC does predict flows.
  https://spectrum.library.concordia.ca/id/eprint/997714/1/Ashish_MSc_F2026.pdf

**Reading:** there is no evidence of directional alpha; the premium is in part
consequence of the institutional movement and flow going through OTC.

## 4. Order flow

- **Anastasopoulos et al. (2026, Journal of Empirical Finance):** 82 coins,
  2018-2022; contemporary order flow explains 10.4% daily and 19.6% weekly;
  the laggard contributes 0.2% daily and 0.9% weekly; Sharpe 2.14 gross, costs not verified.
- **Quantitative Finance (2025):** no latency trading strategy is
  profitable after taker fees.
- **Digital Finance (2022):** real sub-1s predictability, profitable only with extreme
  maker fee.
- **Imbalance Labs:** rank-IC 0.0498 at 1 min → 0.0030 at 60 min (-94%).

**Reading:** it is a market-making/latency game, not an hourly bot.

## 5. On-chain

- **Grobys, Näsman & Sandretto (2026):** MVRV Z-score, NUPL and CVDD,
  2013-2025; Sharpe 0.45 B&H → 1.28 with MVRV Z; thresholds chosen in-sample and
  only 3 cycles.
  https://www.sciencedirect.com/science/article/pii/S0275531926002138
- **Journal of Banking & Finance (2022):** exchange reserves predict
  returns and volatility better than other factors, but the data is
  CryptoQuant (payment) and clustering is proprietary.

**Reading:** the best evidence depends on expensive data and few cycles; it's not
the path to this laboratory.

## 6. Options

- **Quantitative Finance (2024):** Deribit's risk rewards are negative and
  significant; selling volatility pays in the long run.
- **Journal of Empirical Finance (2023):** the RV-IV spread is negative and higher
  than in the S&P 500, but order imbalance does not predict direction.
- **Finance Research Letters (2026):** IV and slope improve the RV forecast,
  but no sign predicts the direction.
- **Bryan Vine (2026):** Harvest Sharpe drops from 1.53 to ~0 with estimators
  Parkinson/Garman-Klass and decays to ~0 in 2024-2026.

**Reading:** the premium exists, but the surface cannot be reconstructed
free executable history and the harvest depends on the estimator.

## 7. Liquidations and reversal

- **De Nicola (2021):** autocorrelation of returns -0.14 (1 min) to -0.007
  (1 day); The greater the movement, the greater the reversal.
- **arXiv 2608.21888 (2026):** 90% of crypto pairs show reversal
  significant at 15m vs 2.7% of shares; AUC OOS 0.536; holdout 6 months
  +0.020; **"persists at a non-exploitable size under reference costs"**.
- **10-Oct-2025 cascade:** $19B of OI evaporated, $8.55B liquidated, BTC -7.9%,
  bounce +4.2% in 24h, spreads ×20 during peak.

**Reading:** mechanically documented, financially not payable for a bot
slow; only with pre-placed passive limit orders.

## 8. Intraday seasonality

- **Review of Quantitative Finance and Accounting (2024):** 1,940 pairs, 38
  exchanges; maximum returns 15:00-16:00 UTC, minimum 01:00-05:00; volume and
  volatility peaks 16:00-17:00.
- **Grobys et al. (2024):** there is no robust seasonality in returns with 500
  coins; The Monday effect disappears after 2015.
- **FRL (2026):** the day-of-week effects are concentrated in a few hours and are
  asset-specific, not persistent anomalies.

**Reading:** serves to **execute** (liquidity, spread), not to predict.

## Ranking for this laboratory

1. **Carry cross-sectional funding** — free data, dollar-neutral, unique
   OOS test with positive costs (Sharpe 0.39), but PBO 0.81 and short leg of
   momentum. Already tested in H5, which when measuring its nullity turned out to be a **price
   gamble with funding bias** — its carry leg loses alone —; the raw
   variant died at DSR 0.54.
2. **TSMOM long-only** — cleaner net evidence, trivial implementation, but
   it is beta and concentrates in bull markets. Already tested in H6; it lost in OOS.
3. **Opportunistic level carry** — activate only with annualized funding >15-20%
   (90th percentile); the current level (3-5%) doesn't pay and the tail is lethal.

## What cannot be verified

- Whether the 2.14 Sharpe of order flow is net of commissions.
- The exact coefficients of "Loaded for bear" (JBF 2022).
- The complete historical availability of `allForceOrders` on Binance.
- The construction detail of Franz & Schmeling (abstract only).

## Consequence for the plan

The two best candidates in the literature have already been measured and failed in OOS
(H5 and H6). The next hypothesis should not be another price/funding variant
about the same 20 names: need new data (order flow added,
options, on-chain) or a different universe (small caps, multi-venue). And it must
be declared in `docs/TRIALS.md` before measuring: there are already 50 variants.
