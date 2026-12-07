# How to write a strategy

Everything a strategy can say lives in `server/strategy/`. The engine, the
snapshot, API and interface don't care about your module: they solve it for `id`.

## Contrato

```python
class BaseStrategy(Protocol):
    id: str
    name: str
    version: str
    params_model: type[BaseModel]

    def warmup_requirements(self) -> Warmup: ...
    def evaluate(self, md: MarketData) -> StrategyOutput: ...
```

Three obligations and no freedom over the format:

| Return | Rule |
|---|---|
| `Warmup.bars` | minimum number of candles per symbol; `"*"` = all configured |
| `StrategyOutput.phases` | 0..n phases with `status` of the enum closed |
| `StrategyOutput.metrics` | dictionary key → `Metric` with `format` and `tone` of the enum |
| `StrategyOutput.signal` | `None` or a signal with mandatory `stop_price` |
| `StrategyOutput.zones` / `markers` | opcionales, `kind` del enum cerrado |

If a value does not fit into an enum, do not emit it: the snapshot rejects the message and
breaks the WebSocket. There is no free text in the visual part.

## Minimal example

```python
from pydantic import BaseModel, ConfigDict
from server.strategy.base import (
    BaseStrategy, MarketData, Marker, Metric, Phase, Signal, StrategyOutput, Warmup
)


class MyParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: int = 20


class MyStrategy(BaseStrategy):
    id = "my_strategy"
    name = "Mi estrategia"
    version = "0.1.0"
    params_model = MyParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = MyParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": self.params.period + 1}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        bars = md.bars[md.primary]
        if len(bars) < self.params.period + 1:
            return StrategyOutput(
                state="warmup",
                state_label="Calentando",
                phases=[Phase(key="warmup", label="Calentamiento", status="active")],
            )
        last = bars[-1]
        phases = [Phase(key="scan", label="Escaneo", status="done", ts=last.t)]
        metrics = {"close": Metric(label="Cierre", value=last.c, format="price")}
        return StrategyOutput(
            state="scanning", state_label="Buscando", phases=phases, metrics=metrics
        )
```

Registration in `server/strategy/registry.py`, one line:

```python
from .my_strategy import MyStrategy

_BUILDERS = {
    ...,
    "my_strategy": lambda params: MyStrategy(params),
}
```

Nothing else. `GET /api/strategy/schema` lists it, the settings tab
shows its schematic, `PUT /api/config` hot swaps it and the graph draws
your zones and markers without touching the frontend.

## Reglas que el revisor va a comprobar

1. **Determinism**: same input, same output. Without `random`, without `now()`.
   El tiempo viene en `md.clock`.
2. **No hidden state between sessions**: If you save something, clear it when it changes
   `md.session.id`.
3. **No short data exceptions**: Check `len(bars)` before indexing.
4. **Validated parameters**: `params_model` with `extra="forbid"` and `ge/le` ranges.
5. **No infrastructure imports**: no `db`, `engine`, `api`. The plugin
   no sabe que existe SQLite.
6. **Assumed costs**: the commission and slippage are applied by the execution; not them
   discounts within the signal.
7. **Mandatory and positive stop**: a stop on the other side of the price is a signal
   invalid and rejected.
8. **Maximum one signal per bar**, and one position at a time: the motor ignores
   signals while there is a pending position or order.

## Probar

```bash
# unitarios del plugin: señales sobre barras construidas a mano
python -m pytest tests/test_strategy_plugins.py -q

# simulación determinista de 60 sesiones, con veredicto de puertas
python -m server.simulation --days 60 --bars 390 --strategy my_strategy \
  --out reports/backtest/simulation-60d-my_strategy.json

# el embudo de evaluación: qué entró y qué sobrevivió
python -m server.funnel
```

The result is recorded in `reports/experiments.jsonl` with the hash of the dataset
and configuration. Without that line there is no evidence, just an anecdote.

## What you should not do

- Optimize parameters against holdout. It is sealed once and is not touched.
- Add a `if` with the name of the instrument. The terminal is agnostic
  design and there is a test that imposes it.
- Issue metrics with invented `format`: they are rejected.
- Assume that the strategy runs alone: ​​with `auto_start: true` (normal) the
  engine evaluates from start; with `false`, someone has to press Start.
