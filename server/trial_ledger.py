"""Trial ledger for a selection cycle, with an exact PBO/DSR reconstruction.

The selection artifact stores one summary row per surviving configuration.
That is enough to report PF, but not enough to audit the selection: PBO and
DSR are properties of the whole search space, and discarded specs are part of
that space. This module writes an append-only JSONL ledger with one line per
spec (the executed document, dataset hash and window, seed, status, metrics
and daily R series), plus one final decision line.

The chain hash makes edits in the middle detectable. ``reconstruct_ledger``
rebuilds the daily matrix from the recorded series and applies the same
``cscv_pbo`` and ``deflated_sharpe`` functions used by the selection. It never
reads or writes gates: a reconstructed number is evidence, not a new threshold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .selection import cscv_pbo, deflated_sharpe, sharpe_daily


class TrialLedgerError(RuntimeError):
    """The ledger is missing, incomplete or its chain does not verify."""


def _chain_hash(prev_hash: str, entry: dict[str, Any]) -> str:
    body = {key: value for key, value in entry.items() if key != "chain_hash"}
    return hashlib.sha256(
        (prev_hash + json.dumps(body, sort_keys=True, default=str)).encode("utf-8")
    ).hexdigest()


class TrialLedger:
    """Append-only, hash-chained JSONL writer.

    The file is created exclusively: reusing a cycle id would mix two searches
    under one name and make the reconstruction ambiguous. Use a new cycle id
    for a new run.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        cycle_id: str,
        blocks: int,
        dataset: dict[str, Any],
        specs_hash: str | None = None,
    ) -> None:
        self.path = Path(path)
        self.cycle_id = cycle_id
        self._prev = ""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            raise TrialLedgerError(
                f"a ledger already exists at {self.path}; use another cycle_id or delete it"
                "consciously before repeating the search"
            )
        # Created in exclusive mode and closed: each line is added after
        # with an atomic append, without leaving a descriptor open during the
        # backtests. Thus an exception does not leave the file locked in Windows.
        with self.path.open("x", encoding="utf-8"):
            pass
        self._write(
            {
                "kind": "ledger",
                "version": 1,
                "cycle_id": cycle_id,
                "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
                "blocks": int(blocks),
                "dataset": dataset,
                "specs_hash": specs_hash,
                "method": (
                    "one trial per spec; R daily series to rebuild"
                    "CSCV PBO and DSR with the same cycle functions"
                ),
            }
        )

    def _write(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry["prev_hash"] = self._prev
        entry["chain_hash"] = _chain_hash(self._prev, entry)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(entry, sort_keys=True, ensure_ascii=False, default=str)
                + "\n"
            )
        self._prev = str(entry["chain_hash"])
        return entry

    def record_trial(
        self,
        *,
        spec: dict[str, Any],
        dataset: dict[str, Any],
        status: str,
        seed: int | None,
        daily_returns: list[dict[str, Any]],
        metrics: dict[str, Any] | None,
        discard_reason: str | None = None,
        error: str | None = None,
        stress: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if status not in {"evaluated", "discarded"}:
            raise ValueError(f"invalid trial status:{status}")
        return self._write(
            {
                "kind": "trial",
                "cycle_id": self.cycle_id,
                "spec": spec,
                "dataset": dataset,
                "seed": seed,
                "status": status,
                "discard_reason": discard_reason,
                "error": error,
                "daily_returns": daily_returns,
                "metrics": metrics,
                "stress": stress,
            }
        )

    def record_selection(
        self,
        *,
        selected: str | None,
        not_selected: Iterable[str],
        discarded: Iterable[dict[str, Any]],
        pbo: dict[str, Any],
        dsr: dict[str, Any],
        dsr_config: str | None,
    ) -> dict[str, Any]:
        return self._write(
            {
                "kind": "selection",
                "cycle_id": self.cycle_id,
                "selected": selected,
                "not_selected": list(not_selected),
                "discarded": list(discarded),
                "pbo": pbo,
                "dsr": dsr,
                "dsr_config": dsr_config,
            }
        )

    def close(self) -> None:
        """Compatibility: each write opens and closes its own file."""

    def __enter__(self) -> "TrialLedger":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def _read_entries(path: str | Path, *, verify: bool = True) -> list[dict[str, Any]]:
    target = Path(path)
    if not target.exists():
        raise TrialLedgerError(f"the ledger does not exist{target}")
    entries: list[dict[str, Any]] = []
    for index, raw in enumerate(target.read_text(encoding="utf-8").splitlines()):
        line = raw.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as error:
            raise TrialLedgerError(f"line {index + 1} not valid JSON: {error}") from error
        if not isinstance(entry, dict):
            raise TrialLedgerError(f"line {index + 1} does not contain a JSON object")
        entries.append(entry)
    if not entries:
        raise TrialLedgerError(f"the ledger at {target} is empty")
    if entries[0].get("kind") != "ledger":
        raise TrialLedgerError("the ledger does not start at the header")
    if verify:
        result = verify_chain(entries)
        if not result["ok"]:
            raise TrialLedgerError(
                f"broken chain at entry {result['broken_at']}: {result['reason']}"
            )
    return entries


def verify_chain(entries: list[dict[str, Any]]) -> dict[str, Any]:
    previous = ""
    for index, entry in enumerate(entries):
        if entry.get("prev_hash", "") != previous:
            return {
                "ok": False,
                "entries": len(entries),
                "broken_at": index,
                "reason": "prev_hash does not match previous entry",
            }
        stored = entry.get("chain_hash")
        if not isinstance(stored, str) or _chain_hash(previous, entry) != stored:
            return {
                "ok": False,
                "entries": len(entries),
                "broken_at": index,
                "reason": "chain_hash does not match the content",
            }
        previous = stored
    return {"ok": True, "entries": len(entries), "broken_at": None, "reason": ""}


def _trial_label(trial: dict[str, Any]) -> str:
    spec = trial.get("spec")
    label = spec.get("label") if isinstance(spec, dict) else None
    if not isinstance(label, str) or not label:
        raise TrialLedgerError("a trial does not declare spec.label")
    return label


def _trial_group(trial: dict[str, Any]) -> str:
    spec = trial.get("spec")
    if not isinstance(spec, dict):
        raise TrialLedgerError("a trial does not declare spec")
    group = spec.get("group") or spec.get("id") or spec.get("label")
    if not isinstance(group, str) or not group:
        raise TrialLedgerError("a trial does not declare group")
    return group


def _matrix_from_trials(
    trials: list[dict[str, Any]],
) -> tuple[pd.DataFrame, list[str]]:
    labels: list[str] = []
    points: dict[str, dict[date, float]] = {}
    for trial in trials:
        label = _trial_label(trial)
        status = trial.get("status")
        daily = trial.get("daily_returns")
        if status == "discarded":
            if daily:
                raise TrialLedgerError(
                    f"{label}: a discarded trial cannot have a daily series"
                )
            continue
        if status != "evaluated":
            raise TrialLedgerError(f"{label}: unknown trial state {status!r}")
        if not isinstance(daily, list) or not daily:
            raise TrialLedgerError(f"{label}: a trial evaluated without a daily series")
        if label in points:
            raise TrialLedgerError(f"duplicate label in the ledger: {label}")
        labels.append(label)
        series: dict[date, float] = {}
        for point in daily:
            if not isinstance(point, dict):
                raise TrialLedgerError(f"{label}: invalid daily point")
            try:
                day = date.fromisoformat(str(point["date"]))
                value = float(point["r_net"])
            except (KeyError, TypeError, ValueError) as error:
                raise TrialLedgerError(f"{label}: invalid daily point:{error}") from error
            if day in series:
                raise TrialLedgerError(f"{label}: fecha diaria duplicate {day}")
            series[day] = value
        points[label] = series

    if not labels:
        raise TrialLedgerError("There are no evaluated trials to reconstruct PBO/DSR")
    days = sorted({day for series in points.values() for day in series})
    matrix = pd.DataFrame(
        {
            label: [points[label].get(day, 0.0) for day in days]
            for label in labels
        },
        index=pd.Index(days),
    )
    return matrix, labels


def reconstruct_ledger(
    path: str | Path,
    *,
    verify: bool = True,
) -> dict[str, Any]:
    """Rebuild the daily matrix and rerun the selection's PBO/DSR functions."""
    entries = _read_entries(path, verify=verify)
    manifest = entries[0]
    trials = [entry for entry in entries if entry.get("kind") == "trial"]
    selection = next(
        (entry for entry in entries if entry.get("kind") == "selection"), None
    )
    if not trials:
        raise TrialLedgerError("the ledger does not have trials")

    matrix, labels = _matrix_from_trials(trials)
    blocks = int(manifest.get("blocks") or 10)
    if blocks < 2:
        raise TrialLedgerError(f"invalid blocks in header:{blocks}")

    pbo = cscv_pbo(matrix, blocks=blocks)
    sr_daily = {column: sharpe_daily(matrix[column].to_numpy()) for column in matrix.columns}
    best = max(sr_daily, key=sr_daily.get)
    groups: dict[str, list[str]] = {}
    for trial in trials:
        groups.setdefault(_trial_group(trial), []).append(_trial_label(trial))

    dsr_by_group: dict[str, Any] = {}
    for group, names in groups.items():
        present = [name for name in names if name in matrix.columns]
        if len(present) < 2:
            continue
        sharpes = np.array([sr_daily[name] for name in present])
        top = present[int(np.argmax(sharpes))]
        value = deflated_sharpe(matrix[top].to_numpy(), sharpes)
        value["config"] = top
        value["trials"] = len(present)
        dsr_by_group[group] = value

    dsr_pooled = deflated_sharpe(
        matrix[best].to_numpy(), np.array(list(sr_daily.values()))
    )
    dsr = dict(dsr_pooled)
    best_group = next(
        (_trial_group(trial) for trial in trials if _trial_label(trial) == best), None
    )
    if best_group and best_group in dsr_by_group:
        dsr = dict(dsr_by_group[best_group])
        dsr["source"] = f"grupo {best_group}"
    else:
        dsr["source"] = "universo completo"

    discarded = [
        {
            "label": _trial_label(trial),
            "reason": trial.get("discard_reason"),
            "error": trial.get("error"),
        }
        for trial in trials
        if trial.get("status") == "discarded"
    ]
    return {
        "cycle_id": manifest.get("cycle_id"),
        "blocks": blocks,
        "dataset": manifest.get("dataset"),
        "trials": len(trials),
        "evaluated": len(labels),
        "discarded": discarded,
        "matrix": {"days": int(matrix.shape[0]), "columns": int(matrix.shape[1])},
        "pbo": pbo,
        "dsr": dsr,
        "dsr_pooled": dsr_pooled,
        "dsr_by_group": dsr_by_group,
        "dsr_config": best,
        "selected": best,
        "not_selected": [label for label in labels if label != best],
        "selection": selection,
    }


def _compare_artifact(report: dict[str, Any], artifact: dict[str, Any]) -> dict[str, Any]:
    pbo = (artifact.get("pbo") or {}).get("pbo")
    dsr = (artifact.get("dsr") or {}).get("dsr")
    config = artifact.get("dsr_config")
    return {
        "pbo": pbo,
        "dsr": dsr,
        "dsr_config": config,
        "matches": (
            pbo == report["pbo"].get("pbo")
            and dsr == report["dsr"].get("dsr")
            and config == report["dsr_config"]
        ),
    }


def format_report(report: dict[str, Any]) -> str:
    dataset = report.get("dataset") or {}
    pbo = report.get("pbo") or {}
    dsr = report.get("dsr") or {}
    lines = [
        f"Cycle {report.get('cycle_id')}",
        f"Dataset {dataset.get('path')} · {dataset.get('rows')} candles · "
        f"{dataset.get('sha256')}",
        f"Trials {report['trials']} · evaluados {report['evaluated']} · "
        f"descartados {len(report['discarded'])}",
        f"PBO {pbo.get('pbo')} · {pbo.get('n_splits')} particiones",
        f"DSR {dsr.get('dsr')} · config {report['dsr_config']} · {dsr.get('source')}",
        f"Seleccionado {report['selected']}",
    ]
    if report["discarded"]:
        lines.append(
            "Descartados: "
            + ", ".join(
                f"{item['label']} ({item['reason'] or 'no reason'})"
                for item in report["discarded"]
            )
        )
    if report["not_selected"]:
        lines.append("Not selected: " + ", ".join(report["not_selected"]))
    artifact = report.get("artifact")
    if artifact:
        lines.append(
            f"Check against artifact: "
            f"{'matches' if artifact['matches'] else 'does not match'} "
            f"(PBO {artifact['pbo']}, DSR {artifact['dsr']}, "
            f"config {artifact['dsr_config']})"
        )
    return "\n".join(lines)


def _force_utf8_stdout() -> None:
    stream = getattr(sys, "stdout", None)
    if stream is not None and hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rebuild PBO/DSR from the trial ledger of a selection"
    )
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--artifact", default=None, help="cycle artifact to contrast")
    parser.add_argument("--out", default=None, help="write the JSON report to this path")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    _force_utf8_stdout()
    report = reconstruct_ledger(args.ledger)
    if args.artifact:
        with Path(args.artifact).open(encoding="utf-8") as handle:
            report["artifact"] = _compare_artifact(report, json.load(handle))
    text = json.dumps(report, indent=2, ensure_ascii=False, default=str)
    if args.out:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
    print(text if args.json else format_report(report))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
