# Round 0.7.0: the native research agent on the 0.6.0 baseline

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book, proposed 2 ideas, and the strict gate tested them. None passed every bar, so the strategy stays as in round 0.6.0.

- Pre-registration: `docs/research/round-0.7.0-preregistration.md` (sha256 `0d39cdd98d4275ced3d769ddc6ac5d7d363a098e95fc6299b3566ed4ed6f54f2`)
- Full numbers: `docs/research/round-0.7.0-report.json` and `docs/research/round-0.7.0-strategy.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.
- Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP, 25,000 USDT start.

## Web research note

What the public sources say about the design of this round:

- **Hypothesis-driven research and multiple testing.** LeetQuant, "Hypothesis-Driven Research" and "Multiple Testing in Strategy Replication": the agent proposes from the journal and the gate counts every trial. Bailey and López de Prado (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality" (Journal of Portfolio Management 40(5), 94-107; SSRN 2460551; davidhbailey.com/dhbpapers/deflated-sharpe.pdf): after enough trials a search always finds a false positive, so the Sharpe ratio must be deflated by the number of trials, the length of the series and the non-normality of returns. "How Backtest Overfitting in Finance Leads to False Discoveries" (Significance, Oxford Academic, 2021): as few as three independent trials can produce a strategy that is likely false.
- **Walk-forward and robustness.** "Interpretable Hypothesis-Driven Trading: A Rigorous Walk-Forward Validation Framework for Market Microstructure Signals" (arXiv 2512.12924): walk-forward folds, bootstrap intervals, Monte Carlo permutation tests and binomial tests. Wikipedia, "Walk forward optimization": the in-sample window shifts forward and the out-of-sample window is tested. Build Alpha, "Robustness Testing for Algorithmic Trading Strategies": a Monte Carlo permutation test checks whether the strategy does just as well on shuffled data.
- **The paper forward test.** The 40-trade, profit factor above 1.335 test stays the gate; in-sample research is not a promise.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, no losing year; without the best trade 474,883.00 (replay 459,655.30); 2024-2026 fresh 451 trades, net 90,104.48, drawdowns 13.38% / 24.69%; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes RSI mid (83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03), coin AVAX (22 trades, 18% wins, -0.21 R each, net -4,612.09), month March (59 trades, 24% wins, -0.15 R each, net -8,796.12); top wins month November (69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70), month January (69 trades, 48% wins, +0.99 R each, net +101,727.00), channel side above (125 trades, 40% wins, +0.93 R each, net +81,532.41).
- **The memory:** 19 ideas from rounds 0.3.9 (12) and 0.6.0 (7 failed all-side filters) already tested and failed; the agent never proposes a signature already in memory and leaves a family alone after two failures. The 104 prior trials of rounds 0.3.9 (28), 0.4.0 (3), 0.5.0 (34) and 0.6.0 (39) count in the deflated Sharpe.

## The gate bars are the 0.6.0 strategy measured the same way

The bars are the 0.6.0 shipped strategy run through the same gate pipeline: single-symbol engine rows on the 28 base coins with the 0.6.0 params (`vol_percentile_max` 90, no Sunday fills) and the shipped replay. That baseline is 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, net without the best trade 188,730.64, 2024-2026 fresh 429 trades and net 73,631.16 with drawdowns 15.93% / 23.11%, daily Sharpe 0.13467 over 472 days.

The 0.6.0 research numbers (868 trades, 58.13% CAGR) came from the 0.2.76 rows replay. The engine rows are lower because the engine's 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws down 25%. Comparing a proposal's engine rows to the 0.2.76 replay would be apples to oranges, so the bars are the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 strategy on the same pipeline. The bars: 7-year CAGR above 40.45%, closed drawdown at most 15.93%, marked drawdown at most 20.00%, no losing year, at least 300 trades, net without the best trade above 188,730.64, fresh net above 73,631.16 with drawdowns at most 15.93% / 23.11%, no fresh losing year; then the 40-coin rerun, the real engine match, Monte Carlo (2,000 draws, seed 1), walk-forward (5 folds) and multiple testing (deflated Sharpe at least 0.95, Bonferroni p below 0.05 / trials, 106 or more trials).

## What was tested

| Proposal | Rule | Params | Result |
|---|---|---|---|
| Trailing stop 3 ATR | Trail the stop 3 ATR behind the best price instead of 4 ATR | `trail_atr_k` 3.0 | failed base_28: 838 trades, net 78,222.10, CAGR 22.45%, closed drawdown 19.57%, marked drawdown 20.07%, PF 1.736, without the best trade 54,817.66 |
| RSI floor 60 | Only take breakouts when RSI(14) is at least 60 | `rsi_min` 60.0, `rsi_period` 14 | failed base_28: 318 trades, net 211,996.69, CAGR 37.89%, closed drawdown 10.59%, marked drawdown 18.28%, PF 3.077, losing year 2022, without the best trade 160,652.42 |

Both ideas were also proposed by the agent in round 0.4.0 and failed there on the older 0.3.9 baseline; on the 0.6.0 baseline they fail again. The tighter trail gives back less of each move but cuts the winners short: 838 trades, 22.45% a year, closed drawdown 19.57% (deeper than the 15.93% bar). The RSI floor 60 keeps only strong momentum: profit factor 3.08 and closed drawdown 10.59%, but only 318 trades, a losing 2022 and 37.89% a year, below the 40.45% bar.

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0 (channel_trend channel 30, stop 3 ATR, trailing 4 ATR, ADX 14 above 25, 200-bar filter, no Sunday fills, BTC volatility percentile at most 90; rule year_pf16_n75_dd30_core; construction corr0_vol048_085; brake 20/100/125).
- The live paper profile, the validation file and the 2027 coin list stay as they are.
- The 0.6.0 book stays the baseline: 868 trades, PF 2.29, net 593,086.23, 58.13% a year, closed drawdown 13.38%, marked drawdown 14.00%, no losing year; without the best trade 459,655.30; 2024-2026 fresh 90,104.48 with drawdowns 13.38% / 24.69%.
- The real engine check stays accepted: 2026 only replay 23,223.55 / 121 trades against engine 22,949.96 / 123 (net 1.18%, trades 1.65%); 2024-2026 replay 82,158.15 / 379 against engine 75,428.61 / 390 (net 8.19%, trades 2.90%, accepted, explained by the live signal path).
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise: the 7-year window was used in earlier rounds to pick the base rules.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way, so the comparison is fair, but the absolute numbers are not the 0.6.0 research numbers.
- The agent's memory holds rounds 0.3.9 and 0.6.0; the 0.4.0 proposals were proposed again on the new baseline and failed again.
- The forward paper test stays the gate; paper only, no real money until it passes.
