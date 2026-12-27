# Round 0.18.0 research: what the public sources say

Paper research only. This page collects the web research that picks the twelve new families
of round 0.18.0, before the gate runs. Six are indicators computed from the coin's own 4h
candles; six are daily macro series from Yahoo.

## Why these families

Every earlier round added families the gate had not seen; 0.18.0 keeps that rule and picks
families that are different in kind from the ones already tested: a power read against a
moving average (Elder Ray), a double smoothed momentum (True Strength Index), a cycle of a
MACD (Schaff Trend Cycle), a composite of fast RSI, streak and rank (Connors RSI), a three
timeframe oscillator (Ultimate Oscillator) and an adaptive moving average slope (KAMA).
On the macro side: broad commodities (DBC), energy equity (XLE), China large caps (FXI), the
Aussie against the yen (AUDJPY), high yield credit (JNK) and utilities (XLU).

## Sources

Twelve families no earlier round touched: six indicators computed from the coin's own 4h bars,
six macro series from Yahoo daily closes.

## Indicators (from 4h candles)

1. **Elder Ray (Bull Power / Bear Power)** — Bull Power = high - EMA(13), Bear Power = low - EMA(13).
   Sources: TC2000 help "Elder Ray Bull & Bear Power"; Investopedia "Elder-Ray Indicator";
   Incredible Charts "Elder Ray Index". The round can test "longs need Bull Power above 0 and Bear
   Power rising" or a Bear Power floor.
2. **True Strength Index (TSI)** — double-smoothed momentum (25, 13 EMAs), signal line 13.
   Sources: QuantifiedStrategies "True Strength Index"; QuantifiedTrader backtest page;
   SEPT Investing "Does the True Strength Index crossover strategy work?".
3. **Schaff Trend Cycle (STC)** — MACD with stochastic normalization, 0..100, buy above 25 and
   sell below 75. Sources: Trading Technologies library "Schaff Trend Cycle (STC)"; OANDA
   "Advanced cycle trading: DPO, Schaff Trend Cycle"; Doug Schaff "Introducing the Schaff Trend Cycle".
4. **Connors RSI (CRSI)** — average of RSI(3), RSI of the streak length and the percent rank of the
   last return. Sources: Backtrader recipe "Connors RSI"; StockCharts ChartSchool "ConnorsRSI";
   Wickra docs "Connors RSI".
5. **Ultimate Oscillator** — three timeframes weighted (7, 14, 28) by Larry Williams.
   Sources: Wikipedia "Ultimate oscillator"; StockCharts "Ultimate Oscillator"; Fidelity learning center.
6. **Kaufman Adaptive Moving Average (KAMA) slope** — adaptive smoothing by efficiency ratio.
   Sources: StockCharts "Kaufman's Adaptive Moving Average (KAMA)"; TradingView KAMA script;
   CMAHub "Kaufman adaptive moving average".
   (Backups: Bollinger bandwidth, Twiggs Money Flow, Donchian width, Market Facilitation Index:
   StockCharts "Bollinger Band Squeeze"; Investopedia "How To Profit From the Bollinger Squeeze";
   Incredible Charts "Twiggs Money Flow"; LuxAlgo "Donchian Width"; MQL5 "Market Facilitation Index".)

## Macro series (Yahoo daily closes, 2016-12-27..2026-12-24 unless noted)

1. **DBC** (Invesco DB Commodity Index Tracking Fund) — broad commodities.
   Sources: DAMANTIS, "Inflation hit 9%: which assets kept up?"; unstructuredalpha DBC exposure page;
   USCF "Cryptocurrencies are not commodities".
2. **XLE** (Energy Select Sector SPDR) — energy equity sleeve.
   Sources: Spark "Bitcoin vs Energy ETFs"; PortfoliosLab "XLE vs BTC-USD"; State Street XLE page.
3. **FXI** (iShares China Large-Cap) — China equity risk appetite.
   Sources: Adalytica "China Equities Stabilize as West Reprices Risk"; Longbridge flows note;
   "The Global Liquidity Tracker" (Oct 2026).
4. **AUDJPY** (Yahoo AUDJPY=X, starts 2016-12-26) — classic risk-on / carry gauge.
   Sources: CoinDesk 2025-04-17, "Bitcoin behaves more like the AUD-JPY FX market risk gauge";
   Mason Stevens "Cross-Market Correlation"; Spectra Markets "Correlation Mediation".
