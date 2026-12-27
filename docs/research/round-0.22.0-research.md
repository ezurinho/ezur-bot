# Round 0.22.0 research: what the public sources say and the gate plan

Paper research only. The twelve families of round 0.22.0, picked from web research before the
gate runs: six indicators computed from the coin's own 4h candles, five daily macro series
from Yahoo and one calendar rule.

## Indicators (from 4h candles)

1. **Heikin-Ashi trend** — the smoothed candles: HA close = (open + high + low + close) / 4 and
   HA open = (previous HA open + previous HA close) / 2. Longs need the last HA candle green
   (HA close above HA open); shorts need it red. Sources: FinLab "Heikin Ashi strategy: smooth
   candles, weak trading results" (honest warning: the edge is thin); PyQuantLab "Heikin-Ashi
   trend-following strategy with trailing stops".
2. **Chande Kroll Stop** — Tushar Chande and Stanley Kroll's ATR stop: the first long stop is
   the highest of (high − ATR × multiple) over the window, the long stop is the highest of that
   over the same window; the first short stop is the lowest of (low + ATR × multiple), the
   short stop is the lowest of that. Longs need the close above the long stop; shorts need it
   below the short stop. Sources: CMDA Hub "Chande Kroll Stop indicator: formula, settings and
   strategy"; LuxAlgo "Chande Kroll Stop"; TradingView "Chande Kroll Trend Strategy".
3. **Zero-lag EMA slope (ZLEMA)** — the EMA of the de-lagged price 2 × close − close[lag], with
   lag = (period − 1) / 2; the slope of the last bar in percent. Sources: ArrowAlgo "Zero-Lag
   EMA (ZLEMA): formula and strategies"; QuantifiedStrategies "Zero Lag Exponential Moving
   Average".
4. **Laguerre RSI** — John Ehlers' Laguerre filter turned into an RSI from 0 to 1 with gamma
   0.5. Longs need it above 0.5; shorts need it below 0.5. Sources: Ehlers "Time Warp – Without
   Space Travel" (MESA Software); Optuma "Laguerre RSI"; TeleTrader "Laguerre RSI".
5. **Volume oscillator** — the 5-bar EMA of volume against the 20-bar EMA, in percent. Above 0
   means volume is rising. Sources: StatOasis "Volume Oscillator: 105 settings tested";
   TeachTrades "Does Volume oscillator work?"; TradingView "Volume Oscillator backtest".
6. **Accumulation/Distribution line slope** — the A/D line adds ((2 × close − high − low) /
   (high − low)) × volume each bar; the slope is the change over 20 bars in percent of the
   volume traded in those bars. Sources: Fidelity "Accumulation Distribution"; StockCharts
   ChartSchool "Accumulation/Distribution Line"; Investopedia "Accumulation/Distribution Line".

## Macro series (Yahoo daily closes)

1. **Value against growth (VTV/VUG)** — the Vanguard value ETF against the Vanguard growth ETF,
   against its SMA(50). Sources: Composer "VUG vs VTV"; Snowball Analytics "VTV vs VUG (2026)";
   OMPNT "The macro forces shaping the growth vs value rotation".
2. **Tech leadership (QQQ/SPX)** — the Nasdaq 100 ETF against the S&P 500 index, against its
   SMA(50). Sources: Investorean "QQQ SPY ratio explained"; Proactive Advisor Magazine
   "NASDAQ/SPX relative strength is a powerful indicator".
3. **Credit risk ratio (HYG/LQD)** — the high yield ETF against the investment grade ETF,
   against its SMA(50). Sources: StockCharts "Measuring stock, economic and credit risk";
   Tickeron "HYG vs LQD".
4. **Biotech (XBI)** — the SPDR S&P Biotech ETF against its SMA(50). Sources: QuantPT
   "November 2026 edge: XBI"; Cupel "Biotech sector trading strategy on XBI".
5. **Regional banks (KRE)** — the SPDR S&P Regional Banking ETF against its SMA(50). Sources:
   The Tape "KRE regional banks"; 24/7 Wall St "Regional bank stocks just hit their weakest
   point vs the S&P 500 in KRE's 20-year history" (2026-12-26).

## Calendar rule

1. **Presidential cycle** — skip entries in year 1 of the four-year term (the year after the
   election). The term starts in 2025: 2025 is year 1, 2026 year 2, 2027 year 3, 2028 year 4.
   Sources: University of Wisconsin Oshkosh "The Presidential Term: Is the Third Year the
   Charm?"; Nasdaq "Is 2027 really the stock market's best year? The presidential cycle";
   PFBT "The 4 year election cycle theory".

## Market context read before the round

- 24/7 Wall St on 2026-12-26: regional banks at their weakest point against the S&P 500 in
  KRE's 20-year history.
- Nasdaq on the presidential cycle: 2027 is year 3 of the term, the strongest year in the
  historical sample.

## Gate plan

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way (706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%). No proposal passed in round 0.20.0 or 0.21.0, so the baseline is
  unchanged.
- Probes: one fixed probe per new family; the agent may add its own ideas from the journal.
- Memory: every proposal of rounds 0.3.9 to 0.21.0 that failed, so the agent never repeats one.
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing) with two workers for light CPU; resumes from the per-coin
  cache when paused.
- If a probe passes every bar it is promoted to the live paper profile (strategy params only).
