# Validation protocol (pre-registration)

> **Status: DRAFT.** Thresholds are implemented in `server/gates.py` and
> the sealing of the holdout in `server/confirmatory.py`. This document is frozen
> (`PROTOCOLO_BACKTEST.lock.json`) only when the seven ADRs of
> `docs/DECISIONES.md` are closed. A holdout evaluated with criteria that
> after they change it is not a holdout.

## 1. Sequence

```
ADR (P0) → DEVELOPMENT (W1-W6) → GATES G → HOLDOUT (once) → DRY-RUN 30d → LIVE
```

No step is skipped. No threshold is adjusted after viewing results.

## 2. Windows

| Block | Use |
|---|---|
| W1–W6 | Development: six consecutive blocks of equal duration |
| Holdout | Secret until all the hard development gates pass |

Session counts are derived from the actual calendar, excluding sessions from
roll. The dataset, its hash and the configuration must be registered in
`reports/experiments.jsonl` with each run.

The parameter grid is evaluated with `server/walkforward.py`:

```bash
python -m server.walkforward --strategy donchian --grid "channel=10,20,40"   --windows 3 --days 20 --out reports/backtest/walkforward-donchian.json
```

Returns one row per join with average expectation, worst window and
consistency (fraction of positive windows). **Does not choose winner**: sort by
average expectation and sticking with first is exactly how you overfit
a development. The table is used to discard, not to crown.

## 3. Development gates

Implemented and measurable with `server/gates.py`:

| ID | Criterion | Default threshold |
|---|---|---|
| G4 | Sample | ≥ 80 operations and ≥ 20 per direction |
| G5 | Edge | PF ≥ 1.25 and expectancy ≥ +0.10 R |
| G6 | Risk | DD ≤ 2% of capital and worst streak ≤ 8 |
| G9/G10 | Concentration | P&L without top-5 > 0 and top-5 ≤ 50% of gross |
| G11 | Significance | Lower 80% bootstrap CI > 0 |
| G13 | Ambiguous bars | ≤ 5% |
| G8 | Duplicate costs | Re-execution with commission and slippage ×2: PF ≥ 1.0 and expectation > 0 |
| G2 | Determinism | Two executions with the same fingerprint |
| G1/G3/G14 | Dataset integrity | Error-free validator + reproducible hash |

G8, G2 and G1/G3/G14 are **measured**, not estimated: `server/stress.py` re-runs the
backtest with double the costs and twice with the same parameters, and
`server/integrity.py` validates the dataset and checks that its hash is reproducible.
In `POST /api/backtest/run` they are activated by default (`stress: true`) and in the
simulation are controlled with `--no-stress`.

G3 explicit limit: roll continuity can only be verified with data
of real contracts. The report says about a continuous series
("no rolls to verify in this dataset") instead of accepting something that is not
it was verified.

There remains **a single** non-measurable row in a full backtest:

| ID | Why | How to measure it |
|---|---|---|
| H1-H5 | Holdout | Sealed with `confirmatory.seal_holdout`, one time only |

## 4. Holdout

| ID | Criterion |
|---|---|
| H1 | Holdout Dataset Integrity |
| H2 | ≥ 18 trades |
| H3 | PF ≥ 1.00 and expectancy ≥ 0.00 R |
| H4 | DD ≤ 2.5% of capital |
| H5 | Configuration, dataset and code identical to development |

Sealing:

```python
from server.confirmatory import seal_holdout, verify_seal, HoldoutAlreadySealed

seal_holdout(
    "docs/protocolo_backtest.lock.json",
    dataset_path="data/holdout.csv",
    config=settings.model_dump(mode="json"),
    strategy={"id": "…", "version": "…"},
    protocol="PROTOCOLO_BACKTEST v1",
)
```

A second `seal_holdout` on the same lock raises `HoldoutAlreadySealed`.
`verify_seal` detects a modified dataset, configuration or strategy after
sealing, and also manual editing of the lock itself.

Income Lab's canonical holdout is declared, still unopened, in
`data/research/holdouts/income-lab-2027.json` (2026-12-01 to 2027-05-31). It is not
downloaded or watched until the canonical cycle passes the development gates:
using it before would turn the holdout into another training partition.

## 5. Verdict

