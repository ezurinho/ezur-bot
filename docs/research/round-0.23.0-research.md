# Round 0.23.0 research: what the public sources say and the gate plan

Paper research only. The twelve families of round 0.23.0, picked from web research before the
gate runs: six indicators computed from the coin's own 4h candles, five daily macro series
from Yahoo and one calendar rule.

## Indicators (from 4h candles)

1. **Classic pivot points** — the floor pivot of the previous UTC day: pivot = (high + low +
   close) / 3, R1 = 2 × pivot − low, S1 = 2 × pivot − high. Longs need the close above the
   pivot; shorts need it below. Sources: Fidelity "Pivot Points"; TradingView "Pivot Points
   Standard"; StockCharts "Pivot Points"; Interactive Brokers "Pivot Points".
2. **Opening range breakout (ORB)** — the first 4h bar of the UTC day (00:00) sets the range;
   longs need a close above the range high, shorts a close below the range low. Sources:
   TradeMire "Opening Range Breakout"; Stratmill "ETH 1H UTC Opening Range" (the range is the
   first bars after the UTC day rollover); Tickfloor "Opening Range Breakout Backtest: Hourly
   Crypto Version" (honest warning: the unfiltered rule is near break-even before costs).
3. **Negative Volume Index slope (NVI)** — the cumulative line that moves only when volume
   falls against the previous bar; the slope over 20 bars in percent. Sources: StockCharts
   ChartSchool "Negative Volume Index"; TradingView "Negative Volume Index"; Incredible Charts
   "Negative Volume Index" (Fosback: NVI above its one-year average reads a bull market);
   forensics.us "Does the Negative Volume Index Signal Work?".
4. **Positive Volume Index slope (PVI)** — the same cumulative line, moving only when volume
   rises; the slope over 20 bars in percent. Sources: QuantifiedStrategies "Positive Volume
   Index"; ArrowAlgo "Positive Volume Index (PVI)"; Optuma "Positive Volume Index".
5. **Monthly anchored VWAP** — the VWAP anchored at the first bar of the UTC month:
   sum(typical price × volume) / sum(volume), typical price = (high + low + close) / 3; the
   distance of the close from it in percent. Sources: The Right Trader "Anchored VWAP";
   EDOLAB "VWAP: session, anchored and bands" (month-open anchors); StockCharts "Anchored
   VWAP"; QuantifiedStrategies "Anchored VWAP Trading Strategy".
6. **Darvas box** — the highest high and lowest low of the 20 bars before the last one; longs
   need a close above the box high, shorts a close below the box low. Sources: TradingSim
   "Darvas Box Trading Strategy"; Quantum Algo "Darvas Box Strategy"; FinLab "Darvas box
   strategy backtest: confirmed boxes fail the tests" (honest warning: the stock version was
   weak).

## Macro series (Yahoo daily closes)

1. **Communication services (XLC/SPX)** — the Communication Services Select Sector SPDR ETF
   against the S&P 500 index, against its SMA(50). Sources: SSGA "XLC"; SSGA "Sector tracker";
   StockAlarm "The 11 S&P 500 Sector ETFs Explained".
2. **Industrials (XLI/SPX)** — the Industrial Select Sector SPDR ETF against the S&P 500,
   against its SMA(50). Sources: SSGA "Sector tracker"; assetbacktest "XLI 10Y Backtest";
   PortfolioSlabs "XLI vs SPY".
3. **Materials (XLB/SPX)** — the Materials Select Sector SPDR ETF against the S&P 500, against
   its SMA(50). Sources: SSGA "Sector tracker"; Morningstar "XLB"; ETFrc "XLB".
4. **Spot Bitcoin ETF (IBIT)** — the iShares Bitcoin Trust ETF against its SMA(50). Sources:
   iShares "iShares Bitcoin Trust ETF"; Fool "Do Bitcoin ETF Flows Really Predict Future
   Bitcoin Price?" (honest warning: flows are not a strong predictor); Nukoud "IBIT".
5. **Real estate (VNQ/SPX)** — the Vanguard Real Estate ETF against the S&P 500, against its
   SMA(50). Sources: SharpeShare "VNQ vs the S&P 500"; Palanor "REITs vs the S&P 500";
   Seeking Alpha "VNQ vs SPY".

## Calendar rule

1. **Moon phase** — the synodic month of 29.530588853 days from the new moon of 2000-01-06
   18:14 UTC; the filter skips (or only trades) the window of 2 days around the new moon or
   the full moon. Sources: Dichev and Janes "Lunar cycle effects in stock returns" (returns
   around the new moon are about double); QuantifiedStrategies "Full Moon Trading Strategy
   Backtest for the S&P 500 and Bitcoin"; fxify "Do Moon Phases Work?"; paperswithbacktest
   "Lunar Cycle Effects in Stock Returns".

## Market context read before the round

- IBIT is the spot Bitcoin ETF: 742 daily closes from 2024-01-11 to 2026-12-24; the filter is
  inactive before 2024.
- XLC starts on 2018-06-19 (2,142 closes); XLI, XLB and VNQ have 2,513 closes from 2016-12-27.

## Gate plan

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way (706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%). No proposal passed in round 0.20.0, 0.21.0 or 0.22.0, so the
  baseline is unchanged.
- Probes: one fixed probe per new family; the agent may add its own ideas from the journal.
- Memory: every proposal of rounds 0.3.9 to 0.22.0 that failed, so the agent never repeats one.
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing) with two workers for light CPU; resumes from the per-coin
  cache when paused.
- If a probe passes every bar it is promoted to the live paper profile (strategy params only).
