# Audit of the “AI Strategy Research Engine (BTC) — Elite Quant V3” prompt

**Date:** 2026-11-22 · **Audited asset:** BTCUSDT perpetual (Binance USDⓈ-M) · **Data used:** Binance public file, 2020-01-01 → 2026-10-31 (718,848 5m bars, 0 gaps, 0 duplicates).

Este documento hace tres cosas:

1. Audit the attached prompt against peer-reviewed literature and real data.
2. Show with reproducible numbers where the prompt fails and why.
3. Defines the pipeline and the thresholds that are supported (implemented in `PROMPT_V4.md`).

All market numbers in this report come from `research/` (scripts included) or from a source cited with URL. What could not be verified is marked `[DATA_UNAVAILABLE]` or in section 9.

---

## 0. Resumen ejecutivo

| # | Hallazgo | Evidencia |
|---|---|---|
| 1 | **The prompt confuses the LLM with a calculation engine.** It asks to "investigate, generate, test and evaluate" a model that does not execute backtests: the only possible output is invented or copied metrics. | The prompt itself demands "zero hallucinations" and at the same time asks for metrics that only a runner can produce. Structural contradiction, not editorial. |
| 2 | **There is no multiple selection control.** With 8 configurations tested, the measured PBO (probability of overfitting) was **0.50** and DSR **0.58** (< 0.95), although the best config had net PF 1.68. | `cache/funding_results.json` → `_summary`. Method: Bailey et al. (CSCV) and Bailey & López de Prado (DSR). |
| 3 | **In 5m the cost is the strategy.** The four tested families have **gross expectation ≈ 0** and **net expectation between −0.10R and −0.52R** with taker 5.07 bp/side (the base rules, −0.17R to −0.52R). The cost per trade in R is 0.10–0.40 R. | Section 5.1. `cache/study_results.json`. |
| 4 | **Funding is not modeled as a real cost.** Average 0.0106% per 8h interval, **86% of positive intervals**, annual sum of up to **+30.6%** over notional (2021). In swings of days, the funding weighs 3–5× more than the fees. | Section 5.3, Binance Vision `fundingRate` data. |
| 5 | **The thresholds in §6 are not significance.** With 600 trades and real PF 1.0, the 95%CI of the PF is **[0.85; 1.17]**: the “PF OOS > 1.15” from the prompt fits within the noise. Testing PF 1.15 requires ~900 trades. | Own simulation, section 5.5. |
| 6 | **“WFA on 20% of the data” is statistically empty** in this history: the best daily system generated **58 trades in 6.8 years** and the walk-forward only produced **11 OOS trades** in 2 folds. | Section 5.4. |
| 7 | **“Dynamic slippage by ATR and OBI” is not an execution model.** The evidence is linear impact on OFI with slope ∝ 1/depth and square root law; For retail size the impact is ~0.2 bp, two orders of magnitude below the fee taker. | Cont, Kukanov & Stoikov (2014); Tóth et al. (2011). |
| 8 | **Governance pieces that the prompt takes for granted are missing:** benchmark, data/code/seed hashes, CI in each metric, capacity, bar time, intrabar SL/TP order, session DST, and spec/runner separation. | Sections 3, 6 and `PROMPT_V4.md`. |
| 9 | **Quadrupling assets did not buy power.** The Donchian 1d has PF > 1.4 in BTC, ETH and BNB (XRP 1.00): the edge is transversal. But with market correlation 0.644, the aggregate t of 2.85 remains at **1.67** when discounting the dependency — the same 1.66 for BTC alone. | E21. `runner/out-universe/`. |
| 10 | **The spread assumption is correct in calm and 19× short in crisis.** Measured with the Roll estimator on `aggTrades`: 0.09-0.16 bp on normal days (assumption 0.07) and up to 1.30 bp on 2025-10-10. Impact on R limited to ~0.25 out of 146; It doesn't change any verdict. | E22. `research/cache/spread_results.json`. |

**Verdict on prompt V3: rejected as a research specification.** It serves as a statement of intent (parsimony, costs, OOS, Monte Carlo, versioning), but not as a system: it is not executable, it does not control multiple selection, and its thresholds are incompatible with the statistical power available.

**Verdict on the strategies built after:** **0 approved out of 23 runs** (13 rejected, 7 unfinished). The trend line has a real and transversal edge (1d: net PF 1.50 over 311 trades; 1d+vol targeting 1.50 with Sharpe 0.64) that does not survive the gates due to lack of power, not due to lack of signal: t 1.66 versus 3.0, and MinBTL asks for 14.6 years when there are 6.8. External evidence accompanies skepticism: momentum crashes and compressed carry since 2024 are consistent with an edge that exists and is difficult to collect.

---

## 1. Lo que el prompt hace bien

Not everything is disposable. These parts are preserved in V4:

- Require economic hypothesis before the rule (avoid indicatorism).
- Ban lookahead and require maker/taker differentiation and funding.
- IS/OOS pipeline with blind data and parameter disturbance.
- Monte Carlo for the worst streak and cost stress.
- Separation "the AI ​​proposes, the deterministic engine executes, the operator controls the capital."
- Technical sheet with residual risks.
- BACKTEST → DRY-RUN → LIVE sequence with default shutdown.

---

## 2. The architectural error (the most expensive)

The prompt assigns the AI ​​four incompatible tasks:

```
investigar → generar → backtestear → evaluar
```

An LLM can write the specification of a strategy and reason about results. You **can't** calculate a Sharpe OOS, a PBO, or a Monte Carlo on 718,848 bars, and any prompt that asks you to do so gets one of three things: made-up numbers, numbers from another asset/period, or a negative. The instruction “if a piece of data is missing, declare `[DATA_UNAVAILABLE]`” doesn't fix anything: the model *doesn't know* what it's missing.

**Fix (V4):** Three-layer contract with verifiable artifacts.

```
[IA]  strategy_spec.yml  ──►  [RUNNER determinista]  ──►  result.json  ──►  [IA] auditoría
      (hipótesis, reglas,          (backtest, CSCV,          (métricas,           (veredicto con
       params, costes,              DSR, bootstrap,           equity, trades,      evidencia citada
       requisitos de datos)         WFA, stress)              hashes)              por campo)
```

Hard rule: **AI cannot write a number that does not exist as a field in `result.json`.** If the field does not exist, write `[DATA_UNAVAILABLE]` and request execution. This turns “zero hallucinations” of intention into verifiable restriction.

Practical consequence: the technical sheet must be a JSON with a schema (plus a human render), not free text. See `PROMPT_V4.md` §1.

---

## 3. Specification errors, one by one

### E1. «Sharpe / Sortino > 1.5 / > 2.0» without saying how it is annualized

BTC trades 24/7/365. Annualizing with √252 underestimates; with √365 is correct under iid returns. But Lo (2002, *Financial Analysts Journal* 58(4), 36–52) shows that **multiplying by √k is only valid under iid**: with positive autocorrelation (frequent in 5m by microstructure and in trends) the annualized Sharpe is overestimated. Furthermore, annualizing the Sharpe of 5m bars with √105,120 violates the iid in a brutal way.

**Correction V4:** calculate the Sharpe on **P&L aggregated daily** (or weekly), annualize with √365, and also report the Sharpe with first-order autocorrelation correction and the number of observations. Never annualize from 5m.

### E2. “60/20/20” validation does not control overfitting

Bailey, Borwein, López de Prado & Zhu (*The Probability of Backtest Overfitting*, J. Computational Finance 2016; PDF in `davidhbailey.com/dhbpapers/backtest-prob.pdf`) demonstrate that the hold-out **cannot** estimate the degree of overfitting because it ignores the number of attempts: "as long as the researcher tries more than one strategy configuration, overfitting is always present." Their CSCV method estimates the PBO with S submatrices and C(S, S/2) combinations (with S=16, 12,780 combinations).

Own measurement (section 5.4): **PBO = 0.50** on a grid of 8 Donchian configurations with net PF 1.68 best. That is to say: the probability that the config chosen in-sample is below the OOS median is that of a coin. With the prompt criterion ("rank by OOS robustness") it would have been approved anyway, because the PF OOS on time was high.

**V4 correction:** PBO ≤ 0.20 mandatory, with S=16 and registration of the real number of trials.

### E3. "DSR" does not appear; without it, the ranking is winner's curse

The *Deflated Sharpe Ratio* (Bailey & López de Prado, *JPM* 40(5), 94–107, 2014) adjusts the significance threshold by (a) number of trials, (b) sample length, (c) skewness and kurtosis. Use `E[max SR]` with the Euler-Mascheroni constant. Without this, the best of N backtests have a positive expected Sharpe **even though they are all false**.

In our test, the best system (1d Donchian 40) has Sharpe 0.61, deflated threshold SR₀ = 0.43 and **DSR = 0.58**: its Sharpe cannot be said to be > 0.43 with confidence. Furthermore, the *Minimum Backtest Length* is **11.2 years** and there are only **6.8**.

