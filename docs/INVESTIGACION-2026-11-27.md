# Research — what advantages have real evidence in crypto

**Fecha:** 2026-11-27
**Use:** input to decide the next family in the laboratory. It is not a
investment recommendation; It is a map of evidence with its biases.

## Resumen ejecutivo

Eight families reviewed. Only two have out-of-sample evidence with costs:
the **carry cross-sectional funding** (modest, Sharpe ~0.4, high PBO) and the
**TSMOM long-only** (Sharpe ~1.5 in a wide basket, but it is beta and is
concentrated in bullish markets). The rest or no peer-reviewed evidence
(Coinbase premium), or the effect is real but not payable after costs
(order flow, 15m reversal, waterfalls), or depends on proprietary data
(on-chain) o de superficies de opciones que no se pueden reconstruir gratis.

## 1. Carry de funding y basis

- **BIS WP 1087 / Management Science 2026 (Schmeling, Schrimpf, Todorov):** carry
  medio >10 % anual, picos 40-60 %, muestra 2019-2022; cash-and-carry Sharpe
  0.59 before costs; high carry predicts crashes and liquidations.
  https://www.bis.org/publ/work1087.htm
- **Chi (2023, Journal of Futures Markets):** factor basis high-minus-low
  +329 % anualizado bruto, +305 % neto de 5 pb, t=7,10, Sharpe 3,82; max DD
  99,9 %; el efecto desaparece a horizontes semanales/mensuales.
  https://onlinelibrary.wiley.com/doi/full/10.1002/fut.22425
- **Franz & Schmeling (2021):** el carry de funding predice retornos de BTC y en
  the cross section of 51 coins; It is a short WP, without costs or formal OOS.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3774118
- **Bryan Vine (2026, no revisado):** 30 perpetuos, 2023-2026; el carry de nivel
  gives +5.6%/year and dies in 2026; the cross-sectional long-low/short-high factor
  has Sharpe OOS 0.39, PBO 0.81, DSR 0.63. It is the best direct test and still
  no supera un umbral serio.
  https://bryanvine.github.io/alpha-research/paper2.html
- **Ichikawa & Nakagawa (2026):** 28 perpetuos Hyperliquid, 2024-2026; carry puro
  -2.9%/year before costs: funding +11.7% eaten by price -14.6%.
  https://www.jstage.jst.go.jp/article/jsaisigtwo/2026/FIN-037/2026_168/_pdf/-char/ja
- **Mtrinkner (2026):** point-in-time panel, net -78.9%; 77% of the
  loss comes from 10 weeks of alts rally; the IC is nullified when correcting
  supervivencia. https://github.com/mtrinkner/crypto-funding
- **Talos (2026):** annualized BTC funding went from 20-40% in 2024 to 3-5%
  en 2026, cerca o por debajo de T-bills.
  https://www.talos.com/insights/following-the-funding-the-shift-towards-the-equity-basis-trade

**Reading:** carry level no longer pays; the cross-sectional survives with
Sharpe ~0.4 and PBO 0.81, and its short leg is a short-momentum that suffers in the
rallies. If tested, z-score by contract, vol-targeting and measure price and
funding por separado.

## 2. Momentum

- **Han, Kang & Ryu (2024):** 2013-2023, 28 days/5 days, 15 bp per operation;
  TSMOM long-only Sharpe 1.51 net vs. 0.85 of the market, in position only the
  48% of the time, best in 8 out of 10 years. The short leg loses money.
  https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf
- **Grobys & Sapkota (2019):** momentum cross-sectional no significativo en 143
  monedas, 2014-2018.
- **Springer (2025):** todas las estrategias de momentum fallaron en 2022-2023.
- **Han et al. (2024):** of 21 cross-sectional portfolios, 5 are liquidated and only 6
  they beat the market; the top-5% stops working from 2021.
- **Arefev (2026):** net replication of costs in 832 perpetuals; the spread
  gross 0.573%/week is on the order of the cost 0.40 pp/week and disappears.
  https://papers.ssrn.com/sol3/Delivery.cfm?abstractid=7404139

**Reading:** the TSMOM long-only is the only piece with clean evidence, but it is
beta and depends on the regimen; cross-sectional is dead after 2021.

## 3. Coinbase premium y flujos de ETF

- **Fabus et al. (2026):** ETF flow appears to predict returns only if
  misalign the timestamp; with a window after the public flow, the
  coefficient falls to 1.67 and the R² to 0.036; the inverse relationship (past return →
  flow) is the significant one.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7545019
- **Ashish (2026):** VAR 2024-2025; los flujos de ETF **no** Granger-predicen
  BTC (p=0.325-0.943); BTC does predict flows.
  https://spectrum.library.concordia.ca/id/eprint/997714/1/Ashish_MSc_F2026.pdf

