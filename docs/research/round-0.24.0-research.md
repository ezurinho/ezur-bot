# Round 0.24.0 research: what the public sources say and the gate plan

Paper research only. The twelve families of round 0.24.0, picked from web research before the
gate runs: six indicators computed from the coin's own 4h candles, one calendar rule and five
daily macro series from Yahoo. This round is research only: the paper test strategy stays as it
is even if a probe passes every bar.

## Indicators (from 4h candles)

1. **FRAMA slope** — the Fractal Adaptive Moving Average of John Ehlers: the smoothing constant
   follows the fractal dimension of the last 16 bars, so the line speeds up in a trend and slows
   down in noise; the filter reads the slope of the line in percent (above or below 0). Sources:
   Oxford Strat "Fractal Adaptive Moving Average"; TradingView "Fractal Adaptive Moving Average
   (FRAMA)"; Medium "The Investors Handbook: FRAMA, the full guide"; Aemm Trader "FRAMA".
2. **PPO histogram** — the Percentage Price Oscillator: (EMA(12) − EMA(26)) / EMA(26) × 100,
   minus its 9-bar EMA signal line. The PPO is the MACD in percent, so it compares across coins
   with different prices. Sources: StockCharts ChartSchool "Percentage Price Oscillator (PPO)";
   Investopedia "Mastering the Percentage Price Oscillator"; TradingView "PPO"; MarketInOut
   "PPO histogram".
3. **Stochastic Momentum Index (SMI)** — where the close sits against the middle of the 14-bar
   high-low range, smoothed twice with a 3-bar EMA and scaled from −100 to 100. Sources:
   Thinkorswim "StochasticMomentumIndex" (buy above −40, sell below +40); TradingView "SMI";
   Netpicks "Using the Stochastic Momentum Index"; The Right Trader "SMI".
4. **Polarized Fractal Efficiency (PFE)** — how straight the path was over 10 bars: the straight
   line from the first close to the last close against the sum of the bar-to-bar steps, signed
   by the direction. Sources: Investopedia "Polarized Fractal Efficiency (PFE)"; Thinkorswim
   "PolarizedFractalEfficiency" (above 0 reads an up trend); NinjaTrader "PFE"; TradeStation
   "Polarized Fractal Efficiency".
5. **Renko brick direction** — bricks of one ATR(14) built from the closes; the filter reads the
   direction of the last brick (up or down). Sources: Quantzee "Renko Chart Brick Size";
   JournalPlus "Renko Chart: Brick Size, Reversals"; Wealth-Lab "Backtesting using Renko
   Chart"; QuantConnect "Renko Brick Size by ATR".
6. **Chande Forecast Oscillator (CFO)** — the 14-bar linear regression forecast against the
   close, in percent: (forecast − close) / close × 100. Sources: LightningChart "Chande
   Forecast Oscillator"; GoCharting "Chande Forecast Oscillator"; LuxAlgo "Chande Forecast
   Oscillator"; ArrowAlgo "Chande Forecast Oscillator (CFO): Algo Trading Guide".

## Calendar rule

1. **Options expiration week** — the Monday to Friday week of the third Friday of the month.
   The filter skips that week (or only trades it). Sources: Quantpedia "Option-Expiration Week
   Effect" (large-cap stocks with active options show higher returns in expiration weeks);
   ChartingLens "Options Expiration Week: Does OPEX Move the S&P 500?" (1990-2026: +0.22% in
   OPEX weeks against +0.23% in ordinary weeks, so the effect is small); ScienceDirect "Stock
   returns on option expiration dates"; Schwab "Options Expiration". For crypto the monthly
   Deribit expiry is the same third-Friday week (CoinDesk "Bitcoin traders cling to hedges as
   $10.6 billion expiry nears"; CoinGlass "Max Pain").

## Macro series (Yahoo daily closes)

1. **Semiconductors (SOXX/SPX)** — the iShares Semiconductor ETF against the S&P 500 index,
   against its SMA(50). Sources: PDMacro "The SOX/SPX YoY: a semiconductor cycle leading
   indicator"; History of Market "SOX/SPX relative strength"; SentimenTrader "Semis vs. SPX";
   WayMacro "Semiconductors / S&P 500 Ratio".
2. **Home construction (ITB/SPX)** — the iShares U.S. Home Construction ETF against the S&P
   500, against its SMA(50). Sources: StockCharts "Homebuilder Stocks: Is a Breakout Coming
   for ITB and XHB?" (ITB against the S&P 500 reads relative strength); Morningstar "ITB";
   EquityClock "ITB seasonality".
3. **Retail (XRT/SPX)** — the SPDR S&P Retail ETF against the S&P 500, against its SMA(50).
   Sources: StockCharts "Retail SPDR Holds Key Area and Shows Relative Strength"; ETFvest
   "XRT total return and relative strength"; Seeking Alpha "XRT".
4. **Brazil (EWZ/SPX)** — the iShares MSCI Brazil ETF against the S&P 500, against its
   SMA(50). Sources: iShares "EWZ"; Seeking Alpha "EWZ: Brazilian equities still have upside";
   Yahoo Finance "EWZ".
5. **Crypto miner (MARA)** — Marathon Digital Holdings against its SMA(50). Sources: Yahoo
   Finance "MARA"; TradingView "MARA"; MarketWatch "MARA stock leads digital rally"; Morningstar
   "MARA".

## Market context read before the round

- SOXX, ITB, XRT, EWZ and MARA have 2,513 daily closes each from 2016-12-28 to 2026-12-28.
- The new filters are off by default; the journal, the attribution and the agent catalog carry
  the twelve families.

## Gate plan

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way (706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%). No proposal passed in rounds 0.20.0 to 0.23.0, so the baseline is
  unchanged.
- Probes: one fixed probe per new family; the agent may add its own ideas from the journal.
- Memory: every proposal of rounds 0.3.9 to 0.23.0 that failed, so the agent never repeats one.
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing) with one worker for light CPU; resumes from the per-coin
  cache when paused.
- Research only: the decision is `ship: False` whatever the gate says; the paper test strategy
  stays as it is. A passing probe is recorded for a later round, not promoted.