### E4. «>100 trades» es un umbral mal puesto

- On 5m, 100 trades are reached in ~2 weeks: the threshold does not filter anything. Our 5m systems have 3,507–27,591 trades and **net PF 0.48–0.86**.
- In 1d, the best system in the study has **58 trades in 6.8 years**: the threshold would have rejected it, and rightly so, but for the wrong reason (not because it has few trades, but because with 58 trades no CI allows us to conclude anything).

**V4 correction:** replace ">100 trades" with **power**: CI95% bootstrap of the expectation and the PF, and minimum number of trades per fold WFA (≥30). Always report the IC, not the point.

### E5. Costs: correct in intention, incomplete in practice

Tarifas reales verificadas (2026-11-22):

| Producto | Maker | Taker | Descuento BNB |
|---|---|---|---|
| USDⓈ-M futuros, usuario regular | 0,0200% | 0,0500% | 10% |
| Spot, usuario regular | 0,1000% | 0,1000% | 25% → 0,075% |

Sources: `binance.com/en/fee/futureFee`, FAQ “Fee Structure on Binance”, FAQ BNB 25%. The futures page also shows temporary promotions (maker 0% for U-margined): **the cost model cannot hardcode a promo**.

Lo que falta en el prompt:

1. **Model fills maker.** “Differentiating maker/taker” without modeling the probability of fill is fiction: a limit order may not be executed and, if executed, selects adverse flow. In V4: if maker is assumed, `fill_probability` calibrated with data and a scenario with null execution is required.
2. **Funding as cost in R.** The prompt says "discount", but it does not define the mechanics. Correct formula and its impact, in 3.3.
3. **Spread e impacto medidos, no inventados.** Ver E6.
4. **Cost expressed in R, not in single bps.** A cost of 10.14 bp round-trip is 0.25R of a 0.40% stop and 0.10R of a 1% stop. Without normalizing by the distance of the stop, the number says nothing.

### E6. The proposed slippage model is the wrong one

The prompt asks for “dynamic slippage according to ATR and Order Book Imbalance”. Literature:

- **Cont, Kukanov & Stoikov (2014)**, *Journal of Financial Econometrics* 12(1), 47–88: the short-term price change is **linear in the OFI** (defined on bid/ask, including cancellations), with slope **inversely proportional to depth**. Trade imbalance alone explains less.
- **Tóth et al. (2011)**, *Phys. Rev. exponent 0.4–0.7 depending on market.

Quantitative consequence for BTC retail: with daily σ ~2%, V ~8–15 B USDT and Q = 10,000 USD, √(Q/V) ≈ 10⁻³ → impact ≈ 0.2 bp. The tick is 0.10 USDT (≈0.13 bp at 77,000) and the average spread ~0.07 bp. **The dominant cost is the fee taker (5 bp), not the impact.** Modeling slippage proportional to ATR adds noise and, worse, doubles the volatility already contained in the price.

Additionally, the data needed for a realistic OBI model is not continuously available in the public archive: `bookDepth` exists **only at daily granularity** (snapshots every 30 s, bands ±5%), and monthly `bookTicker` is available in some periods (2023-06 and 2024-01 exist; 2025-01 and 2026-10 return 404). Without complete L2 the book cannot be reconstructed for the entire history.

**Correction V4:** cost = fee + half spread + impact estimated by square root law with V and σ of the asset itself, and **cost sweep until break-even** (not just +50%). If OBI is used, it is limited to the window where data exists and coverage is reported.

### E7. Funding is undervalued

Current formula (Binance, update 2025-09-18):

```
F = [ P_avg + clamp(interest − P_avg, +0,05%, −0,05%) ] / (8/N)
```

with `interest = 0,01%` per 8h interval by default (0.03%/day), `N` = hours of the interval, and cap/floor of **±0.30%** per interval in BTCUSDT (8h interval).

Datos reales 2020-01 → 2026-10 (7.488 eventos, `fundingRate` de Vision):

| Metric | Value |
|---|---|
| Average per 8h interval | **+0.0106%** |
| Intervalos positivos (long paga) | **86,0%** |
| Suma anual de tasas (nocional) 2020 | +17,2% |
| 2021 | **+30,6%** |
| 2022 | +4,2% |
| 2023 | +7,9% |
| 2024 | +12,0% |
| 2025 | +5,1% |
| 2026 (ene–oct) | +2,6% |

Implication: a perpetual long held for one year paid, on average, **≈11.6% of the notional** (0.0106% × 3 × 365) only in funding. In the 1d Donchian 40 system, funding cost **R0.077 per trade** compared to **R0.018 fees**: 4.3× more.

**Correction V4:** `funding_in_R = side · Σ f_i / d_stop`, applied with real timestamps, and separate reporting of fees and funding.

### E8. Kelly without shrinkage is a recipe for ruin

The prompt asks "Kelly with Half-Kelly." Two problems:

1. Kelly is optimal **only if μ and σ are known**. With μ estimated with error (and at 5m the error is enormous), the “estimated” Kelly systematically overbets. MacLean, Thorp & Ziemba (*Good and Bad Properties of the Kelly Criterion*) show that betting 2× Kelly takes the growth rate to zero, and beyond produces negative growth; Half-Kelly is not just “half the risk”: with lognormal utility, the Kelly fraction c gives ≈ c(2−c) of the growth with c·σ of volatility (c=0.5 → 75% of the growth, 50% of the volatility).
2. The prompt does not set **leverage cap** or liquidity limit, and MDD < 20% with full Kelly is incompatible in BTC (see E10).

**V4 Correction:** `f = c · μ/σ²` with c ≤ 0.25–0.5, notional hard cap, and sizing by target volatility (e.g. 15–25% annualized) with explicit MDD budget.

### E9. Monte Carlo iid destruye justo lo que quiere medir

“Resampling trades” (iid) breaks the autocorrelation of the P&L series and the clustering of losses, which is exactly the risk of ruin that we want to estimate. The correct tool is **block bootstrap** or **stationary bootstrap** (Politis & Romano, *JASA* 89:1303–1313, 1994), which preserves weak dependency.

Furthermore, the losing streak is not estimated by resampling isolated trades: it is estimated by resampling **blocks** of the P&L curve and measuring the distribution of maximum drawdown and time underwater. Bailey et al. (“triple penalty rule”) formalize that the expected recovery time is ~3× the time it took to form the maximum loss.

### E10. MDD < 20% ignores the asset

Actual data 2020-01 → 2026-10:

| BTCUSDT perp metric | Value |
|---|---|
| Buy & hold CAGR | **+41,7%** |
| Buy & hold Sharpe (diario, ×√365) | **0,89** |
| Buy & hold MDD | **−76,7%** |
| Annualized volatility 5m per year | 97.6% – 214.0% |
| Mayor movimiento 5m | **+16,09%** (2020-03-13) / −10,46% |
| Mayor movimiento 1h | +34,34% (2020-03-13) |
| Mayor movimiento 1d | +44,92% / **−50,85%** (2020-03) |
| Range 2025-10-09 → 10-11 | **21.89%** (5m minimum −7.76%) |

An MDD < 20% with a long/short strategy in BTC is possible, but then the expected return also drops; the prompt does not reconcile both thresholds. And there is no benchmark: a Sharpe 1.5 with a CAGR of 12% is worse than buy & hold in absolute return and much better in risk, but that can only be seen by comparison.

**V4 Correction:** Mandatory benchmark (BTC buy & hold + T-bill), alpha with IC, and MDD budgeted based on target volatility, not a universal 20%.

### E11. The 30-day dry-run validates nothing

«Any deviation > 10% in slippage or PF blocks LIVE» does not define:

- what slippage estimator (mean bps? median? p95? per side?),
- with what power (30 days × 20 trades = 600 trades → 95% CI of PF = [0.85; 1.17] under real PF 1.0; see 5.5),
- what happens with the funding and with the real fees for the period,
- what is «deviation»: difference of means, distributions, test.

**Correction V4:** the dry-run is an operational smoke test (connectivity, fills, latency, reconciliation) of 30 days *plus* a statistical test: compare the slippage distribution carried out against the model (KS or Mann-Whitney with n≥100 fills), and require that the 95% CI of the PF carried out overlaps with that of the backtest. If no overlap, automatic halt. Promotion to LIVE continues to be an explicit human decision and by canary size.

### E12. Lookahead details that the prompt does not cover and always occur

List of real cheats, each capable of inflating a backtest without being noticed:

