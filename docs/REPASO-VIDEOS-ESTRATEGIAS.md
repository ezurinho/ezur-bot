# Review of six strategy videos

> **What is this document.** A triage tool, not a validation of
> profitability. Summarize what each video promises, what evidence it teaches, and whether it deserves
> worth turning it into a measurable hypothesis. None of the six strategies
> has been tested in this repo; verdicts are on video evidence.
>
> **Fecha:** 2026-11-25.
>
> **Fuente:** transcripciones locales en `data/tmp_transcripts/<id>.wrapped.txt`
> (ignored by git) and public YouTube metadata when they were
> available. Two IDs did not return title in oEmbed; They are identified by ID.
> Four of the six IDs share the same on-chain arbitration mechanism and are
> review separately because the order is for six videos.

## How to use this document

Before writing a strategy, opening the lab, or copying a rule:

1. Fill out the seven questions below with data, not impressions.
2. If any of the first four fail, **discard**: there is nothing to
   measure yet.
3. If the first four pass but the last three fail, it remains as
   **hypothesis for research**, never as a candidate for a paper.
4. Only if all seven have an answer does it become a spec and the
   repo doors (`docs/PROTOCOLO_BACKTEST.md` and `docs/MEDICIONES.md`).
5. En este repo, “probar” significa **paper trading**. `live_enabled` sigue en
   `false`; no idea of ​​a video changes that.

## El checklist de 7 preguntas

| # | Question | Minimum evidence to require | If the answer is no |
|---|---|---|---|
| 1 | **Where does the profit come from?** | A specific mechanism: arbitrage, MEV, trend, reversal, risk premium, order flow... and who pays that profit. | “AI finds it” is not a mechanism. Rule out. |
| 2 | **Why does it still exist and why does it let you participate?** | Competition, capacity, latency, barriers to entry and adverse selection. If the edge is public, explain why it is not exhausted. | If there is no defensible reason, it is marketing. Rule out. |
| 3 | **What evidence is there, with what sample and out of sample?** | Dataset, period, number of operations, IS/OOS cut or holdout, benchmark and drawdown. A session of 24 hours or 45 operations is not a sample. | Without sample and OOS there is no verdict. Rule out. |
| 4 | **Can it be reproduced?** | Auditable code or contract, data, commissions, slippage, fills and logs. Not a link, a Telegram or a black box. | If it cannot be repeated, it is not evidence. Rule out. |
| 5 | **Selection bias corrected?** | Number of variants tested, pre-registration, PBO ≤ 0.2 and DSR ≥ 0.95 in the selection cycle. Don't choose the best one after seeing the results. | If you tried twenty and show the best one, the number is contaminated. Just research. |
| 6 | **Does it survive costs, liquidity and size?** | Commissions, gas, spread, funding, borrowing, capacity, position size and drawdown/ruin; PF with duplicate cost > 1. | If the edge disappears by paying costs, there is no edge. Just investigate or discard. |
| 7 | **What happens in the worst case and who responds?** | Custody, contract/broker/platform, withdrawals, regulation, legality, promoter incentives and maximum loss. | If you don't know where the money is or who answers, it's not proven. Rule out. |

### Decision rule

- **1–4 fallan:** descartar. No gastar tiempo en backtest.
- **1–4 pass, 5–7 fail:** save as hypothesis; measure before you believe.
- **The seven pass:** write the spec and apply the repo gates.
- **None of the six meets the seven.** The only one that leaves a hypothesis
  testable is Minara's breakout; the other five do not pass triage.

## Warning signs

