---
name: trading-validation-pipeline
description: "Walk through the ezur validation ladder: dataset, gated backtest, walk-forward, sealed holdout, double cost, promotion and dry-run. Includes the configuration hash gate and the bridge to the strategy AI engine. Use it to decide if a strategy is useful, prepare promotion evidence, interpret a verdict or review a backtest protocol."
version: 1.1.0
---

# Validation and promotion

## When to use it

Before saying that a strategy "works"; before going up size or going to dry-run;
when `RECHAZADA`/`INCONCLUSO`/`APROBADA` must be interpreted; when the
Evidence JSON for promotion gate.

To write the plugin, use `trading-strategy-plugin`. To operate, `trading-bot-ops`.
For the AI ​​research engine (spec, deterministic runner, PBO/DSR/WFA), use
`trading-ai-strategy-engine`; Their numbers and doors are not those of the bot.

## La escalera

```text
dataset validado → backtest con puertas → walk-forward (W1-W6) → holdout (una vez)
→ coste x2 + determinismo → promoción → dry-run 30d → LIVE
```

No step is skipped. No threshold is adjusted after viewing results. The holdout
It is sealed before looking at it and is not opened again.

## 0. Dataset

```powershell
python -m server.datasets list
python -m server.datasets pull --profile profiles/okx --bars 5000
python -m server.datasets resample --input data/dataset_1m.csv --output data/dataset_1h.csv --rule 1H
```

The valid CSV is `ts,symbol,o,h,l,c,v`, ordered and aligned. A synthetic dataset
It is used to test the pipeline, not to validate profitability. Save the SHA-256:
evidencia y el holdout lo referencian.

## 1. Backtest with doors

```powershell
python -m server.backtest --dataset data/dataset_1h.csv --config profiles/okx/config.json `
  --strategy my_strategy --params '{"period": 20}' --gates --split 2025-01-01 `
  --years --json --out reports/backtest/my_strategy-gates.json
```

`--split` marks the in-sample/out-of-sample cut. `--gates` evaluates G4-G13 and leaves the
detail per door in the JSON. `--years` shows losing years that a total hides.

Read the verdict and, above all, the **non-measurable** doors: a `INCONCLUSO` is not a
aprobado. `tests/test_gates_contract.py` fija que los umbrales de `config/gates.json`
and the model do not separate.

## 2. Walk-forward

```powershell
python -m server.walkforward --strategy my_strategy --grid "period=10,20,40" `
  --windows 3 --days 20 --out reports/backtest/walkforward-my_strategy.json
```

Returns one row per join with average expectation, worst window, and consistency.
**Does not choose winner**: ordering by expectation and taking the first is how
overfits. The table is used to discard, not to crown.

## 3. Holdout: se sella una vez

```python
from server.confirmatory import seal_holdout, verify_seal, HoldoutAlreadySealed

seal_holdout(
    "docs/protocolo_backtest.lock.json",
    dataset_path="data/holdout.csv",
    config=settings.model_dump(mode="json"),
    strategy={"id": "my_strategy", "version": "0.1.0"},
    protocol="PROTOCOLO_BACKTEST v1",
)
```

The lock saves dataset, configuration and strategy hashes. `verify_seal` detects
later changes and also manual editing of the lock. A second `seal_holdout`
launches `HoldoutAlreadySealed`: there is no “second pass” without a recorded incident.

## 4. Coste duplicado y determinismo

```powershell
python -m server.simulation --days 60 --bars 390 --strategy my_strategy `
  --out reports/backtest/sim-60d.json
```

The simulation re-runs by default to measure G8 (commission and slippage x2) and G2
(same fingerprint). `--no-stress` turns it off: Don't use it for promotion.
`server/stress.py` does the re-execution; `server/integrity.py` validates the dataset and its
hash.

## 5. Promotion

```powershell
python -m server.promotion --config profiles/okx/config.json `
  --evidence reports/backtest/my_strategy-oos.json `
  --stress reports/backtest/my_strategy-2x.json `
  --cycle reports/backtest/my_strategy-cycle.json `
  --strategy my_strategy@0.1.0 --json
```

| Criterio | Umbral |
|---|---|
| Evidence of the strategy | `id@version` matches |
| PF fuera de muestra | > 1,0 |
| Operaciones OOS | >= 100 |
| Average cost per operation | < 0.25 R, recalculated with the commission and `tick_value` of the profile |
| PF con coste duplicado | > 1,0 |
| PBO del ciclo | <= 0,2 |
| Configuration Hash | Evidence `config_hash` == `config_fingerprint(settings)` (16 hex) |

`--config` is mandatory: the cost is measured with the profile that will operate. A
Evidence that does not declare its execution model does not pass. Additionally, `config_hash` must
match the effective fingerprint of the profile; one piece of evidence measured against another
configuration does not promote even if your PF is good. The command exits with 1 if not
is promoted; use it in CI or in a script, don't ignore it.

En el perfil:

```json
"promotion": {
  "required": true,
  "mode": "block",
  "evidence": "data/research/promotion/...json",
  "stress_evidence": "data/research/promotion/...-2x.json",
  "cycle": "data/research/promotion/...-cycle.json"
}
```

`mode: "block"` does not start without promotion; `"reduce"` starts with the risk for
operation multiplied by `size_factor`. It's a profile decision, not a code decision.

## 6. Veredictos

| Situation | Verdict | What to do |
|---|---|---|
| Some hard door fails | `RECHAZADA` | not promote; document the failure |
| Nothing fails but there are doors that cannot be measured | `INCONCLUSO` | measure what is missing; is not approved |
| All measures pass and the holdout passes | `APROBADA` | enable dry-run, **no** LIVE |

LIVE also requires implemented adapter, `live_enabled` and explicit confirmation.

## 7. Dry-run

Minimum 30 calendar days with real data and simulated fills. It is compared against
backtest: slippage ≤10%, PF ≤10% deviation, zero unjustified lost signals,
cero divergencias snapshot/estado, uptime ≥99% en horario operativo.

## Registration and honesty

Each run writes a line to `reports/experiments.jsonl` with dataset hashes and
setup, strategy and verdict. Without that line there is an anecdote, not evidence.

```powershell
python -m server.experiments --verify
python -m server.funnel
```

`--verify` checks the hash chain; If it breaks, don't promote anything until
explain it. `funnel` shows what entered and what survived.

Prohibited: optimize against holdout, repeat holdout, invent metrics,
present a synthetic simulation as validation, or hit thresholds after seeing
results. The protocol (`docs/PROTOCOLO_BACKTEST.md`) remains in draft until
ADRs are closed; do not present it as frozen.

## Estado actual del repo

The included strategies (`reference`, `donchian`, `fade`, `trend`) are marked
as not validated. Do not claim that anyone has edge without passing this ladder and showing
el veredicto real.