1. **Bar semantics:** signal calculated with the `close` of bar t and executed at `close` of t. Correct: execute to `open` of t+1.
2. **Recursive indicators:** EMA/RSI calculated with the entire series in backtest vs. with `startup_candle_count` limited live (*recursive bias* problem, see `freqtrade recursive-analysis`).
3. **Intrabar SL/TP order:** If stop and target touch on the same bar, choosing the target is lookahead. Assume **stop first** (our engine does this).
4. **Gaps:** if the open exceeds the stop, the fill is at the open (worse), not at the stop.
5. **Sessions and DST:** “London 08:00” and “NY 13:30” in fixed UTC change with daylight saving time; a misaligned ORB mixes sessions.
6. **Funding:** is charged at the funding timestamp, not "at the end of the day"; and the sign depends on the side.
7. **Mark price vs last price:** settlements use mark price; the stops for last. Modeling stops with mark price changes results in unpinning events (2025-10-10 is the real case).
8. **Universe:** BTC alone does not have survivorship, but it does have *listing bias* if data prior to 2020-01 is used for the perpetual (they do not exist in the file: the 2019 files return 404) and a different *regime* in spot.
9. **Spot margin / borrow funding:** not covered by the prompt.
10. **Clock and rate limits:** `recvWindow`, clock offset, WebSocket reconnection, endpoint weights.

Freqtrade offers `lookahead-analysis` and `recursive-analysis` (official docs) and explicitly warns that **a negative result does not guarantee absence of bias**. They are a minimum, not a guarantee.

### E13. The "Technical Sheet" is not integrable

Free text with tags cannot be parsed. A bot needs a stable contract: id, version, hash, typed params, costs, data and verdict with numeric fields. See `PROMPT_V4.md` §1 and §11.

### E14. Gobernanza incompleta

"Hash and timestamp" without saying what. A reproducible artifact requires: **dataset hash** (or file version+date), **code git SHA**, **spec hash**, **RNG seed**, and **environment** (pandas/numpy version). The history must be append-only (registry), not "do not overwrite" as a moral norm.

---

## 4. Table of verdicts on the prompt statements

| V3 Prompt Assertion | Verdict | Evidence |
|---|---|---|
| «Zero hallucinations, if one piece of information is missing `[DATA_UNAVAILABLE]`» | **Not executable as is** | The model cannot know that a calculation was not done; fixed with spec→runner contract (§2) |
| «Dynamic slippage according to ATR and OBI» | **Incorrect model for retail** | linear OFI ∝1/depth (Cont et al. 2014); Δ=Yσ√(Q/V) (Tóth et al. 2011); impact ~0.2 bp vs fee 5 bp |
| «Differentiated maker/taker fees» | **Correct but incomplete** | Lack of fill maker probability; real rates 0.02/0.05 (futures) and 0.10/0.10 (spot) |
| «Discount funding» | **Correct, underrated** | 86% positive intervals; +30.6% annual in 2021; 4.3× the fees on swings |
| «1–2 tick latency» | **Insufficient** | In 5m, 1 bar; in 1d, the fill is to the next open. "Ticks" is not defined in a bar chart |
| «WFA over 20% of the data» | **No power** | 11 OOS trades in 2 folds with daily data |
| «Monte Carlo 1,000 iterations resampling trades» | **Wrong method** | IID breaks clustering; use stationary bootstrap (Politis & Romano 1994) |
| «Disturb ±10/20% and see if it collapses» | **Correct, incorrectly specified** | “Collapse” criterion missing: p. e.g. PF remains >1 and expectancy remains sign throughout the neighborhood |
| «PF > 1.3 IS / > 1.15 OOS» | **Not significant** | 95% CI of PF with 600 trades = [0.85; 1.17] |
| «>100 trades» | **Threshold incorrectly set** | 5m: 100 trades in 2 weeks; 1d: 58 trades in 6.8 years |
| «Sharpe > 1.5, Sortino > 2, Calmar > 1, Recovery > 2» | **Arbitrary and contradictory** | Calm>1 + MDD<20% ⇒ CAGR>20%; Sharpe 1.5 on 5m net was not observed in any config |
| «MDD < 20%» | **No asset context** | BTC B&H MDD −76.7%; annual vol 98–214% |
| «Rankear por robustez OOS» | **Winner's curse** | PBO 0,50 y DSR 0,58 en 8 configs |
| «Dry-run 30 days, deviation >10% blocks» | **No power or metric** | CI of PF at 600 trades ±17% |
| «Semantic versioning with hash» | **Incomplete** | Missing data hash, SHA code, seed, environment |
| «AI does not touch live controls» | **Correct and preserved** | — |
| «AI investigates and proposes; the system verifies; the engine runs» | **Correct, but the prompt does not implement it** | The prompt asks the AI ​​to verify and execute |

---

## 5. Actual results of the baseline study

**What it is and what it is not.** It is not an operating strategy or a search for profitability. It is a reproducible testbed to measure two things: (a) how much it costs to operate on 5m, (b) whether the V3 prompt criteria would have passed something. Engine: one position at a time, signal at the close of t, fill at the open of t+1, stop/target with high/low, stop first in a tie, gap at open, time-stop, risk 0.5% per trade, cost in R = cost_rt/distance_stop.

**Data.** BTCUSDT perpetual, klines 5m, 2020-01-01 → 2026-10-31: **718,848 bars, 0 gaps, 0 duplicates**, price 3,621.81 → 77,522.60. Source: `data.binance.vision` (monthly, UM). Also verified that the 2019 files **do not exist** (404) and that spot 5m starts in 2017-08.

### 5.1 Five minutes: cost eats everything

Coste aplicado: taker 5,07 bp/lado (fee 5 bp + medio spread 0,07 bp) ⇒ **10,14 bp round-trip**.

| Familia | Config | Trades | PF bruto | PF neto | Exp. bruta (R) | Exp. neta (R) | Coste/trade (R) |
|---|---|---|---|---|---|---|---|
| Trend | Donchian 288 | 5.449 | 1,002 | **0,643** | +0,001 | **−0,313** | 0,25 |
| Momentum | EMA 48/192 | 4.495 | 1,039 | **0,530** | +0,026 | **−0,465** | 0,36 |
| Mean reversion | z2 / 96 | 21.045 | 0,931 | **0,494** | −0,035 | **−0,338** | 0,23 |
| ORB | 30 min (NY/Londres) | 4.461 | 1,047 | **0,710** | +0,028 | **−0,218** | 0,18 |

Reading: **the raw expectation is indistinguishable from zero in all four families**. With 5m there is no exploitable signal in these simple rules; the entire net result is cost. And the cost is not a detail: the Donchian 288 pays 798 trades/year × 0.25R = **~200R/year**; with 0.5% risk per R are **~100% of the equity per year in costs**, before any edge.

Sensitivity (same grid): with maker 2.07 bp/side, the net PF ranges from 0.72 to 0.90; with stress 7.6 bp/side, from 0.33 to 0.66. That is to say: **no reasonable cost scenario saves the proven 5m rules.**

### 5.2 Why: cost in R ∝ 1/stop distance

| Config | Stop mediano | Coste 10,14 bp en R |
|---|---|---|
| Trend 288 (ATR 1,5×) | 0,403% | 0,25R |
| Momentum EMA 48/192 | 0,281% | 0,36R |
| ORB 30 min | 0,562% | 0,18R |
| Trend 576 + floor 100 bp | 1,000% | 0,10R |

A wider stop reduces the cost in R but also the frequency and size of the position. **There is no "best slippage" that will fix this; It is fixed with less rotation or with a longer horizon.**

### 5.3 High timeframes: the edge appears and the funding weighs

Same motor, resampled data from the same 5m. Net PF = fees taker (10.14 bp) **+ real funding**.

| TF | Config | Trades | Gross PF | PF with fees | **PF with fees+funding** | Sharpe | MDD | t-stat |
|---|---|---|---|---|---|---|---|---|
| 4h | Donchian 24 | 524 | 1,155 | 1,072 | **1,055** | 0,19 | −15,3% | 0,50 |
| 4h | Donchian 48 | 358 | 1,238 | 1,154 | **1,128** | 0,35 | −10,3% | 0,92 |
| 1d | Donchian 20 | 78 | 1,625 | 1,587 | **1,490** | 0,54 | −4,1% | 1,42 |
| 1d | Donchian 40 | 58 | 1,877 | 1,833 | **1,683** | 0,61 | −4,6% | **1,60** |
| 1d | Donchian 55 | 47 | 1,781 | 1,742 | **1,579** | 0,49 | −2,8% | 1,27 |
| 1d | Donchian 100 | 39 | 1,193 | 1,167 | **1,033** | 0,03 | −4,2% | 0,08 |
| — | **BTC buy & hold** | — | — | — | — | **0,89** | **−76,7%** | — |

And here's the point that the V3 prompt can't see: **none of these configurations would pass a multiple selection check**, even if their PF is attractive.

