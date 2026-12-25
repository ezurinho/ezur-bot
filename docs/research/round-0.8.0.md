# Round 0.8.0: the native research agent with the full memory

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book, the memory of every earlier round (56 failed ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0 and 0.7.0) and proposed 4 new ideas from its wider catalog; the strict gate tested them on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0.

- Pre-registration: `docs/research/round-0.8.0-preregistration.md` (sha256 `5df1d22f1c72ce0558a56e557f44604385d40e3c794b75dc743b30743146018e`)
- Full numbers: `docs/research/round-0.8.0-report.json` and `docs/research/round-0.8.0-strategy.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.
- Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP, 25,000 USDT start.

## Web research note

What the public sources say about the design of this round:

- **ATR against its own average (volatility regime).** Poluri (SSRN 6272239, 2026), "Evaluating the Performance of a Donchian Channel Breakout Strategy with ATR-Based Risk Management": a Donchian breakout with an ATR-based volatility regime filter that restricts high-volatility trades beat a passive approach on BTC daily data, and the result is sensitive to costs, parameters and market conditions. Karassavidis (SSRN 5821842, 2025), "Quantitative Evaluation of Volatility-Adaptive Trend-Following Models in Cryptocurrency Markets": ATR scaling and ATR trailing stops with EMA slope exits on BTC and ETH 8-hour data 2020-2025 (Sharpe about 1.54 and 1.80 after Binance Futures costs). "Trading cryptocurrencies using algorithmic average true range systems" (Journal of Forecasting 42(2), 212-222, 2023): ATR-based systems can predict crypto price trends. A UCLouvain thesis on a technical strategy shows the highest average return in the 2.5-5% ATR bucket and a negative average return above 7.5% ATR. The opposite view: a QuantConnect note reports that a high-volatility filter hurt a breakout system at every timeframe, so the gate decides.
- **Trend filter slope.** Karassavidis (2025) uses EMA slope reversal as the exit; the idea that a trend filter must slope the same way as the trade is a standard trend-following check. The attribution shows entries far below the trend filter did worse (0.19 R each) than entries near it (0.44 R each).
- **Volume confirmation.** Investopedia, "Unlock Success in Breakout Trading with Key Strategies": confirming breakouts with volume or waiting for the bar close helps avoid false signals. Colombo, "How to Confirm Breakouts Using Volume": breakouts on strong volume have a much higher probability of succeeding than breakouts on weak volume. The attribution shows low volume breakouts did worse (0.29 R each) than high volume ones (0.43 R each).
- **Long only.** Summitward, "Does Trend Following Work on Crypto?": the classical managed-futures evidence is long/short, but crypto's positive drift, the cost of short exposure and violent short squeezes make long/flat the implementable choice; in their single test the short side contributed almost nothing to eight and a half years of profit. Daniel and Moskowitz (2016), "Momentum Crashes" (Journal of Financial Economics): momentum crashes strike in violent rebounds, when the beaten-down coins a momentum book is short rally the hardest. "Robust Edge or Backtest Illusion? Out-of-Sample Evidence on Trend-Following Strategies for Bitcoin": the long/short variant underperformed on every risk-adjusted measure. Liu and Tsyvinski (Review of Financial Studies) and Han (2026, Oxford Academic) find strong time-series momentum in crypto. The attribution shows shorts did much worse than longs (0.11 R each vs 0.67 R each).
- **Hypothesis-driven research and multiple testing.** LeetQuant, "Hypothesis-Driven Research" and "Multiple Testing in Strategy Replication"; Bailey and López de Prado (2014), "The Deflated Sharpe Ratio" (Journal of Portfolio Management 40(5), 94-107, SSRN 2460551); "How Backtest Overfitting in Finance Leads to False Discoveries" (Significance, Oxford Academic 2021). The gate counts every trial: 106 ideas from the earlier rounds plus the 4 proposals of this round.
- **Walk-forward and robustness.** arXiv 2512.12924, "Interpretable Hypothesis-Driven Trading: A Rigorous Walk-Forward Validation Framework for Market Microstructure Signals"; Wikipedia, "Walk forward optimization"; Build Alpha, "Robustness Testing for Algorithmic Trading Strategies".
- **The paper forward test.** The 40-trade, profit factor above 1.335 test stays the gate; in-sample research is not a promise.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, no losing year; without the best trade 474,883.00 (replay 459,655.30); 2024-2026 fresh 451 trades, net 90,104.48, drawdowns 13.38% / 24.69%; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes RSI: mid: 83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03; coin: AVAX: 22 trades, 18% wins, -0.21 R each, PF 0.43, net -4,612.09; month: March: 59 trades, 24% wins, -0.15 R each, PF 0.59, net -8,796.12; top wins month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70; month: January: 69 trades, 48% wins, +0.99 R each, PF 5.47, net +101,727.00; channel side: above: 125 trades, 40% wins, +0.93 R each, PF 2.68, net +81,532.41.
- **The memory:** 56 failed ideas from rounds 0.3.9 (12), 0.4.0 (3), 0.5.0 (34) and 0.6.0 (7); the 0.7.0 proposals were the same two ideas as 0.4.0 and are deduplicated by signature. The agent never proposes a signature already in memory and leaves a family alone after two failures. The 106 prior trials of rounds 0.3.9 (28), 0.4.0 (3), 0.5.0 (34), 0.6.0 (39) and 0.7.0 (2) count in the deflated Sharpe.
- **The wider catalog:** four new rules map attribution findings to engine params no earlier round tested: `rule_atr_ratio` (ATR against its 50-bar average), `rule_filter_slope` (trend filter slope), `rule_volume_weak` (volume against its 20-bar average) and `rule_long_only_weak` (long side only). With the full memory the old catalog had nothing left to propose; the new rules proposed 4 fresh ideas.

## The gate bars are the 0.6.0 strategy measured the same way

The bars were measured in round 0.7.0 through the same gate pipeline and the data hashes are unchanged: 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, net without the best trade 188,730.64, 2024-2026 fresh 429 trades and net 73,631.16 with drawdowns 15.93% / 23.11%, daily Sharpe 0.13467 over 472 days.

The 0.6.0 research numbers (868 trades, 58.13% CAGR) came from the 0.2.76 rows replay. The engine rows are lower because the engine's 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws down 25%. Comparing a proposal's engine rows to the 0.2.76 replay would be apples to oranges, so the bars are the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 strategy on the same pipeline.

## What was tested

| Proposal | Rule | Params | Result |
|---|---|---|---|
| ATR ratio cap 1 | Skip entries when ATR(14) is above 1 times its 50-bar average (atr_ratio_max 1). | `atr_ratio_max` 1.0 | failed base_28: 361 trades, net 49,320.22, CAGR 16.84%, closed drawdown 14.19%, marked drawdown 23.05%, PF 2.009, losing year 2022, without the best trade 36,681.35 |
| Trend filter slope 10 bars | Only take a trade when the trend filter slopes the same way over the last 10 bars (filter_slope_bars 10). | `filter_slope_bars` 10 | failed base_28: 550 trades, net 93,983.95, CAGR 24.97%, closed drawdown 15.08%, marked drawdown 17.84%, PF 1.767, without the best trade 68,521.92 |
| Volume filter 1.2x | Only take breakouts when volume is at least 1.2 times its 20-bar average. | `vol_mult` 1.2, `vol_period` 20 | failed base_28: 699 trades, net 214,624.97, CAGR 38.11%, closed drawdown 14.91%, marked drawdown 19.43%, PF 2.021, without the best trade 164,754.28 |
| Long only | Take long breakouts only (long_only: true). | `long_only` True | failed base_28: 321 trades, net 160,319.50, CAGR 33.13%, closed drawdown 16.26%, marked drawdown 18.96%, PF 2.713, losing year 2022, without the best trade 120,395.28 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- The live paper profile, the validation file and the 2027 coin list stay as they are.
- The 0.6.0 book stays the baseline: 868 trades, PF 2.29, net 593,086.23, 58.13% a year, closed drawdown 13.38%, marked drawdown 14.00%, no losing year; without the best trade 459,655.30; 2024-2026 fresh 90,104.48 with drawdowns 13.38% / 24.69%.
- The real engine check stays accepted: 2026 only replay 23,223.55 / 121 trades against engine 22,949.96 / 123 (net 1.18%, trades 1.65%); 2024-2026 replay 82,158.15 / 379 against engine 75,428.61 / 390 (net 8.19%, trades 2.90%, accepted, explained by the live signal path).
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise: the 7-year window was used in earlier rounds to pick the base rules.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way, so the comparison is fair, but the absolute numbers are not the 0.6.0 research numbers.
- The agent's memory now holds every earlier round (56 failed ideas); the 0.7.0 proposals repeated the 0.4.0 ideas and are deduplicated.
- The shadow of the paper test is a display of the forward window, not research: it runs the engine loop directly inside the sealed holdout, never counts for the 40-trade gate and never touches the live book.
- The forward paper test stays the gate; paper only, no real money until it passes.
