# trading subprojects

These two projects now live inside ezur bot with their full git history. Each
one keeps its own `pyproject.toml`, tests and docs, so they still run alone.

| folder | project | what it does |
|---|---|---|
| `pares` | pares | quality gates, funding coverage and the lake dashboard |
| `motor` | motor-ia-estrategias-btc | walk-forward runner, checkpoints and the strategy app |

The old standalone repositories remain archived:

- https://github.com/ezurinho/pares
- https://github.com/ezurinho/motor-ia-estrategias-btc

## run one

```bash
cd trading/pares && uv run --extra dev pytest -q
cd trading/motor && python -m pytest -q
```

The root `pytest` and `ruff` gates do not collect or lint these folders: each
subproject keeps its own gate.
