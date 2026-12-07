# Review 2025: 15m profile, five variants and comparison

> 2026-11-26. Scope: `profiles/okx/config.json` profile (reference v0.1.0, 15m, fast 7/21, stop 10 ATR, rr 1.0) and `data/specs15m` universe (fast 4/5/7/10/14). Single source: **Binance Spot BTCUSDT 1m**, added to 15m for the profile and 5m for the cycle. Paper only; The operating profile and `config/gates.json` were not touched.

## TL;DR

- **Identified source:** `data/BTC_15m_2025.csv` is **Binance Spot**; `data/btc_5m.pkl` is **Binance USDⓈ-M Futures perpetual** (`BTCUSDT_PERP`). They are not the same series or the same market.
- **Alignment 2025:** 35,040 common 15m sails, without shortages; closure correlation **0.999999357**. Futures are trading a median of **−4.43 bps** vs. spot (absolute p95 **5.94 bps**, high **138.61 bps** at high). Futures volume is **8.00×** spot (p05 3.94×, p95 14.25×); there is no constant factor.
- **Single source:** `data/btc_5m_spot.pkl` was built from `BTC_1m_binance.csv`; Its 15m grid matches the CSV of the profile with differences OHLC **0** and volume **1.8e-12**. The profile uses the 15m spot grid and the cycle uses the 5m spot grid.
- **2025 direct profile (spot):** 132 operations, PF **1.030**, hope **+0.028 R** (IC80 −0.086), P&L **+107.61** over 25,000 (+0.43%), DD **947.26** (3.79%), cost 0.036 R. **REJECTED** by G5, G6, G9/G10 and G11.
- **Cost ×2:** PF **0.939**, hope **−0.008 R**, P&L **−202.96**. The result does not pay double the cost.
- **2025 cycle of the five variants (5m spot):** 169 days, PBO **0.9762**, DSR **0.0609**, WFA 93 OOS / PF operations **0.6603**, CPCV with **91.11%** of negative OOS paths. The five variants remain with PF < 1; the selected one is `fast5` (PF 0.775).
- **Profile and cycle are not the same strategy:** the profile uses the `reference` plugin (SMA crossover, no time stop); The specs use `ema_state` with a time stop of 240 bars. They share the name `fast7`, not the implementation. The difference 132/PF 1.030 vs. 135/PF 0.774 **is not data**.
- **YEDBot:** other market (MNQ/NQ/ES 1m), 38 trades, PF 1.133, hope +0.131 R, DD 7.14%; 9 of its 14 doors fail. It has sealed holdout and forward ledger; ezur has trial ledger/PBO/DSR/CPCV, but no sealed holdout. **Cannot be sorted by PF**; none are promotable.
- **Note:** engineering **8.4/10**; readiness live **2.5/10**; proven edge **2.5/10**; product/competition **6.4/10**. Do not promote; continue in paper and `live_enabled=false`.

## 1. Source and reconciliation

### 1.1 What is each file

| Artifact | Market | Evidence | Coverage |
|---|---|---|---|
| `data/BTC_15m_2025.csv` | **Binance Spot BTCUSDT** | It is exactly the 15m resampling of `data/BTC_1m_binance.csv` and an exact subset of `data/BTC_15m_binance.csv`. The CSV does not have location in a column; identification is by exact equality, not by embedded metadata. | 64,224 sails 15m, 2025-01-01 → 2026-10-31 |
| `data/btc_5m.pkl` | **Binance USDⓈ-M Futures perpetual** (`BTCUSDT_PERP`) | `data/btc_5m.freeze.json`: `data.binance.vision futures/um 5m BTCUSDT`; hash `83f7e6b8858e9064…`. | 725.760 velas 5m, 2020-01-01 → 2026-11-24 |
| `data/BTC_1m_2025.csv` / `data/BTC_1m_binance.csv` | Binance Spot BTCUSDT 1m | They coincide in the 963,360 rows compared; They feed the single source. | 2025 / historical spot |
| `data/btc_5m_spot.pkl` | Binance Spot BTCUSDT 5m | Derivado de `BTC_1m_binance.csv`; manifiesto `data/btc_5m_spot.freeze.json`; hash `0d552776…`. | 718.386 velas 5m, 2020-01-01 → 2026-10-31; 105.120 en 2025 |
| `data/BTC_5m_spot.csv` | Binance Spot BTCUSDT 5m | Readable copy of the pickle above. | Just like pickle |