**Reading:** there is no evidence of directional alpha; the premium is in part
consequence of the institutional movement and flow going through OTC.

## 4. Order flow

- **Anastasopoulos et al. (2026, Journal of Empirical Finance):** 82 monedas,
  2018-2022; contemporary order flow explains 10.4% daily and 19.6% weekly;
  the laggard contributes 0.2% daily and 0.9% weekly; Sharpe 2.14 gross, no costs
  verificados.
- **Quantitative Finance (2025):** no latency trading strategy is
  profitable after taker fees.
- **Digital Finance (2022):** real sub-1s predictability, profitable only with fee
  de maker extrema.
- **Imbalance Labs:** rank-IC 0,0498 a 1 min → 0,0030 a 60 min (-94 %).

**Lectura:** es un juego de market making/latencia; no de bot horario.

## 5. On-chain

- **Grobys, Näsman & Sandretto (2026):** MVRV Z-score, NUPL y CVDD,
  2013-2025; Sharpe 0,45 B&H → 1,28 con MVRV Z; umbrales elegidos in-sample y
  solo 3 ciclos.
  https://www.sciencedirect.com/science/article/pii/S0275531926002138
- **Journal of Banking & Finance (2022):** reservas de exchanges predicen
  returns and volatility better than other factors, but the data is
  CryptoQuant (payment) and clustering is proprietary.

**Reading:** the best evidence depends on expensive data and few cycles; it's not
the path to this laboratory.

## 6. Opciones

- **Quantitative Finance (2024):** Deribit's risk rewards are negative and
  significativos; vender volatilidad paga a largo plazo.
- **Journal of Empirical Finance (2023):** the RV-IV spread is negative and higher
  than in the S&P 500, but order imbalance does not predict direction.
- **Finance Research Letters (2026):** IV y slope mejoran el forecast de RV,
  but no sign predicts the direction.
- **Bryan Vine (2026):** Harvest Sharpe drops from 1.53 to ~0 with estimators
  Parkinson/Garman-Klass y decae a ~0 en 2024-2026.

**Reading:** the premium exists, but the surface cannot be reconstructed
free executable history and the harvest depends on the estimator.

## 7. Liquidations and reversal

- **De Nicola (2021):** autocorrelation of returns -0.14 (1 min) to -0.007
  (1 day); The greater the movement, the greater the reversal.
- **arXiv 2608.21888 (2026):** 90% of crypto pairs show reversal
  significant at 15m vs 2.7% of shares; AUC OOS 0.536; holdout 6 months
  +0.020; **"persists at a non-exploitable size under reference costs"**.
- **Cascada 10-oct-2025:** $19B de OI evaporado, $8,55B liquidados, BTC -7,9 %,
  bounce +4.2% in 24h, spreads ×20 during peak.

**Reading:** mechanically documented, financially not payable for a bot
slow; only with pre-placed passive limit orders.

## 8. Intraday seasonality

- **Review of Quantitative Finance and Accounting (2024):** 1.940 pares, 38
  exchanges; maximum returns 15:00-16:00 UTC, minimum 01:00-05:00; volume and
  volatilidad pican 16:00-17:00.
- **Grobys et al. (2024):** there is no robust seasonality in returns with 500
  coins; The Monday effect disappears after 2015.
- **FRL (2026):** the day-of-week effects are concentrated in a few hours and are
  asset-specific, not persistent anomalies.

**Reading:** serves to **execute** (liquidity, spread), not to predict.

## Ranking for this laboratory

1. **Carry cross-sectional funding** — free data, dollar-neutral, unique
   OOS test with positive costs (Sharpe 0.39), but PBO 0.81 and short leg of
   momentum. Already tested in H5, which when measuring its nullity turned out to be a ** gamble
   price with funding bias** —its carry leg loses alone—; the variant
   raw died at DSR 0.54.
2. **TSMOM long-only** — cleaner net evidence, trivial implementation, but
   It is beta and focuses on bulls. Already tested on H6; lost at OOS.
3. **Opportunistic level carry** — activate only with annualized funding >15-20%
   (90th percentile); the current level (3-5%) doesn't pay and the tail is lethal.

## Lo que no se puede verificar

- If the Sharpe 2.14 of order flow is net of commissions.
- Los coeficientes exactos de "Loaded for bear" (JBF 2022).
- The complete historical availability of `allForceOrders` on Binance.
- The construction detail of Franz & Schmeling (abstract only).

## Consequence for the plan

The two best candidates in the literature have already been measured and failed in OOS
(H5 and H6). The next hypothesis should not be another price/funding variant
about the same 20 names: need new data (order flow added,
opciones, on-chain) o un universo distinto (small caps, multi-venue). Y debe
declare yourself in `docs/TRIALS.md` before measuring: there are already 50 variants.
