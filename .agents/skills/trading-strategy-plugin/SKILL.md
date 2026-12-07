---
name: trading-strategy-plugin
description: "Write, register, and test a strategy plugin for ezur without touching the engine, snapshot, or React. Includes the AI ​​border and strategy bar framework. Use it when you need to add a new strategy, change its logic or parameters, emit phases/metrics/zones/markers, or check that a plugin complies with the BaseStrategy contract."
version: 1.1.0
---

# Write a strategy plugin

## When to use it

Add `server/strategy/<nombre>.py`, change `evaluate()`, add parameters, output
new signals or metrics, or review an existing plugin. If the change touches the
snapshot or React, also read the `trading-bot-ops` skill.

If the strategy is born from an AI spec, the plugin remains deterministic: the LLM
It does not enter `evaluate` or the engine. The spec is validated and measured with
`trading-ai-strategy-engine`; here only your rules are implemented and tested.

## Lee antes de escribir

1. `server/strategy/base.py` — contrato y modelos.
2. `server/strategy/reference.py` — complete and small plugin.
3. `server/strategy/registry.py` — resolution by `id`.
4. `docs/COMO_ESCRIBIR_UNA_ESTRATEGIA.md` — reviewer rules.

## Contrato, en una tabla

| Pieza | Regla |
|---|---|
| `id`, `name`, `version` | stable; `version` rises if logic changes |
| `params_model` | Pydantic with `extra="forbid"` and `ge/le` ranges |
| `warmup_requirements()` | `Warmup(bars={"*": n}, session_ready=bool)` |
| `evaluate(md)` | determinista; sin red, disco, reloj ni azar |
| `md.bars` | `strategy.timeframe` closed frame bars; the motor adds and discards the open hub; plugin does not resample |
| `StrategyOutput.phases` | 0..n; `status` del enum cerrado |
| `StrategyOutput.metrics` | clave → `Metric`; `format` y `tone` del enum |
| `StrategyOutput.signal` | `None` o `Signal` con `stop_price` positivo |
| `zones` / `markers` | opcionales; `kind` del enum cerrado |

The time comes out of `md.clock`, not `datetime.now()`. The symbols come from
`md.primary` and `md.bars`, never a constant.

`md.bars` arrives in the framework of the strategy (`strategy.timeframe`), not in the framework
from the feed. The motor groups by closed buckets and discards the open bucket; don't call
`resample` dentro del plugin ni mezcles marcos.

## Pasos

### 1. Parameter model

```python
from pydantic import BaseModel, ConfigDict, Field

class MyParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: int = Field(default=20, ge=2, le=500)
    atr_k: float = Field(default=2.0, gt=0, le=10)
```

### 2. Clase

```python
from server.strategy.base import (
    BaseStrategy, MarketData, Metric, Phase, StrategyOutput, Warmup,
)

class MyStrategy(BaseStrategy):
    id = "my_strategy"
    name = "Mi estrategia"
    version = "0.1.0"
    params_model = MyParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = MyParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": self.params.period + 1}, session_ready=False)
```

### 3. `evaluate`

```python
    def evaluate(self, md: MarketData) -> StrategyOutput:
        bars = md.bars.get(md.primary, [])
        if len(bars) < self.params.period + 1:
            return StrategyOutput(
                state="warmup",
                state_label="Calentando",
                phases=[Phase(key="warmup", label="Calentamiento", status="active")],
            )
        last = bars[-1]
        return StrategyOutput(
            state="scanning",
            state_label="Buscando",
            phases=[Phase(key="scan", label="Escaneo", status="done", ts=last.t)],
            metrics={"close": Metric(label="Cierre", value=last.c, format="price")},
        )
```

A signal, when you touch:

```python
Signal(
    key=f"{md.session.id}:long:{last.t.isoformat()}",
    side="long",
    reason="cierre sobre la banda",
    ts=last.t,
    stop_price=last.c - self.params.atr_k * atr,
    valid_until=last.t + timedelta(minutes=5),
    strength=0.6,
)
```

`key` must be stable for the same signal: the motor uses it to not execute two
times the same entry. Without valid `stop_price` the signal is rejected.

### 4. Registration

In `server/strategy/registry.py`, import the class and add a line to the dict:

```python
"my_strategy": lambda params: MyStrategy(params),
```

The engine, API and React solve it for `id`. Do not import the plugin from
`engine.py`, `api.py` ni `snapshot.py`.

### 5. Configuration

```json
"strategy": {"id": "my_strategy", "enabled": true, "version": "0.1.0", "params": {"period": 20}}
```

`PUT /api/config` lo cambia en caliente y valida contra `params_model`; un `422`
leaves the previous strategy intact.

## Tests que hay que dejar verdes

```powershell
python -m pytest tests/test_strategy_plugins.py tests/test_snapshot_contract.py tests/test_no_hardcoded_instruments.py tests/test_timeframe.py tests/test_resample.py -q
python -m pytest tests/test_parity.py -q
```

| Test | What fixes |
|---|---|
| `test_strategy_plugins.py` | signals, warmup, params and determinism |
| `test_snapshot_contract.py` | the snapshot is still valid v1 |
| `test_no_hardcoded_instruments.py` | ni tickers ni conceptos de estrategia en infra |
| `test_timeframe.py` | `md.bars` uses strategy framework and discards open cube |
| `test_resample.py` | OHLCV aggregation by closed cubes and rejection of invalid frames |
| `test_parity.py` | backtest and real engine give the same operations |

For a new strategy, add at least: insufficient warmup, long signal, signal
short, invalid stop and two executions with the same result.

## Frontera con IA

- An LLM can propose the spec or review the code, but the plugin it runs cannot
  importa SDK de LLM, red, disco, reloj ni azar.
- Do not calculate performance metrics within the plugin: they are produced by the backtest or the
  deterministic runner. The plugin only outputs signal, phases, status metrics, zones and
  marcadores.
- A change generated by AI is reviewed, tested and uploaded to `version`; not promoted
  for the confidence of the model.

## Quick validation (not promotion)

```powershell
python -m server.simulation --days 20 --strategy my_strategy --out reports/backtest/sim-my_strategy.json
python -m server.backtest --dataset data/dataset_1m.csv --strategy my_strategy --gates --split 2025-01-01
```

The simulation uses synthetic data: it verifies the pipeline, not the profitability. For
To decide if the strategy works, use `trading-validation-pipeline`.

## Final review

- [ ] Without `random`, `datetime.now()`, network, disk or base access.
- [ ] No specific instrument or session names.
- [ ] `len(bars)` comprobado antes de indexar.
- [ ] `params_model` con `extra="forbid"` y rangos.
- [ ] `stop_price` positive and on the correct side of the price.
- [ ] One signal per bar maximum.
- [ ] `version` uploaded if the logic changed.
- [ ] Registro en `registry.py` y config actualizada.
- [ ] Tests anteriores verdes.

## Typical faults

| Symptom | Probable cause |
|---|---|
| The snapshot does not reach the WebSocket | `Metric.format`, `Phase.status` or `Zone.kind` outside enum |
| Never emits signal | misdeclared warmup or `md.bars` without primary symbol |
| `422` when saving config | parameter out of range or `extra="forbid"` |
| Operate the same input twice | `Signal.key` is not stable |
| The backtest and the engine diverge | plugin uses hidden state or looks at different `md.clock` |