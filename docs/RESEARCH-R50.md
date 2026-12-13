# Three dashboard ideas for round 50

These are the three ideas I checked before changing the Statistics view. The second one is the feature shipped in 0.1.64.

## 1. Distribution of R

An R multiple is the trade result divided by the money risked. The shape of the distribution says more than the average: a cluster near -1R and a long right tail is different from two or three huge winners.

The app already shows `stats.r_distribution` in Stats > Performance. I kept it and did not add a second chart.

Sources:

- ClearRank, Journal Analytics: https://clearank.com/docs/trade-journal/journal-analytics
- FXBrokerTrust, Trading Journal Metrics: https://www.fxbrokertrust.com/insights/trading-journal-metrics-how-to-analyse-performance

## 2. Recovery factor and time underwater (shipped)

Recovery factor is net profit divided by the deepest drawdown. Fidelity says a factor above 1 means the net result is larger than the worst fall. NinjaTrader and MetaTrader report the same ratio.

The factor does not measure recovery time. The new card shows both:

- the factor;
- the deepest drawdown in money and percent;
- the longest time from a peak until the peak was reached again;
- one flat bar per dip, with `open` when the old peak was not reached.

It needs only the saved equity curve and the initial capital. It makes no request and writes nothing.

Sources:

- Fidelity, Strategy Testing glossary: https://www.fidelity.com/research/backtesting/glossary.html
- NinjaTrader, Statistics Definitions: https://vendor-support.ninjatrader.com/s/article/Statistics-Definitions-Trade-Performance-in-NinjaTrader-Desktop?language=en_US
- MetaTrader 5, Testing Report: https://www.metatrader5.com/en/terminal/help/algotrading/testing_report

## 3. Rolling 20-trade win rate

A rolling win rate shows a change in the edge earlier than the cumulative rate. The JournalPlus guide recommends 20 closed trades and pairs it with drawdown duration.

This is a good next step, but it needs the last 20 closed trades. The Statistics page currently reads aggregate buckets and the equity curve. I did not add a second `/api/trades` request in this pass, because that would change the load path and its tests.

Source:

- JournalPlus, Trading Performance Dashboard Guide: https://journalplus.co/learn/guides/trading-performance-dashboard-guide/

## Decision

Ship idea 2. It uses data the page already has, it answers a different question from the underwater curve, and it is read-only paper data.
