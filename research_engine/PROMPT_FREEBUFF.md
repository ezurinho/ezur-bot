# CONTINUED — AI Engine for BTC Strategies

Paste this document as the first message of the new chat. It is written so that you do not have to
rebuild nothing - status, numbers and cheats are already verified.

## 1. What this project is (and what it is not)

Quant research engine for **BTCUSDT perpetual (Binance USDⓈ-M)**: executable specs,
Deterministic runner, auditable logging in SQLite and a local UI. It was born from auditing the prompt
"Elite Quant V3" and ended up being a pipeline with 12 approval gates.

**It is not a bot that sends orders.** There are no exchange keys, there is no live execution, there is no
connection to the trading API. It is a testbed of cost and statistical power. If in any
moment real execution is needed, that is a separate project and is explicitly decided.

## 2. Where is it

| What | Where |
|---|---|
| Code (original copy of DeepAI Code) | `C:\Users\Administrator\.deepai-code\scratch\2026-11-22-motor-ia-para-estrategias-btc-a2100b36` |
| Repo privado | `github.com/ezurinho/motor-ia-estrategias-btc` |
| Previous design documents | `C:\Users\Administrator\Downloads\bot\` (`BOT_TRADING_PROMPT_BASE.md`, `ARQUITECTURA.md`, prompt V3) |

## 3. Verified status — cite it, don't re-fer it

- **24 runs**: 21 rebuildable + 3 with documented defective registration.
- **Verdict: 0 APPROVED · 7 INCONCLUSIVE · 13 REJECTED.** The negative result *is* the result.
- **Gate**: `python runner/verify_all.py` → **5 out of 5** (syntax, tests, 19/19 runs reproduce the digit, 36 gates evaluated, cycle consistent with its `data_hash`).
- **Datos**: 718.848 barras de 5m, 2020-01-01 → 2026-10-31, **0 gaps, 0 duplicados**, `data_hash 80d6a6014eb92b23`.
- **Multi-asset**: BTC, ETH, BNB, XRP, SOL; common window 2020-02-10 → 2026-10-31 (6.72 years), 0 gaps.

Numbers that cannot be contradicted without a new artifact:

| Dato | Valor |
|---|---|
| 1d Donchian 40 | PF neto 1,683 · 58 trades · t 1,60 |
| MinBTL vs history | 14.6 years needed vs 6.8 available |
| PBO del ciclo | 0,238 (umbral ≤ 0,20 → falla) |
| DSR del ciclo | 0,792 (umbral ≥ 0,95 → falla) |
| WFA | 6 trades por fold (umbral ≥ 30 → falla) |
| 5m EMA 12/48 | PF neto 0,490, MDD −100% |
| Contra buy & hold | 0 de 19 baten · alpha 1d D40 = −72,8% |
| Coste en 5m | 0,18–0,36 R por trade; expectativa bruta ≈ 0 |

**Open discrepancy**: the gate reports 66 tests, `PLAN_MEJORA.md` says 77. It must be resolved
before quoting either number.

## 4. Entorno: esto te va a morder

- Default Python: **3.14.6**. And **there is no numpy or pandas in 3.14, 3.12 or 3.11**. The scripts
  of `research/` do not boot without resetting the environment:
  ```
  python -m venv .venv
  .venv\Scripts\activate
  pip install numpy pandas
  ```
  Versiones probadas: numpy 2.5.5, pandas 3.1.1, Python 3.14. Semilla 7 en las simulaciones.
- `runner/` is **not** stdlib: `runner/test_runner.py` imports pandas on line 19, so the tests do not run without dependencies either. Only `app/server.py` is ​​pure stdlib. On this machine there is a `.venv` already created with numpy 2.5.5 and pandas 3.1.1.
- `fapi.binance.com` returns **HTTP 451** from this environment: no live data. Everything comes from
  `data.binance.vision` and `research/cache/` caches.
- `research/cache/` is 602 MB and is ignored in git (`*.pkl`, `*.parquet`). Yes they are versioned
  the results JSON, `multi_manifest.json`, `registry_seed.json` and `chart_data.json`.

## 5. Documents they send (in this order)

1. **`PROMPT_V4.md`** — the law: `strategy_spec` contract, execution model, 12 doors,
   prohibitions (§10) and self-additory checklist (§12).
2. **`INFORME_AUDITORIA.md`** (1,028 lines) — evidence E1–E21, verdict table and annex
   mathematical. Every figure cited comes from here or from an artifact.
3. **`PLAN_MEJORA.md`** — phases 1–6, with status and result of each one. **Partial Phase 6.**
4. **`README.md`** — mapa de archivos, comandos, API y hashes.

## 6. Reglas de hierro (heredadas, no negociables)

- **The AI ​​does not produce numbers**: the runner produces them and the AI ​​quotes them with a route
  (`result.json#/metrics/oos/...`).