`BTC_15m_2025_20261124.csv` and `recent_15m.csv` were not used for test 2025: they extend or trim the same CSV spot and do not provide a different source.

The 5m spot retains the internal alias `BTCUSDT_PERP` because all five specs declare it. **The alias does not convert the data into futures**: prices and volume are spot and remain that way in the manifest and in the cycle artifact.

### 1.2 Alignment 2025 spot vs futures

The 35,040 15m sails from 2025 were compared, with no shortages in either series:

| Field | Median base (futures/spot − 1) | p95 absolute | Absolute maximum |
|---|---:|---:|---:|
| open | −4,4328 pb | 5,9398 pb | 69,2516 pb |
| high | −3,9354 pb | 5,5885 pb | 138,6120 pb |
| low | −4,9142 pb | 6,6765 pb | 108,4146 pb |
| close | −4,4319 pb | 5,9395 pb | 69,2516 pb |

The closing correlation is **0.9999993570360303**, but the basis is negative and persistent: futures are trading below spot. In 15m, 4 bp already change fills, stops and P&L; the 138 bp high at high is enough to invalidate a trade comparison.

The volume is not comparable: the futures/spot ratio has median **8.0035**, p05 **3.9435** and p95 **14.2535**. There is no constant factor that allows one to be “converted” into another. The first candle of 2025 illustrates this: 93,576 / 175.86 on the CSV spot versus 93,548.8 / 988.15 on the futures pickle.

**Decision:** use **Binance Spot 1m** as sole source. The profile consumes its grid 15m; the cycle consumes a 5m derived from the same source. The futures pickle remains as a reconciliation reference, is not overwritten and is not used for the 2025 conclusion.

### 1.3 Grid verification

The 5m spot has 105,120 sails in 2025 and its aggregation to 15m produces 35,040 sails. Against `BTC_15m_2025.csv`:

| Field | Absolute maximum difference | Exact Candles |
|---|---:|---:|
| open | 0,0 | 35.040 / 35.040 |
| high | 0,0 | 35.040 / 35.040 |
| low | 0,0 | 35.040 / 35.040 |
| close | 0,0 | 35.040 / 35.040 |
| volume | 1,8189894035458565e-12 | 35.040 / 35.040 |

The grid is exact for numerical purposes. Any differences between the profile and the cycle cannot be attributed to the source or resampling.

## 2. Perfil 2025 sobre spot

Comando: `python -m server.backtest --dataset data/BTC_15m_2025.csv --config profiles/okx/config.json --from 2025-01-01 --to 2026-01-01 --gates --out data/research/promotion/profile-15m-2025-spot-gates.json`.

| Corrida | Ops | Acierto | PF | Esperanza (IC80) | P&L neto | DD | Coste |
|---|---:|---:|---:|---:|---:|---:|---:|
| Perfil 15m spot, 2025 | 132 | 52,3 % | **1,030** | **+0,028 R** (−0,086) | **+107,61** | **947,26** | 0,036 R |
| Perfil, coste ×2 | 132 | 52,3 % | 0,939 | −0,008 R (−0,121) | −202,96 | 1.035,46 | 0,071 R |
| Perfil, sin tope de stop | 82 | 52,4 % | 1,018 | +0,013 R (−0,130) | +42,49 | 604,07 | 0,030 R |
| BTC buy-and-hold 2025 | — | — | — | — | −6,3 % | −32,02 % | — |

The CSV was already spot; that is why the figures are identical to those of `profile-15m-2025.json` and `profile-15m-2025-cost2x.json`. The name change to `...spot-gates.json` and `...spot-cost2x.json` documents provenance, not a new result.

The profile ends 2025 with an open position (long 21 units, entry 88,905.01, stop 86,061.67, target 91,942.21, open 2025-12-22 05:00 UTC). The metrics do not include it (`marked_to_market=false`); the effect is small, but must be declared.

