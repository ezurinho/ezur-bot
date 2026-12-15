# Round 59 — `update-check --json` and the update strip

## Decision

`pares update-check` is the one command a script wants to call before a run,
and it printed only prose. It now takes `--json` and prints one JSON object with
the same fields as `/api/update`:

- `current`, `latest`, `update_available`, `release_url`, `error`, `checked_at`, `cached`.
- Nothing else goes to stdout on that path; the human output is unchanged.
- A failed feed stays `latest: null` with the error text, never a made-up tag.
- The cache still applies unless `--force` is given.

The dashboard's update strip gets a short hover lift and press on its action
buttons, both off with reduce-motion, and tabular figures for its versions.

## Checks

- `tests/unit/test_cli_update_json.py`: JSON output and `--force` pass-through,
  failed feed stays unknown, human output unchanged.
- `ruff check .`, `check_english.py`, `check_readme_cli.py` (54 flags, 11 commands,
  pares 0.2.60) and the update-set tests pass.
- Version 0.2.60 in `pyproject.toml`, `__init__.py`, README and CHANGELOG.
