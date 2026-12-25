# Round 0.6.0: market breadth, ETH/BTC, funding regime, Fear & Greed, on-chain and volatility percentile

Paper research only. No account, no key, no order. This round tests 39 ideas on new data sources, new features and a new timeframe against the shipped 0.3.9 construction. One idea passed every bar: skip entries when BTC's 30-day volatility percentile is above 90. It ships as `vol_percentile_max: 90` in the profile.

- Pre-registration: `docs/research/round-0.6.0-preregistration.md` (sha256 `44ec7bc2528cf10313da544b8505d1ccd415342e4137442eda4490eb4e62b998`)
- Full numbers: `docs/research/round-0.6.0-report.json` and `docs/research/round-0.6.0-strategy.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.
- Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP, 25,000 USDT start.

## What was tested

| Stage | Family | Ideas | Result |
|---|---|---|---|
| A | Market breadth (share of the 5 profile coins above SMA(200)) | 8 | none passed |
| B | ETH/BTC vs its SMA(200) | 6 | none passed |
| C | Aggregate funding regime (mean of BTC, ETH, SOL, XRP funding, 180-day percentile) | 6 | none passed |
| D | Fear & Greed Index (alternative.me, daily) | 6 | 1 passed the 28-coin replay, failed the 40-coin rerun |
| E | BTC active addresses (CoinMetrics AdrActCnt) vs their 30-day SMA | 6 | none passed |
| F | BTC 30-day realized volatility percentile vs the last 365 days | 6 | 2 passed every replay bar |
| G | One-day timeframe on the fixed core list (BTC, ETH, SOL, XRP) | 1 | failed |

The baseline is the 0.3.9 shipped construction: 922 trades, profit factor 2.23, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%, marked drawdown 15.74%, no losing year; 2024-2026 fresh start 73,235.50.

## Results that matter

- **Stage F winner: `skip_all_vol_pct_gt_90`.** Skip all entries when BTC's 30-day realized volatility sits above the 90th percentile of its last 365 days. Removed 369 trades: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, no losing year. Without the best trade: 459,655.30 (CAGR 52.73%). 2024-2026 fresh start: 451 trades, net 90,104.48, closed drawdown 13.38%, marked drawdown 24.69%, no losing year. It also passed the 40-coin rerun (58.13%).
- **`skip_all_vol_pct_gt_80`** also passed every bar (58.06%, closed 14.35%, marked 14.68%) and the 40-coin rerun. The 90 threshold wins on CAGR and drawdowns.
- **Fear & Greed `skip_all_fng_le_10`** passed the 28-coin replay (54.80%, closed 13.97%, marked 15.72%) but failed the 40-coin rerun (53.55%). It does not ship. The sentiment data is research only: the live engine has no Fear & Greed feed.
- **Breadth, ETH/BTC, funding and on-chain** all failed. The closest were `skip_shorts_breadth_gt_70` (54.82% CAGR but closed drawdown 16.64% > 14.97%), `skip_shorts_ethbtc_above` (54.50%, marked drawdown 16.23% > 15.74%) and `skip_shorts_onchain_above` (53.87%, fresh marked drawdown 29.06% > 26.21%).
- **One-day timeframe** failed: 107 trades, net 32,546.97, CAGR 12.65%, losing years 2023 and 2025.

## Bars for the chosen variant

- 7-year CAGR 58.13% > 53.79%; closed drawdown 13.38% <= 14.97%; marked drawdown 14.00% <= 15.74%; no losing year; 868 trades >= 300.
- Without the best trade 459,655.30 > 373,596.56.
- 2024-2026 fresh: net 90,104.48 > 73,235.50, closed 13.38% <= 14.97%, marked 24.69% <= 26.21%, no losing year.
- Real engine 2026 only: replay 23,223.55 / 121 trades against the engine 22,949.96 / 123 trades (net 1.18%, trades 1.65%) — within 5%.
- Real engine 2024-2026: replay 82,158.15 / 379 trades against the engine 75,428.61 / 390 trades (net 8.19%, trades 2.90%). The engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw. The 0.5.0 baseline showed the same gap (10.61% net, 2.63% trades) with the same explanation.
- Monte Carlo (2,000 one-year draws, seed 1): median +57.23% (p5 +6.43%, p95 +197.09%), median max drawdown 6.84% (p95 12.86%), 2.4% chance of a losing year, 0.0% ruin.
- Walk-forward: 5 of 5 folds positive, out-of-sample profit factor 2.27.
- Multiple testing: deflated Sharpe 1.0 (bar 0.95), Bonferroni p 0.0 (bar 0.05), 69 trials counted.

## What changed in the engine

- `server/strategy/regime.py`: `market_breadth_pct`, `ethbtc_regime` and `btc_vol_percentile`, pure functions over the bars the engine already keeps.
- `server/strategy/channel_trend.py`: new optional params `breadth_min`, `breadth_max`, `ethbtc_mode`, `vol_percentile_max`, `vol_percentile_min` (all off by default). When the volatility filter is on, the warmup asks for a full year of bars (2,400 bars at 4h) so the percentile sees the same history as the research.
- `server/market/fresh.py`: the public feed paginates Binance and OKX for a long backfill, keeps the longest history across sources, and merges the saved cache so a restart does not lose the year of candles.
- `server/portfolio_engine.py` and `server/engine.py`: every portfolio member reads the whole market's bars, so the regime filters see all five coins. `MarketData.bars` skips re-validation of already validated bars (a long warmup took minutes before).
- `profiles/okx/config.json`: `vol_percentile_max: 90.0` and `backfill_bars: 2400`. `config/okx-4h-trend.json` and `config/okx-validation.json` carry the same strategy.
- `server/journal_features.py`, `server/attribution.py`, `server/agent.py`: the journal records `breadth_pct` and `ethbtc_regime`; attribution groups trades by breadth and ETH/BTC; the agent proposes `breadth_min`, `breadth_max` and `ethbtc_mode` rules and knows the `breadth`, `ethbtc` and `vol_percentile` families.
- `server/research_lab.py` and the dashboard research card: the new families (breadth, ETH/BTC, sentiment, on-chain, timeframe) show up in the tested list and the closest ideas.

## Sources read before designing the round

- MacroMicro, "How crypto's 200-day moving average gives a glimpse beyond Bitcoin dominance" (breadth above the 200-DMA: 70-80% overheated, 20-30% capitulation): https://en.macromicro.me/spotlights/241/how-crypto-s-200day-moving-average-gives-a-glimpse-beyond-bitcoin-dominance
- Concretum Group, "Catching Crypto Trends: A Tactical Approach for Bitcoin and Altcoins" (Zarattini, Pagani, Barbon; Donchian channel ensemble): https://concretumgroup.com/catching-crypto-trends-a-tactical-approach-for-bitcoin-and-altcoins/
- Presto Research, "An Alt Season on the Horizon?" (ETH/BTC regime): https://www.prestolabs.io/research/an-alt-season-on-the-horizon
- Szeberényi & Kovács, "Fear, greed and bitcoin return distributions: evidence from digital asset market states", Digital Finance, 2026 (2,945 daily observations 2018-2026; extreme fear stays 82.0% next day, greed 80.0%; expanding-window forecasts do not beat the historical mean): https://link.springer.com/article/10.1007/s42521-026-00218-y
- "Do bitcoin returns move sentiment? Evidence from the crypto fear & greed index", Finance Research Open 2(1) 100094, 2026 (changes in the index do not Granger-cause returns; returns Granger-cause the index): https://doi.org/10.1016/j.finr.2026.100094
- He, Shen, Zhang & Zhang, "Predicting cryptocurrency returns for real-world investments", Finance Research Letters 58, 2023 (Fear & Greed has predictive power from one day to one week).
- Antar, "Quantile analysis of Bitcoin returns", Journal of Risk Finance 26(1) 122, 2025 (active addresses as a key predictor).
- "Funding fragility: Cross-scale disagreement in perpetual-futures funding and bitcoin downside risk", Finance Research Open 2(4) 100196, 2026 (4,383 funding payments; Brier 0.1561 to 0.1541, AUC 0.487 to 0.550; raw p 0.030, Holm 0.120; not reproduced for ETH or Bybit).
- Karassavidis, "Quantitative Evaluation of Volatility-Adaptive Trend-Following Models in Cryptocurrency Markets", SSRN 5821842 (volatility-adaptive trend following with ATR scaling and trailing stops).
- Memon, Anklesaria-Dalal & Mishra, AIJMR 4(4) 2026 (extreme negative funding and 24h returns; the 0.5.0 round already used this).

## Paper test review (0/40 trades)

The paper forward test started 2026-12-23 and has 0 of 40 trades after two days. The backtest averages about 2.5 trades a week (922 trades in 7 years), so 0 trades in two days is normal. The engine is scanning: channel 44,464.20 to 49,974.90, price 49,836.10 (0.28% below the upper band), last bar 2026-12-25T08:00:00Z. No bug found. The dashboard now says how long 40 trades usually take: "The backtest averages about 2.5 trades a week, so 40 trades take about 4 months."

## Decision

Ship `skip_all_vol_pct_gt_90` as `vol_percentile_max: 90.0` in the profile, with `backfill_bars: 2400` so the live engine has the full year of BTC candles. The strategy, the 2027 coin list and the risk settings stay as they are.