5. **JNK** (SPDR Bloomberg High Yield Bond ETF) — high yield credit.
   Sources: MCH Analysis "Credit is not confirming equities near their highs"; TradeSmrt
   "High-Yield Credit Spread Signal: HYG/LQD"; TraderFeed "Learning From Relative Performance".
6. **XLU** (Utilities Select Sector SPDR) — defensive rotation gauge.
   Sources: TradingView XLU ideas; LeadLagReport "The Board Turns Defensive"; StockCharts
   "Utilities, Staples, and Health Care: Are Defensive Sectors Signaling Market Trouble?".
   (Backups checked on Yahoo but not chosen: LQD, HG=F, KWEB, EWJ, UUP, SPY.)

All the Yahoo symbols returned 2513 daily closes (AUDJPY 2603) from 2016-12-27 to 2026-12-24.

## Extra sources (second pass)

- **Elder Ray**: Phemex Academy, "Elder Ray Index Explained: Bitcoin's 5.5% Bear Power";
  TerminalCripto, "Elder Ray: two forces measured against consensus value";
  TradingView, "Normalizing Elder Ray: A Bull Versus Bear Balance Study".
- **True Strength Index**: QuantifiedStrategies, "True Strength Index (TSI): Formula, Settings and
  Strategy"; PineScriptForge, "ZB True Strength Index (TSI) Backtest"; SSRN 4708400, "Efficacy of
  a Mean Reversion Trading Strategy Using True Strength Index".
- **Schaff Trend Cycle**: PineScriptForge, "MNQ Schaff Trend Cycle Backtest" (57.6% win rate,
  1.96 profit factor over 304 trades); MQL5 blog "Stable H1 Back Test Results on 28 Forex Pairs";
  Bubble Analytics, "We Created a Trading Strategy With The CCI + Schaff Trend Cycle".
- **Connors RSI**: QuantifiedStrategies, "Connors RSI Strategy: Formula, Rules & Backtest
  Results"; MarketInOut, "Larry Connors RSI-2 Backtest"; r/algotrading backtest thread.
- **Ultimate Oscillator**: QuantifiedStrategies, "Ultimate Oscillator Indicator Trading Strategy
  (Backtest, Trading Rules And Example)"; Fidelity learning center "Ultimate Oscillator".
- **KAMA**: QuantifiedStrategies, "Adaptive Moving Average Strategy: KAMA Settings & Backtest";
  David Borst, "Kaufman Adaptive Moving Average and ATR Long Position Strategy".
- **AUDJPY**: Physica A (2025) "Risk spillover between cryptocurrencies and traditional
  currencies: an analysis based on neural network quantile regression"; IJFS 13(1):24,
  "Financial Markets Effect on Cryptocurrency Volatility"; North American Journal of Economics
  and Finance (2025), "Dynamic spillover analysis between FX and cryptocurrency markets".
- **Credit spreads / JNK**: THQ Research, "Do high-risk corporate bond spreads lead Bitcoin?";
  European Financial Management (2025), "State-Dependent Relationship Between Cryptocurrency
  Returns and Credit Spreads"; TON618 Capital, "What Actually Drives Bitcoin".

## What the round will test (pre-registered probes)

1. Elder Ray confirms the trade (`elder_ray_mode: confirm`): longs need Bull Power and Bear Power above 0.
2. True Strength Index confirms the trade (`tsi_mode: confirm`).
3. Schaff Trend Cycle confirms the trade (`stc_mode: confirm`, lines 25 and 75).
4. Connors RSI stays below 70 (`connors_mode: below`, `connors_max: 70`).
5. Ultimate Oscillator confirms the trade (`uo_mode: confirm`, line 50).
6. Only trade when KAMA is rising (`kama_mode: above`, `kama_min: 0`).
7. Only trade when DBC is above its SMA(50).
8. Only trade when XLE is above its SMA(50).
9. Only trade when FXI is above its SMA(50).
10. Only trade when AUDJPY is above its SMA(50).
11. Only trade when JNK is above its SMA(50).
12. Only trade when XLU is below its SMA(50).

The gate is the same one every round uses: 28 base coins with the real engine, the 40-coin
pool, the engine check, Monte Carlo, walk-forward and multiple testing, against the baseline
measured through the same pipeline (706 trades, net 269,082.91, 42.21% a year, closed
drawdown 14.86%, marked drawdown 18.95%). Paper only; the forward test stays the gate.