| Test | Resultado | Umbral razonable | Veredicto |
|---|---|---|---|
| PBO (CSCV, 8 configs, S=10, 252 splits, ranking por Sharpe) | **0,50** | ≤ 0,20 | **Falla** |
| DSR del mejor (Sharpe 0,61) | **0,58** | ≥ 0,95 | **Falla** |
| deflated SR₀ | 0.434 | — | The Sharpe 0.61 does not overcome the noise of 8 trials |
| MinBTL | **11.2 years** | ≤ 6.8 available | **Fail** |
| Hurdle Harvey-Liu-Zhu (t > 3) | SR > **1,147** | 0,61 observado | **Falla** |
| Walk-forward (train 2a / test 6m) | **11 trades OOS** en 2 folds | ≥ 30/fold | **Falla** |

Honest interpretation: the study does not prove that daily trend-following in BTC does not work. It shows that **with 6.8 years, 8 configurations and a naive rule, it cannot be said to work** — which is precisely what the V3 prompt does not distinguish.

### 5.4 Coste de funding medido

| Concepto | 1d Donchian 40 |
|---|---|
| Fees por trade (en R) | 0,018 |
| Funding por trade (en R) | **0,077** |
| Funding / fees | **4,3×** |
| Annualized cost (8.5 trades/year) | ≈ 0.8R ≈ 0.4% of equity |

In 5m the funding is irrelevant (intraday position); in 1d–swing it is the first cost. **A model that only discounts fees approves strategies that lose due to funding.**

### 5.5 Statistical power: the missing number in the V3 prompt

Simulation of PF with payoff 1:1 and real PF 1.0 (20,000 replicas per size):

| Trades | IC95% del PF |
|---|---|
| 300 | [0,796; 1,256] |
| 600 | [0,852; 1,174] |
| 1.500 | [0,904; 1,107] |
| 3.000 | [0,932; 1,075] |

Trades necessary for the 95%CI to exclude PF = 1.0:

| PF real | Trades |
|---|---|
| 1,15 | **900** |
| 1,30 | 300 |
| 1,50 | 200 |

Conclusion: The “PF OOS > 1.15” threshold **is not verifiable with less than ~900 trades**, and a 30-day dry-run with 20 trades/day (600 trades) has a ±17% CI around 1.0. The blocking rule for “>10% deviation in PF” triggers with pure noise.

### 5.6 Tail risk

The data contains what backtests typically smooth out:

- 2020-03-12/13: **−50.85% in 1 day**, **+16.09% in a 5m bar**, **+34.34% in 1h**.
- 2021-05-19: −22,97% en 1h.
- 2025-10-10: range of **21.89%** in ~48h, minimum of 5m −7.76%, in the largest liquidation event in history (>19 B USD according to CoinDesk/Reuters).

Any 1–2% stops are executed well below the level in these episodes; The engine gap model (fill to open) is mandatory, and yet optimistic in the face of a book that empties.

---

## 6. The pipeline that does hold up

```
0. SPEC         → YAML validado contra JSON Schema (params tipados, sin texto libre)
1. DATOS        → descarga + checksum + chequeos de integridad + hash + cobertura
2. COSTE        → coste_R = (2·fee + spread + impacto) / d_stop  +  funding_R
3. BACKTEST     → 1 posición, closed-bar, fill t+1, stop-first, gap al open
4. SELECCIÓN    → CSCV/PBO con S=16 y registro de TODOS los trials
5. DEFLACIÓN    → DSR con N independiente (o N̂ por correlación media) + haircut HLZ
6. ROBUSTEZ     → perturbación ±10/20% (plateau), stress de costes 1,5×/2× hasta break-even
7. MONTE CARLO  → stationary bootstrap (bloques), 10.000 réplicas, MDD y tiempo bajo el agua
8. RÉGIMEN      → segmentos ex-ante con cuantiles expansivos (nunca sobre todo el histórico)
9. WFA          → folds con ≥30 trades; si no se alcanza, el veredicto es INCONCLUSIVE
10. BENCHMARK   → BTC B&H + alpha con IC; sin benchmark no hay veredicto
11. DRY-RUN     → 30 días smoke test + test de distribuciones de slippage + IC del PF
12. LIVE        → off por defecto, tamaño canario, kill-switch, decisión humana
```

**Approval gates (all mandatory, none replaceable with another):**

| Puerta | Umbral |
|---|---|
| Integridad de datos | 0 gaps no explicados, 0 duplicados, hash registrado |
| PBO | ≤ 0,20 |
| DSR | ≥ 0,95 |
| t-stat OOS (o haircut HLZ) | ≥ 3,0 |
| IC95% inferior del PF OOS | > 1,00 |
| Trades totales / por fold WFA | ≥ 300 / ≥ 30 |
| Stress de costes 2× | PF sigue > 1,00 |
| Funding included | Yes, with real timestamps |
| Parameter plateau | PF > 1.00 in the entire neighborhood ±20% |
| Benchmark | Alpha > 0 con IC que excluya 0 |
| MDD | ≤ presupuesto declarado (no un 20% universal) |
| Verdict | Approved / Rejected / **Unfinished** (the latter is valid and frequent) |

The **UNFINISHED** category is the most important novelty compared to V3: it allows you to say "there is not enough data" without approving by omission or rejecting by bias.

---

## 7. Cambios concretos de V3 → V4

| Area | V3 | V4 |
|---|---|---|
| Role of AI | Generate, test, evaluate | Generate **spec** and **audit** runner results |
| Metrics | They are written by AI | Only `result.json` fields with cited path |
| Anti-overfit | IS/OOS/WFA + disturbance | + PBO, DSR, MinBTL, haircut HLZ, N of trials |
| Costes | Fees + slippage ATR/OBI + funding | Fee real + spread + ley √(Q/V) + funding por timestamp, **en R** |
| Frequency | 5m run | 5m only if `cost_R` and rotation allow it; default 15m–4h for signal |
| Power | «>100 trades» | IC bootstrap + minimum per fold + INCONCLUSIVE verdict |
| Monte Carlo | IID on trades | Stationary bootstrap on P&L blocks |
| Sharpe | Undefined annualization | Diary, ×√365, with autocorrelation note (Lo 2002) |
| Dry-run | 30 days, 10% PF | Smoke test + distribution test + IC; human promotion |
| Version | hash + timestamp | data hash, git SHA, spec hash, seed, environment |
| Entrega | Texto libre | JSON Schema + render |

---

## 8. Mathematical annex

**Coste en R**

```
c_rt   = 2·(fee + half_spread + impact)          [fracción del nocional]
cost_R = c_rt / d_stop,  d_stop = k·ATR_t / P_t   [fracción del precio]
```

**Funding en R**

```
funding_R = side · Σ_{t_i ∈ (t_entry, t_exit]} f_i / d_stop
```

**Kelly fraccional** (MacLean–Thorp–Ziemba)

```
f* = μ/σ² ;  f = c·f* ,  c ∈ (0,1]
crecimiento ≈ c(2−c)·μ²/(2σ²) ;  volatilidad ≈ c·σ
```

**Sharpe y t-stat**

```
SR_diario = mean(r_d)/std(r_d) ;  SR_anual = SR_diario·√365  (solo bajo iid)
t = SR_anual·√T_años
hurdle HLZ: SR > 3/√T
```

**DSR** (Bailey & López de Prado 2014)

```
SR₀ = √Var({SR_n}) · [ (1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e)) ],  γ ≈ 0,5772
DSR = Φ( (SR − SR₀)·√(T−1) / √(1 − γ₃·SR + ((γ₄−1)/4)·SR²) )
```

**MinBTL** (Bailey et al., *Notices AMS* 2014)

```
MinBTL ≈ 2·ln(N) / E[max SR]²   [años]
```

**PBO/CSCV** (Bailey et al. 2016): split the series into S blocks; for each combination of S/2 blocks as IS, choose the best IS config, calculate its normalized OOS range ω and the logit λ = ln(ω/(1−ω)); PBO = P(λ < 0).

**Ley de impacto**

```
Δ = Y·σ·√(Q/V),  Y ≈ 1
OFI: Δp ≈ (1/depth)·OFI
```

---

## 9. Verification with deterministic runner (E15)

`PROMPT_V4`'s contract requires that no performance number be produced by a model. For
verify that the contract is executable and not just declarative, the runner was implemented and
They re-executed three of the runs already recorded.

### E15. The registry declared a `atr_k` that the engine did not use

`research/study_costs.py` receives the stop distance within each input tuple
(`(bar_index, side, stop_distance)`); field `Exit.k_atr` **does not participate** in `run_trades`.
All runs were generated with `1,5 × ATR(14)`, but `build_registry_seed.py` wrote
`params.atr_k = 2.0` for the 4h/1d variants.

Consequence: the **registration metrics are correct** (correspond to 1.5×ATR); what was
wrong was the parameters metadata, which is just what an auditor would use to re-execute. A
record with incorrect parameters is a record that cannot be verified.