| Situation | Verdict |
|---|---|
| Any hard gate fails | `RECHAZADA` |
| No failure but there are non-measurable gates | `INCONCLUSO` |
| All measured gates pass and holdout passes | `APROBADA` |

`APROBADA` does not authorize LIVE: enable dry-run. LIVE also requires an implemented
adapter, `live_enabled` and explicit confirmation.

## 6. Dry-run

Minimum 30 calendar days with real data and simulated fills.

| Control | Threshold |
|---|---|
| Slippage vs backtest deviation | ≤ 10% |
| Deviation of PF vs backtest | ≤ 10% |
| Signals lost due to feed failure | 0 not justified |
| Snapshot vs persisted state divergence | 0 |
| Uptime in trading hours | ≥ 99% |

## 7. Registration

Each execution writes a line to `reports/experiments.jsonl`:

```json
{"experiment_id": "…", "kind": "backtest", "strategy": {"id": "…", "version": "…"},
 "dataset_id": "…", "config_sha256": "…", "metrics_sha256": "…",
 "verdict": "RECHAZADA", "ts": "…"}
```

Without that line, the result is a description, not a validation.

## Fill audit against 1 m

A backtest can approve a price that the 1 m candle never offered. The
flag `--audit-candles` compares the two legs of each trade with the candle that
contains its timestamp and adds `fill_audit` to the JSON:

```
python -m server.backtest --dataset data/BTC_1m_2025.csv \
    --config profiles/okx/config.json --audit-candles data/BTC_1m_2025.csv
```

The audit is only accurate if the run uses 1 m candles: with 15 m, the timestamp
of the fill is the start of the candle and the 1 m data does not cover its entire length. The
tolerance is `execution.max_slippage_ticks`; a price outside the OHLC but
within that range is counted as `tolerated`, not as impossible. The
trades with an impossible fill are removed and `pf_before` and
`pf_after` are reported; `pf_drop` measures how much the PF drops when they are removed.

## Cycle provenance

The cycle artifact declares `strategy` (profile id/version when launched
with its limits), `candidate` (the configuration that operates the profile),
`candidate_detail`, and `inputs.dataset.dataset_id`/`sha256`. The `method_version`
was increased to `1.2.0`.

The promotion gate checks three things before accepting the PBO/DSR:

- `ciclo_de_la_estrategia`: the cycle measures the same strategy as the evidence
  and the profile.
- `cycle_dataset`: the path and, if they exist, the hashes of the dataset match.
- `cycle_declare_candidate`: the cycle names a candidate and it belongs to its
  universe.

An old cycle, from another implementation or from another source, is rejected. The
field is not filled in by hand so that it passes: the cycle is executed again on the
strategy and the dataset they operate.

## Random entries vs PBO/DSR

The cycle publishes `random_entries` along with `pbo` and `dsr`. Compare the PF of the
candidate with a distribution of random entries that preserves, for each
operation, the stop distance, target distance and units; it uses
the same number of operations and replicates the entry filters (window,
daily maximum, one position, cooldown and stop/unit limits). It enters the
candle following the chosen gap and exits with the same stop/target/time rule.

```
python -m server.selection --cycle CYCLE-... --random-iterations 200
```

The block reports `actual_pf`, `random_pf_median`, the `p05..p95` range, the
candidate percentile and a one-tailed `p_value`. **Not a gate**: a
random entry does not play the account brakes (drawdown, streaks, soft
brakes), which depend on the sequence of results. It answers whether the
observed PF is distinguished from a null with the same risk, not to promote.

## Backtest parity ↔ engine

`tests/test_parity.py` executes the same CSV through both paths: `run_backtest`
and the engine in `paper` mode consuming `CSVFeed`. Compare symbol, side, entry,
output, units, reason and net P&L of each operation, and that the total balances
to the cent. With two different strategies (reference and donchian).

If one day research and operation diverge, this test is the one that will
say so. It does not measure profitability: it measures that what is measured is the same thing.

## Thresholds live outside the code

The numbers for these gates are in `config/gates.json`, section `bot`. They are not
written here or in `server/gates.py`: a contract test
(`tests/test_gates_contract.py`) fails if the file and the model are separated, and the
strategy engine reads the same `research` section of the same file. A
verdict cannot depend on which copy was updated.
