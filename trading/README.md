# trading subprojects

These two projects now live inside ezur bot with their full git history. Each
one keeps its own `pyproject.toml`, tests and docs, so they still run alone.

| folder | project | what it does |
|---|---|---|
| `pares` | pares | quality gates, funding coverage and the lake dashboard |
| `engine` | motor-ia-estrategias-btc | walk-forward runner, checkpoints and the strategy app |

The old standalone repositories remain archived:

- https://github.com/ezurinho/pares
- https://github.com/ezurinho/motor-ia-estrategias-btc

## run one

```bash
cd trading/pares && uv run --extra dev pytest -q
cd trading/motor && python -m pytest -q
```

The root `pytest` and `ruff` gates do not collect or lint these folders: each
subproject keeps its own gate, and the root `ci` workflow has a `trading` job
that runs both. The workflow copies that came with the imported projects were
removed because GitHub only reads `.github/workflows` at the repository root;
they never ran here. Their history and docs stay in the merge.
