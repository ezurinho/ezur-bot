# Round 0.21.0 research: what the public sources say and the gate plan

Paper research only. The twelve families of round 0.21.0, picked from web research before the
gate runs: six indicators computed from the coin's own 4h candles, five daily macro series
from Yahoo and one calendar rule.

## Indicators (from 4h candles)

1. **Hull moving average slope (HMA)** — the weighted average of a weighted average; the slope
   of the last bar in percent. Sources: QuantifiedStrategies "Hull Moving Average Trading
   Strategy Backtest"; TradingView "Hull Moving Average (HMA)".
2. **Arnaud Legoux moving average slope (ALMA)** — a Gaussian-weighted average with a right
   offset (0.85) and sigma 6; the slope of the last bar in percent. Sources: Quantum Algo
   "ALMA Indicator Guide"; TradingView "Arnaud Legoux Moving Average".
3. **Chande momentum oscillator (CMO)** — up-bar gains against down-bar losses over 14 bars,
   from -100 to 100. Sources: SeptInvesting "Chande Momentum Oscillator zero cross" (the zero
   cross loses after costs); TradingView "Chande Momentum Oscillator".
4. **Yang-Zhang volatility ratio** — the 10-bar Yang-Zhang volatility against the 50-bar one.
   The estimator reads overnight, open-to-close and Rogers-Satchell terms, so it uses open,
   high, low and close. Sources: PineScriptForge "Yang-Zhang volatility strategy"; Yang and
   Zhang (2000) "Drift-independent volatility estimation".
5. **Variance ratio** — Lo and MacKinlay's variance of 5-bar log returns over 5 times the
   variance of 1-bar log returns, over 100 bars. Above 1 means returns trend, below 1 means
   they mean-revert. Sources: Lo and MacKinlay (1988) "Stock market prices do not follow
   random walks" (NBER w2343); Quantpedia "Variance Ratio".
6. **McGinley dynamic slope** — a moving average that speeds up in fast markets and slows
   down in slow ones; the slope of the last bar in percent. Sources: The Right Trader
   "McGinley Dynamic Indicator"; TradingView "McGinley Dynamic".

## Macro series (Yahoo daily closes)

1. **Cyclicals against staples (XLY/XLP)** — the consumer discretionary ETF against the
   consumer staples ETF, against its SMA(50). Sources: Alphamancy "Sector Rotation";
   StockCharts "Consumer Discretionary vs Staples ratio".
2. **Energy against health (XLE/XLV)** — the energy ETF against the health care ETF, against
   its SMA(50). Sources: Fidelity "Sector rotation strategies"; StockCharts "XLE/XLV ratio".
3. **Inflation breakeven (TIP/TLT)** — the TIPS ETF against the long Treasury ETF, against its
   SMA(50). Sources: MacroMicro "Bond yield TIP/TLT ratio"; iShares TIP page.
4. **GDX** — the VanEck Gold Miners ETF against its SMA(50). Sources: MarketSanity "Gold
   miners GDX/GLD ratio"; VanEck GDX page.
5. **EWG** — the iShares MSCI Germany ETF against its SMA(50). Sources: Logical Invest "World
   country momentum"; iShares EWG page.

## Calendar rule

1. **Turn of the month** — trade only in the last day of the month and the first three days
   of the next month. Sources: Edge or Myth "Bitcoin turn-of-month daily test" (the effect is
   a myth: p = 0.0698, and since 2021 the window returns +0.093% a day against +0.087% for
   the rest); Quantpedia "Turn of the Month effect".

## Market context read before the round

- Gainium market breadth on 2026-12-24: about 7% of coins above their 200-day moving average.
- Kraken "Funding rate strategy" (2026-06-18): funding stays a crowded-trade read, already
  tested in earlier rounds.

All five new Yahoo symbols returned 2513 daily closes from 2016-12-27 to 2026-12-24.

## Gate plan

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way (706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%). No proposal passed in round 0.20.0, so the baseline is unchanged.
- Probes: one fixed probe per new family; the agent may add its own ideas from the journal.
- Memory: every proposal of rounds 0.3.9 to 0.20.0 that failed, 194 ideas, so the agent never
  repeats one.
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing) with two workers for light CPU; resumes from the per-coin
  cache when paused.
- If a probe passes every bar it is promoted to the live paper profile (strategy params only).