Correction: `build_registry_seed.py` declares `atr_k = 1.5` and `Exit(1.5, …)`; the discovery remains
noted as an event in the registry log. No run is rewritten (append-only): the
Historical artifacts retain their original metadata and the runner documents the difference.

### Exact reproduction

| Spec ejecutada | Trades | PF bruto | PF neto | IC95% PF | MDD | Sharpe | Corrida registrada |
|---|---|---|---|---|---|---|---|
| `btc-trend-1d-donchian-40` | 58 | 1,877 | 1,683 | 0.912–2.685 | −4.6% | 0.64 | identical |
| `btc-trend-4h-donchian-24` | 524 | 1,155 | 1,055 | 0.843–1.276 | −15.3% | 0.15 | identical |
| `btc-mom-5m-ema-12-48` | 15.102 | 0.998 | 0.490 | 0.472–0.509 | −100.0% | −12.73 | identical |

Only difference: `t-stat` of the 1d comes out 1.67 compared to 1.66 registered, due to Sharpe rounding in
the fourth decimal. Everything else matches the digit.

### What the runner adds about the record

| Gate of §6 | SQLite Registry | Runner |
|---|---|---|
| Data integrity | declared in the seed | recalculated from file + `data_hash` |
| t-stat OOS | did not exist (everything was in-sample) | calculated on the 20% reserved |
| 95%CI of PF OOS | only on the total | per section IS/OOS/reserve |
| Stress 2× | yes | yes, plus **break-even cost** per bisection |
| Plateau ±10%/±20% | not | yes, re-executing the disturbed spec |
| Alpha vs BTC with IC | not | yes, daily excess block bootstrap |
| MDD vs budget | yes | yes |
| PBO/DSR/MinBTL/WFA | yes (at cycle level) | `null` + `missing_artifacts` → INCONCLUSIVE |

The runner **does not** replace the cycle: PBO, DSR, MinBTL and WFA require the set of
configurations, and that is why they are reported as absent instead of being estimated with a single spec. A
veredicto `APPROVED` sigue siendo imposible sin ellos.

### Verification of the three specs

```
BTC-TREND-1D  n=58     PF neto 1,683  CI95 [0,912; 2,685]  MDD −4,6%   break-even 269,5 pb RT
BTC-TREND-4H  n=524    PF neto 1,055  CI95 [0,843; 1,276]  MDD −15,3%  break-even  17,7 pb RT
BTC-MOM-5M    n=15102  PF neto 0,490  CI95 [0,472; 0,509]  MDD −100,0% sin break-even
```

Economic reading of these three numbers: 4h and 5m die due to cost (break-even 17.7 bp vs.
at 10.14 bp paid, and in 5m it does not even reach PF 1.00 with zero cost); 1d has a cost margin
wide (269.5 bp) but not powerful: 58 trades and 10 in OOS. None beats BTC with any significance.

### E16. The registry and the runner could give different verdicts

When registering a spec from the runner a real inconsistency appeared: for
`BTC-TREND-1D-v1.0.0-1d_40` the server returned `INCONCLUSIVE` and the runner `REJECTED`. It was not a
calculation failure of either of them: the record only evaluated 7 doors and the one that knocks down the 1d
is the **alpha versus buy & hold** (−72.8% annual, 95% CI [−147.7%; +11.4%]), which the record
I didn't know. Two sources of truth with different verdicts is exactly the failure that this
informe denuncia en el prompt original.

Correction, without rewriting history:

- `POST /api/runs` accepts `alpha_annual` and `plateau_pass`; with them the server adds the doors
  `benchmark_alpha` and `plateau` and applies the same rejection rule as the runner. Verified: the
  same spec goes from `INCONCLUSIVE` to `REJECTED` with reason «null or negative alpha vs buy &
  hold».
- If the verdict sent by the runner (`runner_verdict`) differs from the recalculated one, the server
  responds with `conflict` and writes an event `audit` to the log. Nothing is corrected in silence.
- Historical runs retain their verdict (append-only); the Runner view marks the
  discrepancy on screen with the reason.

```
registro: 201 verdict=REJECTED reason="alpha nulo o negativo frente a buy & hold" conflict=None
          gates: 7 de registro + benchmark_alpha(-0,7284) + plateau(plano)
```

### E17. Four of the twelve doors could never be evaluated

El runner dejaba PBO, DSR, MinBTL y WFA en `null` y anotaba `missing_artifacts`. Era honesto —no
figures were invented—but it left the system in an alley: **no strategy could go beyond
`INCONCLUSIVE`**, no matter how good it was, because three of those four doors are in
`REJECT_ON_FAIL` and its absence was recorded as missing data forever.

Those four doors are not properties of a backtest, they are properties of a **selection**. By
That cannot be added to the runner: you have to run the universe and measure how it was chosen. HE
implemented `runner/selection_cycle.py`:

| Door | Method | Implementation |
|---|---|---|
| PBO | CSCV, Bailey-Borwein-López de Prado-Zhu (2015) | 15 configurations × 2,496 days → daily matrix; 10 blocks; the 252 5+5 partitions; OOS rank of IS winner |
| DSR | Deflated Sharpe, Bailey & López de Prado (2014) | SR₀ with `Var({SRₙ})` of the 5 variants of the same hypothesis; skew and kurtosis adjustment |
| MinBTL | `2·ln(N)/SR²` | compared to the actual coverage of the dataset |
| WFA | expansive window with 30% heating | 5 folds; in each one it is chosen by PF IS and PF is measured and trades OOS |

Universe: 5 parametric neighborhoods (×0.5 ×0.7 ×1.0 ×1.4 ×2.0) on the parameter that was fitted
in each family — Donchian N in 1d and 4h, slow EMA in 5m. 15 configurations, 2,496 days.

**Resultado medido** (`runner/validation/CYCLE-2026-11-selection.json`, `specs_hash 87eea8aa…`):

| Puerta | Valor | Umbral | |
|---|---|---|---|
| PBO | 0,238 | ≤ 0,20 | falla |
| DSR | 0,792 | ≥ 0,95 | falla |
| MinBTL | 14.6 years | ≤ 6.8 available | fails |
| Trades/fold | 6 | ≥ 30 | falla |

Three readings that the previous record could not give:

1. **PBO improves by expanding the universe, and still fails.** With the 8 configurations of the
   study 5m the PBO was 0.50; with the 15 of the three families it drops to 0.238. Stay above
   0.20: On 24% of partitions, the winning in-sample configuration falls below the
   median out-of-sample. More selection data helps, but it doesn't fix it.
2. **The DSR says that the Sharpe does not survive.** The best annual Sharpe in the universe is 0.61 and the
   maximum expected by chance among 5 variants is 0.34. With 58 trades, the probability that that
   Sharpe actual is 0.792, down from 0.95.
3. **The walk-forward does win, and it is not enough.** The selection procedure produces PF 1.387 over
   43 out-of-sample trades in 5 folds — the signal exists. But 6 trades per fold do not allow
   affirm nothing: it is the same power problem as the rest of the report, seen from the inside.

Effect on runs: the three specs go from `INCONCLUSIVE` to `REJECTED` with the 12 doors
evaluated and zero missing data. The cycle was recorded by `POST /api/cycles`, a new endpoint
that **don't believe the figures**: requires the `validation_ref` of the artifact and returns `409` if any
payload number does not match the cited file.

### E18. Segmentation by regimes did not partition trades

By adding the regime cutoff (volatility and trend in tertiles) to close the last step
pending the pipeline, the count revealed the error: the three sections added up to 20,136 trades on a
run of 15,102. The third leg used `values >= q1` instead of `values >= q2`, so
also carried the middle bracket — two-thirds of the sample labeled “high volatility.”

The PF per regime of the three specs was incorrectly calculated. Corrected, and now there is a test that requires
that the three sections of each axis add up to exactly the number of trades:

```
BTC-MOM-5M    n 15102 | suma buckets 15102 | OK
BTC-TREND-1D  n    58 | suma buckets    58 | OK
BTC-TREND-4H  n   524 | suma buckets   524 | OK
```

### The regime explains the 4h

With the corrected cut, a pattern appears that no aggregate metric showed:

| Corrida | PF volatilidad baja / media / alta | PF quieto / deriva / tendencia |
|---|---|---|
| 1d Donchian 40 | 2,91 / 1,31 / 1,15 | 1,08 / 1,71 / **2,42** |
| 4h Donchian 24 | 1,07 / 1,09 / 1,00 | **0,73 / 0,81** / 1,83 |
| 5m EMA 12/48 | 0,27 / 0,55 / 0,78 | 0,30 / 0,47 / 0,82 |

The 4h is flat in volatility and **loses money in the lateral market** (PF 0.73 and 0.81) gaining it
all in trend (1.83). His aggregate net PF of 1.055 is not a weak edge: it's a real edge
offset by two regimes in which the rule should not operate. The 5m, on the other hand, loses in
all sections: there is no regime that saves it, only cost.