The distribution is a 1:1 bet: 63 losses near −1 R, 42 wins near +0.5/1 R, and 27 near +1/2 R. With 132 trades, the IC80 of hope crosses zero. The P&L without the five best trades is **−278.11**; The five best contribute 10.5% of the gross. The sample does not show edge.

### 2.1 Puertas

`--gates` devuelve **RECHAZADA**:

- **G5:** PF 1.030 and expectation +0.028 R, below the threshold.
- **G6:** DD 3.79% and streak of 6 losses.
- **G9/G10:** P&L sin top-5 −278,11; top-5 10,5 %.
- **G11:** IC80 inferior −0,0857 R.

The **cost ×2** turns the PF into 0.939 and the P&L into −202.96: the margin is finer than the cost. **Without stop limit** does not improve; The stop blocks 147 signals, but when it is removed the result drops to PF 1,018 and 82 operations. The stop is not the cause of the bad result nor does it hide an edge.

The entire CSV period (2025-01 → 2026-10) gives 231 operations, PF 1.095, expectation +0.052 R (IC80 −0.033), P&L +593.40. The breakdown shows that **2025 contributes +107.61 (PF 1,030)** and **2026 contributes +485.79 (PF 1,182)**: the positive is concentrated in 2026, which is already part of the selection period. 2025 is the weak year, not a clean out-of-sample.

## 3. Ciclo 2025 de las cinco variantes

`CYCLE-BOT-15M-2025-SPOT` uses `data/btc_5m_spot.pkl` (5m spot), profile limits and 169 days of matrix. The loop runs all five `data/specs15m` specs with `--all-specs`.

| Variante | Ops | PF | Esperanza |
|---|---:|---:|---:|
| fast10 | 129 | 0,7655 | −0,1162 R |
| fast14 | 131 | 0,7604 | −0,1429 R |
| fast4 | 135 | 0,7365 | −0,1123 R |
| fast5 | 132 | **0,7753** | **−0,0918 R** |
| fast7 | 135 | 0,7745 | −0,1099 R |

The selected configuration is **`fast5`** (best PF in the universe, still a loser). There is no ×2 stress in this cycle: it was executed with `--stress-multiplier 1`, so `stress` becomes `null`; It should not be cited as if it had been done.

| Diagnosis | Result |
|---|---|
| PBO | **0.9762** (CSCV, 10 blocks of 16 days, 252 partitions) |
| DSR | **0,0609** (Sharpe diario −0,109; Sharpe anual −2,0826; 169 observaciones) |
| WFA | 5 folds, **93 OOS trades**, added PF **0.6603**, `fast14` chosen in all 5 folds |
| CPCV | 45 paths, **91,11 %** con Sharpe OOS negativo; Sharpe medio −0,2017; rank medio 33,78 % |
| PSR | 0.0783; `minBTL` null because the Sharpe is not positive |

PBO and DSR are properties of this universe of five variants, not of an isolated configuration. The WFA re-picks each fold and measures the selection procedure, not the winner of the cycle. The CPCV is the most conclusive reading: **nine out of ten OOS paths are negative**.

### 3.1 Why `fast7` does not match the profile

The profile uses the `reference` plugin: entry via **cross** of SMA 7/21, stop 10 ATR, target 1R and **no time stop**. The specs use the `ema_state` rule: entry after a change of state EMA 7/21, stop 10 ATR, target 1R and **time stop of 240 bars**. They share fast period 7 and the variant name, but not the entry or exit.

That's why `fast7` makes 135 operations in the cycle and 132 in the profile, with PF 0.774 versus 1.030. The 5m→15m grid is exact; the difference is **strategy implementation**, not source. The correct comparison is: the profile measures the `reference` plugin; the cycle measures five `ema_state` neighborhoods. They are not two runs of the same strategy.

This also corrects the previous reading of the review: saying that `fast7` was “the same” on both devices was incorrect. What they share is the name and the period, not the logic.

## 4. YEDBot: process comparison

YEDBot was analyzed from clone `https://github.com/yescobard76/YEDBot`, commit `fadf2ae` (2026-11-23). It is not a direct competitor: it operates another market, another schedule and another sample.

