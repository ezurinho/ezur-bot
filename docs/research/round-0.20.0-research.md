# Round 0.20.0 research: what the public sources say and the gate plan

Paper research only. The twelve families of round 0.20.0, picked from web research before the
gate runs: six indicators computed from the coin's own 4h candles and six daily macro series
from Yahoo.

## Indicators (from 4h candles)

1. **Coppock curve** — the weighted average (10) of the 14-bar and 11-bar rate of change.
   Sources: StockCharts ChartSchool "Coppock Curve"; ETFdb "Coppock Curve: A Simple Indicator
   for Trading ETFs".
2. **Elder Impulse System** — EMA13 slope and MACD histogram slope combined into up / down /
   neutral.
   Sources: StockCharts ChartSchool "Elder Impulse System"; TradingView "Elder Impulse System
   by LazyBear".
3. **ADX rating (ADXR)** — the average of the ADX today and the ADX 14 bars ago.
   Sources: TrendSpider "Average Directional Index Rating (ADXR)"; TA-Lib "Average Directional
   Movement Index Rating".
4. **T3 moving average slope** — Tim Tillson's six-times smoothed EMA; the slope of the last bar.
   Sources: MultiCharts "T3 Average" (Tillson, Technical Analysis of Stocks & Commodities 1998);
   fmz "T3".
5. **Linear regression R²** — the R squared and slope of the close over 20 bars.
   Sources: DailyFX "Filtering Trends with Linear Regression Analysis"; thinkorswim "R2Trend".
6. **Range contraction** — the last bar range against the 7-bar average range (NR7-like).
   Sources: Netpicks "NR5 and NR7 Inside Bar Trading Guide"; TradingView "NR4/NR7 Volatility
   Squeeze & Breakouts"; TradingView "Toby Crabel Contraction Patterns".

## Macro series (Yahoo daily closes)

1. **XLF** — Financial Select Sector SPDR. Sources: Temporos Research "The Rotation from Tech
   to Financials"; CFA Institute "How Do Cryptocurrencies Correlate with Traditional Asset
   Classes?".
2. **XLK** — Technology Select Sector SPDR. Sources: State Street XLK page; Yahoo Finance XLK
   article.
3. **LQD** — iShares iBoxx Investment Grade Corporate Bond ETF. Sources: iShares LQD page; S&P
   Global Ratings note on iShares fixed income funds.
4. **GVZ** — Cboe Gold ETF Volatility Index. Sources: Cboe GVZ dashboard; Investing.com GVZ.
5. **EWJ** — iShares MSCI Japan ETF. Sources: Yahoo Finance "Japanese Yen ETFs and the Carry
   Trade"; Morningstar EWJ risk page.
6. **XLP** — Consumer Staples Select Sector SPDR (defensive sleeve).

All six Yahoo symbols returned 2513 daily closes from 2016-12-27 to 2026-12-24.

## Gate plan

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way (706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%).
- Probes: one fixed probe per new family; the agent may add its own ideas from the journal.
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing) with two workers for light CPU; resumes from the per-coin
  cache when paused.
- If a probe passes every bar it is promoted to the live paper profile (strategy params only).
