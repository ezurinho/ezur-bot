# Validation protocol (pre-registration)

> **Status: DRAFT.** Thresholds are implemented in `server/gates.py` and
> the sealing of the holdout in `server/confirmatory.py`. This document is frozen
> (`PROTOCOLO_BACKTEST.lock.json`) only when the seven ADRs of
> `docs/DECISIONES.md` are closed. A holdout evaluated with criteria that
> after they change it is not a holdout.

## 1. Secuencia

```
ADR (P0) → DESARROLLO (W1-W6) → PUERTAS G → HOLDOUT (una vez) → DRY-RUN 30d → LIVE
```

No step is skipped. No threshold is adjusted after viewing results.

## 2. Ventanas

| Bloque | Uso |
|---|---|
| W1–W6 | Development: six consecutive blocks of equal duration |
| Holdout | Secret until all the hard development doors pass |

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

## 3. Puertas de desarrollo

Implementadas y medibles con `server/gates.py`:

| ID | Criterio | Umbral por defecto |
|---|---|---|
| G4 | Sample | ≥ 80 operations and ≥ 20 per direction |
| G5 | Edge | PF ≥ 1,25 y expectativa ≥ +0,10 R |
| G6 | Risk | DD ≤ 2% of capital and worst streak ≤ 8 |
| G9/G10 | Concentration | P&L without top-5 > 0 and top-5 ≤ 50% of gross |
| G11 | Significancia | IC bootstrap 80 % inferior > 0 |
| G13 | Barras ambiguas | ≤ 5 % |
| G8 | Duplicate costs | Re-execution with commission and slippage ×2: PF ≥ 1.0 and expectation > 0 |
| G2 | Determinism | Two executions with the same fingerprint |
| G1/G3/G14 | Dataset integrity | Error-free validator + reproducible hash |

G8, G2 y G1/G3/G14 se **miden**, no se estiman: `server/stress.py` re-ejecuta el
backtest with double the costs and twice with the same parameters, and
`server/integrity.py` valida el dataset y comprueba que su hash sea reproducible.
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

| ID | Criterio |
|---|---|
| H1 | Holdout Dataset Integrity |
| H2 | ≥ 18 operaciones |
| H3 | PF ≥ 1,00 y expectativa ≥ 0,00 R |
| H4 | DD ≤ 2,5 % del capital |
| H5 | Configuration, dataset and code identical to development |

Sellado:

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

A second `seal_holdout` on the same lock launches `HoldoutAlreadySealed`.
`verify_seal` detects modified dataset, configuration or strategy after
of sealing, and also the manual editing of the lock itself.

Income Lab's canonical holdout is declared, still unopened, in
`data/research/holdouts/income-lab-2027.json` (2026-12-01 a 2027-05-31). No se
download or watch until the canon cycle passes the development gates:
using it before would turn the holdout into another training partition.

## 5. Veredicto

| Situation | Verdict |
|---|---|
| Alguna puerta dura falla | `RECHAZADA` |
| No failure but there are non-measurable doors | `INCONCLUSO` |
| All measured doors pass and holdout passes | `APROBADA` |

`APROBADA` does not authorize LIVE: enable dry-run. LIVE also requires an adapter
implemented, `live_enabled` and explicit confirmation.

## 6. Dry-run

Minimum 30 calendar days with real data and simulated fills.

| Control | Umbral |
|---|---|
| Slippage vs backtest deviation | ≤ 10% |
| Deviation of PF vs backtest | ≤ 10% |
| Signals lost due to feed failure | 0 not justified |
| Divergencia snapshot vs estado persistido | 0 |
| Uptime en horario operativo | ≥ 99 % |

## 7. Registration

Each execution writes a line to `reports/experiments.jsonl`:

```json
{"experiment_id": "…", "kind": "backtest", "strategy": {"id": "…", "version": "…"},
 "dataset_id": "…", "config_sha256": "…", "metrics_sha256": "…",
 "verdict": "RECHAZADA", "ts": "…"}
```

Without that line, the result is a description, not a validation.

## Fill audit against 1 m

A backtest can approve a price that the 1 m sail never offered. He
flag `--audit-candles` compares the two legs of each trade with the candle that
contains its timestamp and adds `fill_audit` to the JSON:

```
python -m server.backtest --dataset data/BTC_1m_2025.csv \
    --config profiles/okx/config.json --audit-candles data/BTC_1m_2025.csv
```

The audit is only accurate if the run uses 1 m sails: with 15 m, the timestamp
The fill is the beginning of the sail and the 1 m does not cover its entire length. The
tolerance leaves `execution.max_slippage_ticks`; a price outside the OHLC but
within that range it is counted as `tolerated`, not as impossible. The
operations with an impossible fill are eliminated and `pf_before` and
`pf_after`; `pf_drop` measures how much the PF drops when they are removed.

## Procedencia del ciclo

The loop artifact declares `strategy` (profile id/version when launched
with its limits), `candidate` (the configuration that operates the profile),
`candidate_detail`, y `inputs.dataset.dataset_id`/`sha256`. El `method_version`
was increased to `1.2.0`.

The promotion gate checks three things before accepting the PBO/DSR:

- `ciclo_de_la_estrategia`: the cycle measures the same strategy as the evidence
  y que el perfil.
- `ciclo_del_dataset`: the path and, if they exist, the hashes of the dataset match.
- `ciclo_declarar_candidato`: el ciclo nombra un candidato y pertenece a su
  universo.

An old cycle, from another implementation or from another source is rejected. No
the field is filled in by hand so that it passes: the cycle is executed again on the
strategy and the dataset they operate.

## Entradas aleatorias frente a PBO/DSR

The cycle publishes `random_entries` along with `pbo` and `dsr`. Compare the PF of the
candidate with a distribution of random inputs that preserves, for
operation, stop distance, target distance and units; use
the same number of operations and replicates the input filters (window,
daily maximum, one position, cooldown and stop/unit limits). Enter the
candle following the chosen gap and exits with the same stop/target/time rule.

```
python -m server.selection --cycle CYCLE-... --random-iterations 200
```

The block reports `actual_pf`, `random_pf_median`, the `p05..p95` range, the
candidate percentile and a one-tailed `p_value`. **Not a door**: a
random input does not play account brakes (drawdown, streaks, brakes
soft), which depend on the sequence of results. It serves to answer if the
Observed PF is distinguished from a null with the same risk, not to promote.

## Backtest parity ↔ engine

`tests/test_parity.py` executes the same CSV through both paths: `run_backtest`
and the motor in `paper` mode consuming `CSVFeed`. Compare symbol, side, input,
output, units, reason and net P&L of each operation, and that the total balances
centavo. Con dos estrategias distintas (referencia y donchian).

If one day the investigation and the operation diverge, this test is the one that will
dice. No mide rentabilidad: mide que lo medido sea lo mismo.

## Thresholds live outside the code

The numbers for these doors are in `config/gates.json`, section `bot`. I don't know
They write here or in `server/gates.py`: a contract test
(`tests/test_gates_contract.py`) fails if the file and the model are separated, and the
strategy engine reads the same `research` section of the same file. A
verdict cannot depend on which copy was updated.