| Dimension | ezur 2025 | YEDBot |
|---|---|---|
| Market and data | BTCUSDT **spot** 15m (Binance) | MNQ/NQ/ES **1m** (Databento GLBX.MDP3) |
| Estrategia | `reference`: cruce SMA 7/21, stop 10 ATR, rr 1 | ORB + SMT 1m |
| Muestra | 132 ops, ventana 2025 | 38 ops, 362 sesiones 2025-01-10 → 2026-06-30 |
| PF | 1,0303 | 1,1328 |
| Esperanza | +0,0279 R | +0,1311 R |
| Neto | +107,61 | +661,44 |
| DD | 947,26 (3,79 %) | 1.967,82 (7,14 %) |
| Peor racha | 6 | 10 |
| Puertas | Falla G5, G6, G9/G10, G11 | Falla G4, G5, G6, G7, G8, G9, G10, G11, G12 (9 de 14) |
| Holdout | There is no sealed holdout; 2025 has already seen selection | Sealed 2026-07-01 → 2026-10-30 |
| Forward | 0 operaciones | 0 sesiones |
| Live | Paper, `live_enabled=false` | Paper, live bloqueado |

**Lectura:**

- YEDBot has better PF and hope in its sample, but with **38 operations** and a different market. It cannot be concluded that it is better by looking only at the PF; Nor does ezur be better for having more operations or less DD.
- They both fail their doors. YEDBot crashes **9 of 14**; ezur fails **5** (G5, G6, G9/G10, G11). YEDBot's high PF does not compensate for the short sample or nine gates.
- YEDBot has a **process** advantage: sealed holdout and chained forward ledger. Ezur has **chained trial ledger, PBO, DSR, WFA and CPCV**, but its 2025 is not a clean OOS and has no new holdout. They are different strengths; there is no single methodological winner.
- The honest comparison is one of **discipline**: both are paper, both block live and both reject promotion. The PF difference is market/sample, not evidence of edge.

## 5. Otras referencias

| Referencia | 2025 | Lectura |
|---|---|---|
| BTC buy-and-hold | −6.3% (open→close), DD −32.0% | The profile beats in return and DD, but with 132 ops and zero hope. |
| Perfil 15m | +0,43 % sobre 25k, PF 1,030, DD 3,79 % | Defensivo, no significativo; coste ×2 lo tumba. |
| 4H trend n20 (`CYCLE-2025`) | 25 ops, PF 1.428, hope +0.448 R; PBO 0.1667, DSR 0.0371, WFA 15 OOS | Best PF, lowercase sample; It is not promotable. |
| 1D trend n20 | 2 ops, PF 0,0 | No evaluable. |
| 5M EMA | 222 ops, PF 0,538, esperanza −0,577 R | Pierde; el coste domina. |
| Donchian 240 1H (2020-2026) | 2025 −207; PF global 1,034 | Positivo de ruido, sin potencia. |
| Zarattini, Pagani & Barbon (2025) | BTC ensemble: CAGR ~30%, Sharpe ~1.56, DD ~19% (2015-2025); top-20: CAGR 18%, DD 11%, alpha 10.8% | Another horizon/universe (daily, 9 models, target volume 25%, multi-asset); not comparable, but the bar of evidence is much higher. |

Platforms (from `docs/INVESTIGACION_COMPETENCIA.md`): NautilusTrader 8.6; QuantConnect LEAN 8.2; Jesse 7.3; Freqtrade 7.1; this repo 6.4. The own advantage is validation discipline and data honesty; the weakness is live execution and data. 2025 does not change that profile.

## 6. Qualification

| Dimension | Note | Justification |
|---|---:|---|
| Engineering and engine | **8.4/10** | Deterministic engine, gates, DSR/PBO, trial ledger, audit and paper-only. |
| Readiness live | **2.5/10** | No broker, no execution reconciliation, no adapter; It is not a bot for real money. |
| Proven Edge | **2.5/10** | 2025: PF 1,030, IC80 crosses zero; cycle 2025 PBO 0.976, WFA PF 0.660, CPCV 91% negative; negative ×2 cost. The source is already reconciled and does not rescue the edge. |
| Product/competition | **6.4/10** | Better than Backtrader/VectorBT in validation; far from Nautilus/LEAN in execution and data. |