**What you don't do with this.** The immediate temptation is to add a trend filter to the 4h and
measure it again. It would be data snooping: the regime was identified by looking at the full 6.8 years, so
that a filter built now and validated on the same data inherits the bias that this report
measure. The correct way is to treat it as a new hypothesis — spec `donchian` with condition
regime, own selection cycle, and data after this date as the sole judge. Is left over
noted as a line of work, not as a result.

### The entire record was re-run: 19 of 19

The log metrics were written by `research/` scripts. The engine that produces them is
a different piece. Until now, no one had verified that they coincided for the 19 runs, only
para 3 specs de referencia.

`runner/verify_registry.py` rebuilds each run from its own `params` — family, framework
temporal, rule, ATR, objective, time-stop, cost and funding — re-executes it on the same dataset and
compares against what is stored. Does not read `runner/out/` or the cycle artifact: part of the database
data and engine, which is what makes the check meaningful.

```
19/19 corridas reproducen al dígito   (n exacto · PF/MDD/t ±0,0015)
```

| Familia | Corridas | PF neto observado |
|---|---|---|
| Donchian (5m/4h/1d) | 10 | 0,643 – 1,683 |
| EMA 12/48 – 48/192 | 3 | 0,490 – 0,530 |
| Reversal z=2 (N 48/96/192) | 3 | 0.478 – 0.537 |
| ORB 15/30/60 min | 3 | 0,624 – 0,746 |

Having them all reproduce does not validate any strategy: it validates the **instrument**. It means that the
Figures in this report come from running the code, not from a transcription, and that anyone
you can reach the same number from the database with one command.

The verifier also confirms the E15 diagnosis from the other side: it uses `1.5·ATR` because it is
that the engine ran, and leaves the value in the report (`atr_k_executed`) so that the discrepancy with
el metadato de 4h/1d sea visible en lugar de silenciosa.

### Sensitivity test: what happens if the universe is the 19 runs

The canonical cycle measures the PBO over parametric neighborhoods (15 3-axis configurations). But
The researcher looked further: he also ruled out momentum, reversal and ORB in 5m. If the space of
actual search was 19 configurations, the PBO should count them.

It can be measured: `selection_cycle.py --from-registry` reconstructs the 19 recorded runs as
executable specs and repeat the gates on that universe. The result disproves an intuition.

| Door | Canonical (15) | Registration (19) |
|---|---|---|
| PBO | 0,238 | **0,000** |
| DSR | 0,792 | 0,843 |
| SR₀ anual | 0,34 | 0,28 |
| MinBTL | 14.6 years | 15.8 years |
| Trades/fold | 6 | 6 |

**The PBO of 0.000 is not robustness, it is an artifact.** Nine of the 19 configurations lose money
in all time blocks, so the in-sample winner (1d Donchian 40) also wins outside
sample by elimination: the CSCV has nothing to discriminate. A low PBO requires a universe
**homogeneous**, where all candidates are plausible. Mixing families with and without edge makes
the metric rewards the obvious.

That is why the canonical cycle does not adopt this universe. The experiment is preserved as
`runner/validation/sensitivity/CYCLE-2026-11-full.json` (outside the glob consumed by the runner) and
displayed in the interface marked *test, non-canonical*.

What it does provide is the **DSR by group of hypotheses**, which orders the time frames without
ambiguity:

| Familia | Trials | DSR | Sharpe anual vs SR₀ |
|---|---|---|---|
| TREND-1D | 5 | 0,843 | 0,61 vs 0,28 |
| TREND-4H | 3 | 0,573 | 0,35 vs 0,28 |
| TREND-5M | 2 | 0,000 | −4,08 vs 0,66 |
| MOM-5M | 3 | 0,000 | −6,46 vs 2,62 |
| MR-5M | 3 | 0,000 | −11,32 vs 2,49 |
| ORB-5M | 3 | 0,000 | −3,26 vs 1,12 |

No family approves 0.95, but the distance to the threshold is informative: 1d is 0.11,
4h at 0.38, and everything 5m has negative Sharpe — it's not that it doesn't overcome the noise, it's that it loses
money before comparing. The cost per operation, with 4,000 to 27,000 operations, eats up any
intraday signal of this sample.

### None of the 19 bats to buy and hold

A PF of 1.68 says nothing about whether it was advisable to trade instead of buying the asset and waiting. He
verifier now measures this excess in the out-of-sample section (60–80% of the interval), with
bootstrap de bloques.

```
0 baten · 6 sin concluir · 13 pierden
```

The pattern is not accidental: the six "unfinished" are the three variants of 1d and the three of 4h
— the only ones with PF > 1 — and their interval touches zero above without crossing it. Everything 5m loses
with the integer interval negative.

| Settings | annual α | IC95 | Verdict |
|---|---|---|---|
| 1d Donchian 55 | −63,1% | [−130%, +16%] | sin concluir |
| 1d Donchian 40 | −72,8% | [−148%, +11%] | sin concluir |
| 4h Donchian 24 | −76,8% | [−155%, +8%] | sin concluir |
| 1d Donchian 10 | −81,4% | [−155%, −2%] | pierde |
| ORB 60 min | −127,1% | [−211%, −43%] | pierde |
| EMA 12/48 | −558,4% | [−671%, −447%] | pierde |

**The direct comparison is unfair, and that is why it is also made equal.** A rule that risks
0.5% per trade produces small returns per construction: loses against an asset that rose
a lot for reasons of position size, not edge. The verifier scales the daily series by
σ(B&H)/σ(strategy) and repeat the calculation:

```
a igual riesgo: 0 baten · 7 sin concluir · 12 pierden
mejor caso: −28,6% anual con apalancamiento ×17,5
```

That is: to match the volatility of buy and hold, the best setup would need
leveraged 17.5 times and would still be 28.6% annually below. The scaling is constant and not
capitalizes the leverage (which would also multiply the drawdown), so the number is
optimistic for the strategy, not pessimistic.

The operational conclusion of the entire report fits here: in this sample, none of the 19
configurations justify trading rather than holding the asset.

### E19. The gate found what no one had looked at

`runner/verify_all.py` exists to answer just one question before quoting any figures:
Is all this still true? In its first run it found three real defects.

**1. The seed script did not compile.** In `research/build_registry_seed.py` the list of frameworks
Temporaries and the `for` loop had remained on the same line, as a result of a previous edition:

```python
htf = [("4h", 12, 20), ..., ("1d", 100, 90)]    for rule, n, hold in htf:
```

`ast.parse` fails. The existing record had been generated before that edit, so nothing was
noticed: the project had a file that could not be executed and no process checked it. It is the
type of error that only appears when someone tries to reproduce the work from scratch.

**2. The artifacts quoted one cycle and consumed another.** The three `result.json` said
`cycle_id: CYCLE-2026-11` while their PBO/DSR figures came from `CYCLE-2026-11-selection`. He
`--validation`'s default was a fixed route (`CYCLE-2026-11.json`) and the interface showed the
latest directory artifact; Nobody compared both things. An artifact that names a
cycle different from the one that judged it is a traceability problem, not a format problem: it invalidates the field
`cycle_id` as proof.

Correction: the default becomes the directory ("use the most recent", the same as the interface) and the
`cycle_id` that is written **is read from the consumed validation artifact**, not from the line
commands. If they do not match, notify via stderr and record the real one.

**3. Un tipo de evento mal escrito se degradaba en silencio.** `POST /api/events` aceptaba
any `type` and fell to `note` when it was missing. Three audits entered as `note` to send
`kind` instead of `type`, and the log showed them as human observations, losing their
meaning. Now the endpoint rejects unknown fields, validates `type` against
`{run, audit, note, cycle}` y exige `run_id` en los eventos de tipo `run`:

```
kind mal escrito -> 400 campos desconocidos: ['kind']; se espera 'type', no 'kind'
type inválido    -> 400 type inválido: 'kind'
run sin run_id   -> 400 un evento de tipo 'run' necesita run_id
audit correcto   -> 201 {"id": 28, "type": "audit"}
```

Events 25–27 **were not rewritten**: they are still in the log as `note` and event 28 documents
What happened. Rewriting history is just what this record exists to prevent.

The gate remains as a single command, with exit code for CI:

```
$ python runner/verify_all.py
  ok   sintaxis  9 py · 1 js
  ok   tests     49 tests, 1.964s OK
  ok   registro  19/19 corridas reproducen al dígito
  ok   puertas   3 artefactos · 36 puertas evaluadas
  ok   ciclo     CYCLE-2026-11-selection · data 80d6a6014eb92b23 · PBO 0.2381 · DSR 0.7917

5 de 5 comprobaciones pasan
```