| Signal | Why is it an alarm | Where does it appear |
|---|---|---|
| Returns of 100–5,700% per year, or 500 → 2,922 in 14 minutes | Without drawdown, without sample and without costs it is not a strategy; It's a screenshot. | Minara and binary options |
| “24 hours” or “one session” as proof | A one-day sample does not distinguish skill from luck; even less with leverage. | The four of arbitrage and binaries |
| 80% correct without showing the average payment | The win rate says nothing if the average loss is greater than the average profit. | Binary |
| Average loss 151 vs. average gain 105; a stake almost 40% of the balance | With that asymmetry, a bad streak takes the count. The video itself says that it can go the other way around. | Binary |
| “14 wins in a row” or “never three losses in a row” in 45 operations | A streak is not evidence of edge; This is what chance produces in small samples. | Binary |
| “AI wrote the code; you don't need to understand it” | Without an audit you do not know who signs the contract or what permissions the wallet requests. | On-chain arbitrage |
| Guide, link or Telegram in the description | The incentive of the video is the funnel, not your profitability. | On-chain and binary arbitrage |
| Fund 0.5–20 ETH in a contract without audit | Contract, withdrawal and counterparty risk; verifying the owner is not auditing. | On-chain arbitrage |
| “It is open source” without independent review | Open source does not mean secure code or reproducible execution. | On-chain arbitrage |
| Marketplace strategies with 26,000 operations and only 3 months OOS | Survival and selection: the one that won is taught, not the universe that was tested. | Minara |
| The promoter reveals a collaboration or partnership with the platform | The analysis is no longer independent; You have to discount the incentive. | Minara |
| “Variable results”, “educational only”, “not advice” after promising profitability | The release contradicts the promise; It is not a substitute for evidence. | All |
| Backtest without IS/OOS cut, or only in-sample | It is a curve fitted to the past, not a prediction. | Minara |
| Leverage 3×/5× and stop at 50% of principal | The risk of ruin skyrockets; The stop does not protect against a gap or a bad fill. | Minara |
| There are no commissions, slippage, funding or drawdown on the balance sheet | The accounting is incomplete; the number is not net. | All |

## Verdict of the six videos

| ID | Title / channel | What does it promise | Verdict |
|---|---|---|---|
| `5i5lkg1vhlE` | Title not available in oEmbed | On-chain arbitrage bot on Ethereum; 24 hours; minimum 1 ETH; guide in description | **DISCARD** |
| `a2fCgb0wJag` | *AI Trading: Build Your Own Trading Bot with Claude AI - Live AI Trading Bot Strategy: Full Guide* — David Web3Developer | The same on-chain mechanism; 24 hours; 2–20 ETH; code in description | **DISCARD** |
| `atW53M8223I` | *Day Trading with Claude AI Trading Agents (full tutorial)* — Peter Rush | The same on-chain mechanism in Spanish; 24 hours; 2–20 ETH | **DISCARD** |
| `rN7pXgjnam0` | *Full Guide to Building an AI Trading Bot with ChatGPT AI Agents* — Peter Rush | The same on-chain mechanism in Spanish; 24 hours; 0.5–4 ETH | **DISCARD** |
| `qklXQosyZKI` | *I Did It! I Finally Found The #1 AI Trading Bot (we're early)* — Miles Deutscher Finance | Marketplace of strategies, backtests and execution; 5,700 / 750 / 570 window (unclarified unit) and 5,500 % total | **OBSERVE** (tool, not strategy) |
| `wYmr5mKeUGo` | Title not available in oEmbed | Binary Options Bot; 500 → 2,922 in 14 minutes; 45 operations; 80% correct | **DISCARD** |

### The four on-chain arbitrage videos

`5i5lkg1vhlE`, `a2fCgb0wJag`, `atW53M8223I` and `rN7pXgjnam0` teach the same
mechanism with different language, channel and minimum quantity:

- Se observa el mempool de un DEX.
- When a large pending purchase is detected, another transaction with more gas is sent
  para adelantarse.
- It is then sold and the price difference is captured.

**What they show:** a deployed contract, a connected wallet, the bot in the
cloud for 24 hours and a balance upon return. In some versions the
withdrawal; None of them show an income statement with commissions, gas,
operaciones fallidas, drawdown o benchmark.

**What is missing:** there is no series of operations, nor comparison with a period
above, nor competition analysis. The mechanism is a gas stroke and
latency against other bots; The fact that the video calls it “arbitration” does not make it
a stable advantage for a retailer. Furthermore, the contract is not audited in the
video, the wallet signs permissions and the money remains in the contract.

**Verdict: DISCARD all four.** Not a strategy for this engine:
requires mempool data, on-chain execution, and an audited contract; Nothing of the sort
It's in repo. The only transferable learning is that the execution and
costes importan, no que el bot gane.

### Minara: marketplace de estrategias

`qklXQosyZKI` does not teach its own bot: it teaches **Minara**, a platform with
marketplace, “strategy studio”, backtests and execution. The figures that appear
These are statements from the video, not independent measurements:

- strategies with window returns of 5,700, 750 and 570 (the video does not clarify
  the unity of the first two);
- an outstanding strategy with 5,500% total, 105% annual and 79% alpha;
- the best with almost 26,000 operations;
- the author himself acknowledges that the strategy has only been out of print for **three months**
  sample and that there is not enough data to judge it;
- the author declares a collaboration/partnership with the platform.

**What is missing:** the universe of strategies that were tested before teaching
those three, the details of commissions and slippage, the independence of the backtest and
a sufficient OOS sample. A marketplace that orders by return is a
survivorship bias factory.

**Verdict: OBSERVE.** The platform can be used for research, but it is not
neither a strategy nor a validation. The only thing that deserves to go to repo is the
hypothesis that the author tests in passing: **buy the breakout of the 20 high
days and exit under the 10-day minimum, long-only, without leverage**. That is
You can measure here with daily data, costs, OOS cut and selection gates;
The result of the video is not copied nor is its marketplace executed.

### Opciones binarias: 500 → 2.922 en 14 minutos

`wYmr5mKeUGo` teaches Pocket Option and “Tradeex AI” trading stocks (Tesla,
Apple, Netflix, Boeing) on ​​a real account. The figures from the video itself:

- 45 operaciones: 36 ganadas y 9 perdidas;
- 80 % de acierto;
- average gain 105 and average loss 151;
- the nine losses cost 1,356;
- one stake was almost 40% of the initial balance;
- “never three losses in a row” in that session;
- the method is explained on Telegram;
- the author closes by saying that it can go “the other way around in the same way.”

The arithmetic of the session adds up: `36 × 105 − 9 × 151 = 2.421`, which carries the
balance from 500 to 2,922. But the breakeven point with those payments is
`151 / (105 + 151) ≈ 59 %` of success; 80% observed is a single session of
45 operations, with a stake that can liquidate the account in a streak. There is no
OOS, no broker costs, no “real account” audit.

**Verdict: DISCARD.** It is not a validable strategy in this repo: the
Binary options have fixed payout and counterparty, and the stake size is
part of the problem, not a detail. The video says it at the end: it can go the other way around.

## What can be tested and what can't

| Idea | Can you try it here? | What would be needed |
|---|---|---|
| Arbitration/MEV on-chain of the four videos | **No** | Mempool data, private RPC, gas model, audited contract and legal review. Out of reach of the engine. |
| Breakout 20/10 by Minara | **Yes, like research** | Daily data, costs, OOS cut, 100+ operations and selection cycle with PBO/DSR. Do not use the marketplace backtest as evidence. |
| Binary options | **No** | There is no broker or payoff modeled; Ruin and counterparty risk are not compatible with honest paper trading. |
| “AI does everything” | **No** | AI is not a mechanism; Without an explicit rule there is nothing to measure. |

## Quick tab before testing

Copy this form and fill it out; If an answer is missing, the page is not opened.
laboratorio.

```text
Estrategia:
Vídeo/fuente:
1. Mecanismo y quién paga:
2. Por qué sigue existiendo / capacidad:
3. Dataset, periodo, operaciones, OOS, benchmark:
4. Código/datos/logs reproducibles:
5. Variantes probadas, PBO, DSR:
6. Costes, liquidez, tamaño, drawdown:
7. Peor caso, custodia, regulación, incentivos:
Veredicto: DESCARTAR / OBSERVAR / RESEARCH / PAPER
```

## Annex: the doors of the repo

A hypothesis that passes the checklist is not approved: it has to pass the same
doors than any other configuration.

| Criterio | Umbral |
|---|---|
| PF fuera de muestra | > 1 |
| Operaciones fuera de muestra | ≥ 100 |
| Weighted cost per operation | < 0.25 R |
| PF con coste duplicado | > 1 |
| Selection Cycle PBO | ≤ 0.2 |
| Selection Cycle DSR | ≥ 0.95 |

Furthermore, the development protocol requires minimum sample, drawdown, significance
and concentration (`G4`, `G5`, `G6`, `G8`, `G11`). If an idea cannot measure these
doors, it is not tested: it remains on the “interesting” list, which is not a
operational category.

Referencias: `docs/PROTOCOLO_BACKTEST.md` y `docs/MEDICIONES.md`.