**Verdict:** Serious lab, unproven strategy. 2025 is positive against BTC and the risk control works (DD 3.79% vs 32.02%), but there is no statistical evidence of edge and the cycle of the five variants is clearly a loser. **Do not promote; keep paper and `live_enabled=false`.**

## 7. What to improve, in order

1. **Single source: fact.** Profile and cycle use spot; the 15m grid matches the CSV and the 5m is documented. Maintain the alignment check on each regeneration and record the provenance on the artifacts.
2. **Do not promote and do not relax doors.** 2025 does not pass G5/G6/G9/G10/G11; the ×2 cost knocks it down. The answer is not another parameter sweep.
3. **Treat 2025 as regression, not OOS.** The profile already saw 2025/2026 in selection; For a real OOS you need a new and frozen holdout, like the one from YEDBot.
4. **Align profile and specs before comparing variants.** `reference` and `ema_state` are not the same strategy. If you want to compare the profile with the five variants, execute the same rule and the same time stop on both sides; If not, declare that they are different hypotheses.
5. **Trial ledger and independent validator.** The chained ledger already exists and rebuilds PBO/DSR; An external validator with hand-calculated fixtures and ledger mutation control is missing.
6. **Add benchmark and cost ×2 to the report.** BTC buy-and-hold, DD and duplicate cost must be in the same table as the profile, not in separate documents.
7. **If you continue investigating, change hypotheses:** funding, base, order flow or multi-asset portfolio; not another grid of stockings/channels 15m. `docs/MEDICIONES.md` himself already concludes that the cost and lack of signal are the limit.

## 8. Reproducibilidad

```bash
#1. Reconcile and build the single source spot
python scripts/reconcile_btc_sources.py

# 2. Perfil 2025 con puertas
python -m server.backtest --dataset data/BTC_15m_2025.csv \
  --config profiles/okx/config.json \
  --from 2025-01-01 --to 2026-01-01 --gates \
  --out data/research/promotion/profile-15m-2025-spot-gates.json

# 3. Perfil con coste ×2
python -m server.backtest --dataset data/BTC_15m_2025.csv \
  --config profiles/okx/config.json \
  --from 2025-01-01 --to 2026-01-01 \
  --commission-per-unit 0.098 \
  --out data/research/promotion/profile-15m-2025-spot-cost2x.json

# 4. Ciclo 2025 de las cinco variantes sobre 5m spot
python -m server.selection --cycle CYCLE-BOT-15M-2025-SPOT \
  --dataset data/btc_5m_spot.pkl \
  --spec-dir data/specs15m --all-specs \
  --config profiles/okx/config.json \
  --from 2025-01-01 --to 2026-01-01 \
  --stress-multiplier 1

# 5. Reconstruir PBO/DSR desde el ledger
python -m server.trial_ledger \
  --ledger data/validation/CYCLE-BOT-15M-2025-SPOT.trials.jsonl \
  --artifact data/validation/CYCLE-BOT-15M-2025-SPOT.json
```

Artefactos:

- `data/research/reconciliation/btc_sources_2025.json`: origin, alignment and decision.
- `data/btc_5m_spot.pkl` / `data/BTC_5m_spot.csv`: fuente 5m spot.
- `data/btc_5m_spot.freeze.json`: manifiesto de la fuente 5m spot.
- `data/research/promotion/profile-15m-2025-spot-gates.json`: perfil 2025 y puertas.
- `data/research/promotion/profile-15m-2025-spot-cost2x.json`: coste ×2.
- `data/validation/CYCLE-BOT-15M-2025-SPOT.json`: ciclo spot.
- `data/validation/CYCLE-BOT-15M-2025-SPOT.trials.jsonl`: ledger de los cinco trials.

Identifiers: CSV spot `93cd84382cd1c57e…`; futures pickle `83f7e6b8858e9064…`; 5m spot `0d552776199ae850a632c2515a4b5d6b5b4ffae188589003fc85378f0e960071`; config `6a599496fbf3a324`. Rebuilding the ledger returns `matches: true` with PBO 0.9762, DSR 0.0609 and `fast5`.

`data/*` is ignored by Git: artifacts are regenerated with the above commands; They are not committed.