There is a third implicit finding: **none of this was detected by the tests**. The test suite covers the
engine and metrics, not the project. A file that does not compile and a misquoted field are errors of
integrity of the repository, and for that you need to execute the repository, not its functions.

---

### E20. Two standard methods disagree on PBO, and one of mine was biased

The 2024-2026 literature review brought three corrections that affect the selection cycle.

**First: the PBO depends on the method more than the report allowed.** The cycle published a
single PBO of 0.238 measured with CSCV (symmetric partitions, half in and half out). I added
CPCV—combinatorial purge-and-seize cross-validation, the method that recent literature
encuentra superior a walk-forward para controlar falsos descubrimientos (Knowledge-Based Systems,
vol. 305, Dec. 2024)—on the same universe and the same data:

| Method | Value | Threshold 0.20 | Paths |
|---|---|---|---|
| PBO · CSCV (S=10, 252 particiones) | 0,238 | falla | 252 |
| PBO · CPCV (10 bloques, 2 de test, purga 1) | 0,156 | pasa | 45 |

The threshold falls right in the middle. The honest conclusion is not to choose the right number: it is that
**with 15 configurations and 6.8 years, the PBO in this range does not distinguish**, and holding "the PBO gate
"failure" as strong evidence was more than the data supports. The door continues to be evaluated with
CSCV because it is the declared and pre-registered method, and CPCV is published alongside. The verdict does not change
because it does not depend on this door: Net PF 1.683 on 58 trades, t OOS 1.66, MinBTL 14.6 years on
6.8 available and negative alpha reject it separately.

**Second: when implementing CPCV I found a bias of mine.** The first version discarded all
partition in which the training side was below half of the blocks. As
each test block prohibits its neighbors by purging, which systematically eliminated the paths
with separate test blocks: it reported 0.150 measured on 20 paths out of 45 possible. Corrected to
“at least two training blocks”, the number is 0.156 over the 45 complete paths. The bias
It didn't change the conclusion, but it measured a non-random subsample and presented it as the total.

**Third: the PSR and the DSR answer different questions, and both matter.**

| Diagnosis | Value | Question |
|---|---|---|
| PSR against zero, without deflation | 0.968 | Is there a signal, or is this noise? |
| DSR with 5 tests, SR₀ 0.34 annually | 0.792 | Does that signal survive having tried 5 variants? |

Both are true at the same time: there is something above zero, and it is not enough to attribute it to the rule
after adjusting for multiplicity. Presenting only the DSR made it seem like there was nothing; introduce
the PSR alone would have been a sale. The independent review of the geometry of plateaus reaches the
same conclusion by another way: on 9,000 simulated optimization problems, the simple PSR
was the best single diagnosis and fixed “plateau robustness” thresholds are not calibrated
(*Plateaus, Peaks, and the Probability of Backtest Overfitting*, 2025). That's why the plateau door
±20% is declared as a heuristic, not as a test: it is still in the pipeline because it detects peaks
evident isolates, but not presented as statistical evidence.

**Contexto de literatura que respalda el veredicto negativo.**

- Crypto momentum suffers severe crashes and a single asset can make the market insignificant.
  portfolio return; volatility scaling mitigates the problem (Financial Markets and
  Portfolio Management, 2025; Finance Research Letters, vol. 85, 2025: Sharpe 1,12 → 1,42). Nuestro
  4h loses precisely in the low volatility sections (PF 0.73 in "quiet"), which is the regime
  where scaling would help.
- The perpetual futures carry (long spot, short perp) was very profitable and **its profitability was
  compressed strongly since 2024** (BIS Working Paper 1087; *Cryptocurrency as an Investable Asset
  Class*, arXiv 2510.14435, 2026). This matters for the funding door: the funding sign no longer
It is 2021, and a long perp strategy pays a carry that is no longer marginal.
- The evidence of momentum in crypto is discussed: there are works that find it robust in
  large-caps and others who call it illusion (Grobys, *Cryptocurrency Momentum: Is It an Illusion?*,
  International Journal of Finance & Economics, 2026). A single study does not support a strategy.

---

### E21. Diversification between crypto assets does not buy power

The rejection of the trend line was never for profitability: ensemble 1d has net PF 1.50
over 311 trades. It was for power. With only one asset and 6.8 years, the only way out was to wait for a
decade, so the next step was to expand the universe: BTC, ETH, BNB and XRP perpetual, 5m from
2020, with the same source and the same integrity validation.

**Integrity.** Four assets, 0 gaps and 0 duplicates after filling in the daily file
gaps that monthly ones leave at the end of the month (XRP had 72 hours and 48 hours absent in February and March of
2022; 7 days recovered). Common window 2020-02-10 → 2026-10-31, 6.72 years, limited by BNB.

**The edge is partly transverse.**

| Activo | Trades | PF neto | Sharpe | t | MDD |
|---|---|---|---|---|---|
| BTCUSDT | 311 | 1,496 | 0,64 | 1,66 | −3,1% |
| ETHUSDT | 318 | 1,781 | 0,91 | 2,37 | −2,7% |
| BNBUSDT | 308 | 1,635 | 0,72 | 1,86 | −2,6% |
| XRPUSDT | 274 | 1,001 | −0,02 | −0,04 | −6,1% |
| **Added (1/4 risk each)** | **1 211** | **1,489** | **1.10** | **2.85** | **−1.7%** |

Three out of four assets have PF > 1.4 and XRP has no edge. That is a real result: the rule does not
It is calibrated to BTC.

**And yet it does not gain power, which was the goal.** The aggregate t of 2.85 deals 1,211 trades
as independent. They are not. There are three measurable correlations between assets:

| Correlation between assets | Value | What does it measure |
|---|---|---|
| Of the returns of the strategy | 0.078 | It deceives: two books that do not operate on the same day are not correlated, only desynchronized |
| Conditional on both books being inside | 0.342 | Dependence when there really is simultaneous exposure |
| Of the daily returns of the asset | 0.644 | The royal dependency; is what a critic would use |

With k assets and average correlation ρ, the effective power is ≈ n/(1+(k−1)ρ). With ρ = 0.644 and k = 4,
the factor is 0.341, and the adjusted t is:

| Ajuste | t | Pasa el umbral 3,0 |
|---|---|---|
| Gross (independent assets) | 2.85 | not |
| With conditional correlation 0.342 | 2.00 | not |
| With market correlation 0.644 | **1.67** | not |

**1.67 compared to 1.66 for BTC alone.** Quadrupling the number of assets did not move the power: the
gross profit of 2.85 was the illusion of counting the same movement four times. To reach
t = 3 with this correlation it would take 21.8 years, more than the 22 that a single asset already required.

The same test on the 4h gives the same with worse PF: aggregate 1.127 with adjusted t 1.00.

**What did improve.** The aggregate PF (1,489) is more stable than any loose asset, the MDD
falls to −1.7% and the 2× cost stress remains at 1.459. The expanded universe does not show the edge,
but it makes it much more difficult to explain by a single instrument artifact.

**Consequence for the plan.** The path of power by number of assets is closed with
evidence. There are two left: raise the Sharpe per unit of risk, or accept that the available sample
It's not enough and say it. Any statement that "with more assets the edge is confirmed" is false
with these data.

---

### E22. The cost of spread is fine in calm and multiplies by ten in crises

The report stated that slippage per fill was not measured. `aggTrades` allows you to measure the spread
cash without book, with Roll estimator: with bid-ask bounce, price changes
consecutive are negatively autocorrelated and the spread recovers as
2·√(−cov(Δp_t, Δp_t−1)). Four days chosen per regime, ~1.2-6 million trades each:

| Day | Regime | Measured spread | Half spread | Times the assumption |
|---|---|---|---|---|
| 2026-06-15 | calma | 0,325 bp | 0,163 bp | ×2,3 |
| 2026-06-16 | calma | 0,181 bp | 0,090 bp | ×1,3 |
| 2024-08-05 | deshacer carry | 1,513 bp | 0,757 bp | ×10,8 |
| 2025-10-10 | liquidation | 2,609 bp | 1,304 bp | ×18.6 |

**The assumption of 0.07 bp is correct in normal regime** (the measured one is between 0.09 and 0.16, that is
say between 1.3 and 2.3 times what was assumed) **and falls short by a factor of 10 to 19 on the day that most
it matters**. The cost model applies a constant half spread and the runner's stress doubles it;
a 2× does not represent a market where the spread jumps 19×.

**Limited impact on the verdict.** For 1d, with a median stop of around 5%, a spread of
1.3 bp instead of 0.07 adds ≈0.025 R per side, 0.05 R per trade. If 5 trades out of 311 fall in days
of crisis, they are 0.25 R out of a total of 146 R: it does not move any door. The finding does not change the
verdict, it changes confidence in the cost model, which is something else.