- **Spec-first**: first the spec validated against `runner/strategy_spec.schema.json`, then the
  execution. Never the other way around.
- **No `APPROVED` without the 12 doors.** If PBO, DSR, MinBTL or WFA are missing, the verdict is
  `INCONCLUSIVE` y se listan en `missing_artifacts`. No se inventa la cifra.
- **Change an engine rule = version bump.** Add a new rule too.
- **Thresholds are not raised or doors relaxed** for something to pass. The method is not chosen
  validation that gives the favorable number.
- **No se declara rentabilidad futura.**
- Antes de citar cualquier cifra: `python runner/verify_all.py --quick`.
- All in Spanish, direct, without filler.

## 7. Known traps — don't repeat them

- **E15**: The register declared `atr_k = 2.0` and the engine executed **1.5 × ATR(14)**. The metrics
  are correct; the metadata was what lied. The verifier exposes `atr_k_executed`.
- **E18**: the segmentation by regimes used `>= q1` instead of `>= q2` and took two thirds of
  la muestra.
- **PBO = 0.000 with the 19 runs is an artifact**, not robustness: nine configurations lose in
  all blocks. It lives in `runner/validation/sensitivity/`, outside the glob that the runner consumes.
- **`verifyCard` did `r.diffs.join(...)`** and threw the entire Runner view with 23 runs.
  Fixed with `(r.diffs || [])` and `omite` status for `ok === null`.
- **In 5m the cost is the strategy**: gross expectation ≈ 0, net −0.10 to −0.52 R. Don't look for edge
  there without a new cost model.
- **More assets do not buy power** (E21): aggregate t 2.85 → 1.67 when discounting correlation 0.644.
- **The assumed spread is correct in calm and 19× short in crisis** (up to 1.30 bp on 10-10-2025).

## 8. What is pending

**Phase 6 (close):**
1. Comparison of v1.0.0 → v1.4.0 variants in the UI.
2. Strategy curve against buy & hold in the UI.

**Inmediato:**
3. Replenish venv with numpy and pandas.
4. Run the complete gate and paste the real output.
5. Resolver la discrepancia 66 vs 77 tests.

**Then:** propose Phase 7, but **first the hypothesis and the falsification criterion**, and only with
explicit approval. The plan prohibits opening fronts to “improve numbers.”

## 9. How to work with me

- Before touching code: what you change, in what file and **which command verifies it**.
- After: Paste the actual output of the command, not a summary.
- If the gate is red, it is not done.
- Small commits and in Spanish. The repo is **private**: it is not published, it is not released, it is not
  hace push a otro remoto.
- If a decision changes the verdict of a strategy, stop and ask me.

## 10. Primer paso que te pido

1. Abre el repo y lee `PROMPT_V4.md` §0, §6 y §10.
2. Use the `.venv` of the project (numpy 2.5.5, pandas 3.1.1); if it is missing, create it and install.
3. Corre `python runner/verify_all.py` **completo** y pega la salida.
4. Tell me the actual status before proposing a single line of code.