**An error of its own, and how it was detected.** The first version of the estimator divided the imbalance
of flow for the notional and returned a spread of 808 bp — 8%, about 11,500 times the cost
modeling. It was impossible and yet it was printed. The corrected version applies the Roll estimator and
adds a level of plausibility: if the estimated spread exceeds 100 bp, the script declares the
day unreliable and does not use it. A broken estimator should fail out loud, not post a number.

---

## 10. Limits of this report (what was not verified)


- **Nothing ran live.** `fapi.binance.com` returns HTTP 451 from this environment (Binance geo-restriction), checked 2026-11-22. The data comes from the `data.binance.vision` public file, not from the trading API.
- **There is no complete L2 of the history.** The slippage performed by fill was not measured; It was modeled with tick, half spread and impact law. A calibrated OBI model requires `bookTicker`/`bookDepth`, whose coverage in the file is partial (bookDepth only daily every 30 s; bookTicker with gaps).
- **Funding carry, basis, or market making strategies were not tested**, which are where the cost of funding is income and not expense.
- **The results of the reference study are not an investment recommendation** nor an estimate of future profitability. They are a test of admission of costs and statistical power.
- **Binance rates and formulas change** (the futures page itself shows temporary promotions). They must be re-checked before each cycle.
- **The user's bot was not audited**, only the prompt.

---

## 11. Fuentes

| Source | What was used | URL |
|---|---|---|
| Bailey, Borwein, López de Prado & Zhu, *The Probability of Backtest Overfitting* (2016) | PBO, CSCV, criticism of hold-out, S=16 → 12,780 combinations | https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf |
| Bailey & López de Prado, *The Deflated Sharpe Ratio* (JPM 2014) | PSR/DSR, E[max SR], N of trials | https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf |
| Bailey, Borwein, López de Prado & Zhu, *Pseudo-Mathematics and Financial Charlatanism* (Notices AMS 61(5), 2014) | MinBTL, 2·ln N / E[max SR]² | https://www.ams.org/notices/201405/rnoti-p458.pdf |
| Harvey & Liu, *Backtesting* (JPM 2015) | Sharpe's Haircut; example SR 0.75 → 0.32 with N=200 | https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF |
| Harvey, Liu & Zhu, *…and the Cross-Section of Expected Returns* (RFS 2016) | t > 3,0 como hurdle | https://academic.oup.com/rfs/article/29/1/5/1843824 |
| Lo, *The Statistics of Sharpe Ratios* (FAJ 2002) | Annualization √k only under iid | https://www.tandfonline.com/doi/abs/10.2469/faj.v58.n4.2453 |
| Politis & Romano, *The Stationary Bootstrap* (JASA 1994) | Remuestreo con dependencia | https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870 |
| Sullivan, Timmermann & White (JF 1999) | Data snooping; ~8.000 parametrizaciones | https://onlinelibrary.wiley.com/doi/abs/10.1111/0022-1082.00163 |
| MacLean, Thorp & Ziemba, *Good and Bad Properties of the Kelly Criterion* | Kelly fraccional, overbet 2× → crecimiento 0 | https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf |
| Cont, Kukanov & Stoikov (JFEc 2014) | OFI lineal, pendiente ∝ 1/profundidad | https://academic.oup.com/jfec/article-abstract/12/1/47/816163 |
| Tóth et al. (PRX 2011) | Square root law Δ=Yσ√(Q/V) | https://arxiv.org/abs/1105.1694 |
| Shen, Urquhart & Wang (Financial Review 2022) | BTC intraday momentum: first half hour predicts last, slope 0.968, t NW 4.38, R² 1.44% | https://centaur.reading.ac.uk/100181/3/21Sep2021Bitcoin%20Intraday%20Time-Series%20Momentum.R2.pdf |
| Baltussen, Da, Lammers & Martens (JFE 2021) | Intraday momentum, last 30 min, 60+ futures 1974–2020 | https://academicweb.nd.edu/~zda/intramom.pdf |
| Liu & Tsyvinski (RFS 2021) | Time-series momentum en cripto | https://academic.oup.com/rfs/article-abstract/34/6/2689/5912024 |
| Liu, Tsyvinski & Wu (JF 2022) | Factores market/size/momentum | https://onlinelibrary.wiley.com/doi/10.1111/jofi.13119 |
| Makarov & Schoar (JFE 2020) | Arbitrage and dispersion between exchanges | https://researchonline.lse.ac.uk/id/eprint/100409/1/Cryptocurrency_Markets_JFE_final_v4.pdf |
| Scaillet, Treccani & Trevisan (JFEc 2020) | Jumps frecuentes y clusterizados; OFI los predice | https://scaillet.ch/pdfs/bitcoin.pdf |
| Zarattini, Pagani & Barbon, *Catching Crypto Trends* (SSRN 5209907, 2025) | Donchian ensemble: Sharpe 1,58, Sortino 2,03, alpha 10,8%, costes excluidos en Tabla 1 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907 |
| Knowledge-Based Systems, vol. 305 (2024) | CPCV supera a walk-forward y K-fold en PBO y DSR; WFA falla en prevenir falsos descubrimientos | https://dl.acm.org/doi/10.1016/j.knosys.2024.112477 |
| *Plateaus, Peaks, and the PBO* (2025) | Over 9,000 optimizations: plateau geometry is weak diagnostic; simple PSR is the best single diagnosis; uncalibrated fixed robustness thresholds | https://plateau.marketmaker.cc/paper.pdf |
| Bailey & López de Prado, *The Deflated Sharpe Ratio* | DSR corrects for selection under multiple tests and non-normality; PSR base | https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf |
| Bailey, Borwein, López de Prado & Zhu, *The Probability of Backtest Overfitting* | Formal definition of PBO and CSCV | https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf |
| Schmeling, Schrimpf & Todorov, *Crypto Carry* (BIS WP 1087) | Perpetual carry: high returns with very negative skew; basis of long spot/short perp trade | https://www.bis.org/publications/working-paper-1087-crypto-carry.pdf |
| *Cryptocurrency as an Investable Asset Class* (arXiv 2510.14435, 2026) | Crypto carry compressed strongly since 2024 | https://arxiv.org/abs/2510.14435 |
| *Cryptocurrency momentum has (not) its moments* (FMPM, 2025) | Crypto momentum suffers severe crashes; a single asset can make you insignificant; volatility scaling mitigates it | https://link.springer.com/article/10.1007/s11408-025-00474-9 |
| *Cryptocurrency market risk-managed momentum* (Finance Research Letters, vol. 85, 2025) | Barroso–Santa-Clara in crypto: Sharpe 1.12 → 1.42, improvement due to return and not only due to risk | https://ideas.repec.org/a/eee/finlet/v85y2025ipas1544612325011377.html |
| Grobys, *Cryptocurrency Momentum: Is It an Illusion?* (IJFE, 2026) | Questions the robustness of crypto momentum due to tail dependence | https://onlinelibrary.wiley.com/doi/10.1002/ijfe.70036 |
| Huang, Sangiorgi & Urquhart, *Cryptocurrency Volume-Weighted TSMOM* (SSRN 4825389, 2024) | Volume-weighted TSMOM: 0.94%/day, Sharpe 2.17 (no explicit costs) | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4825389 |
| Freqtrade docs | `lookahead-analysis`, `recursive-analysis`, advertencia de falsos negativos | https://www.freqtrade.io/en/stable/lookahead-analysis/ |
| Binance — futuros fees | Maker 0,0200% / Taker 0,0500% regular; BNB 10% | https://www.binance.com/en/fee/futureFee |
| Binance — spot fees | 0,1000% / 0,1000%; 0,0750% con BNB | https://www.binance.com/en/support/faq/fee-structure-on-binance-115000429332 |
| Binance — funding | Formula updated 2025-09-18; 0.01% for 8h; cap ±0.30% BTCUSDT | https://www.binance.com/en/support/faq/introduction-to-binance-futures-funding-rates-360033525031 |
| Binance — trading rules USDⓈ-M | Tick ​​0.10; min. 0.001 BTC; price protection 3%; liquidation clearance fee 1.25%; min. notional 50 USDT | https://www.binance.com/en/futures/trading-parameters/perpetual |
| Binance Data Collection | Datasets y cobertura (klines, aggTrades, bookDepth, bookTicker, fundingRate, metrics) | https://data.binance.vision/ |
| Binance Developer Docs | Base `fapi.binance.com`; testnet `demo-fapi.binance.com` | https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/general-info |
| CoinDesk / Reuters (2025-10) | Liquidaciones >19 B USD el 2025-10-10 | https://www.coindesk.com/research/market-spotlight-the-19-billion-liquidation-that-shook-crypto |

**Data and reproducibility:** `research/load_data.py` (download + integrity), `research/study_costs.py` (5m, costs, PBO/DSR), `research/funding_study.py` (4h/1d, actual funding, WFA), results in `research/cache/*.json`. Fixed seed (7) for power simulations.
