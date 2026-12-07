"""Markdown Vault with research memory.

An engine artifact, a note: figures, doors and provenance, linked from
an index, its family and its framework. The vault is generated from the engine's JSON,
so it does not invent any figures and it can be deleted and recreated entirely.

    python -m server.research --vault # write data/research/vault
    python -m server.research --vault-lint # broken links and orphaned notes"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

VAULT = Path("data/research/vault")
ARTIFACTS = Path("data/research/artifacts")
LEDGER = Path("data/research/runs.jsonl")

_LINK = re.compile(r"\[\[([^\]|#]+)")
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")

_CALLOUT = {"APPROVED": "success", "REJECTED": "failure"}


def _name(text: Any) -> str:
    return _SAFE.sub("-", str(text)).strip("-") or "sin-nombre"


def _num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yeah" if value else "no"
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _frontmatter(fields: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, list):
            rendered = "[" + ", ".join(str(item) for item in value) + "]"
        else:
            rendered = str(value)
        lines.append(f"{key}: {rendered}")
    lines.append("---")
    return "\n".join(lines)


def read_artifacts(directory: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not directory.is_dir():
        return out
    for path in sorted(directory.glob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(document, dict) and document.get("spec_id"):
            out.append(document)
    return out


def _read_ledger(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def spec_note(artifact: dict[str, Any]) -> tuple[str, str]:
    """The note of an artifact: what it measured, what doors it failed and where it comes from."""
    ident = _name(artifact.get("spec_id"))
    version = str(artifact.get("version") or "0.0.0")
    title = f"{ident}-v{version}"
    family = _name(artifact.get("family") or "desconocida")
    data = artifact.get("data") or {}
    timeframe = str(data.get("timeframe_signal") or "?")
    verdict = str(artifact.get("verdict") or "SIN VEREDICTO")
    metrics = (artifact.get("metrics") or {}).get("all") or {}
    oos = (artifact.get("metrics") or {}).get("oos") or {}
    gates = artifact.get("gates") or {}
    failed = {
        name: gate
        for name, gate in gates.items()
        if isinstance(gate, dict) and gate.get("pass") is False
    }

    if failed:
        summary = " · ".join(
            f"{name} {_num(gate.get('value'), 3)} {gate.get('op', '')} {_num(gate.get('threshold'), 3)}"
            for name, gate in failed.items()
        )
    else:
        summary = "todas las puertas que se midieron pasaron"

    lines = [
        _frontmatter(
            {
                "id": ident,
                "version": version,
                "family": family,
                "timeframe": timeframe,
                "verdict": verdict,
                "pf_net": _num(metrics.get("pf_net"), 3),
                "trades": metrics.get("n"),
                "tags": ["spec", f"verdict/{verdict}", f"familia/{family}", f"marco/{timeframe}"],
            }
        ),
        "",
        f"# {title}",
        "",
        f"{artifact.get('name') or ident} · familia [[Familia - {family}]] · "
        f"marco [[Marco - {timeframe}]]",
        "",
        f"> [!{_CALLOUT.get(verdict, 'warning')}] {verdict}",
        f"> {summary}",
        "",
        "## Numbers",
        "",
        "| metric | all | out of sample |",
        "| --- | --- | --- |",
    ]
    for key, label in (
        ("n", "operaciones"),
        ("win", "acierto"),
        ("pf_net", "PF neto"),
        ("exp_net_r", "esperanza neta (R)"),
        ("sharpe", "Sharpe"),
        ("mdd", "maximum DD"),
        ("t_stat", "t"),
    ):
        lines.append(f"| {label} | {_num(metrics.get(key), 3)} | {_num(oos.get(key), 3)} |")

    costs = artifact.get("costs") or {}
    benchmark = artifact.get("benchmark") or {}
    stress = artifact.get("stress") or {}
    lines += [
        "",
        "## Cost and benchmark",
        "",
        f"- round-trip cost: {_num(costs.get('rt_bps'), 2)} bps "
        f"({_num(costs.get('cost_r_mean'), 4)}R per operation)",
        f"- strategy CAGR: {_num(benchmark.get('strategy_cagr'), 4)} "
        f"versus {_num(benchmark.get('bh_cagr'), 4)}buy and hold",
        f"- annual alpha: {_num(benchmark.get('alpha_annual'), 4)}",
        f"- breakeven cost: {_num(stress.get('breakeven_rt_bps'), 2)} bps",
        "",
        "## Gates",
        "",
        "| gate | value | threshold | passes |",
        "| --- | --- | --- | --- |",
    ]
    for name in sorted(gates):
        gate = gates[name]
        if not isinstance(gate, dict):
            continue
        lines.append(
            f"| {name} | {_num(gate.get('value'), 3)} | "
            f"{gate.get('op', '')} {_num(gate.get('threshold'), 3)} | "
            f"{_num(gate.get('pass'))} |"
        )

    lines += [
        "",
        "## Procedencia",
        "",
        f"- barras: {_num(data.get('bars_signal'))} de {timeframe}, "
        f"{data.get('start')} → {data.get('end')}",
        f"- spec: `{identity_path(artifact)}`",
        f"- time of the run:{artifact.get('generated_at') or '—'}",
    ]
    return title, "\n".join(lines) + "\n"


_SMALLER_BETTER = {"≤", "<=", "<"}
_LARGER_BETTER = {"≥", ">=", ">"}


def gate_margin(gate: dict[str, Any]) -> float | None:
    """How much distance did a door need to pass, in fraction of its threshold.

    Positive = fell short. Each door measures different things, so this
    It is used to organize inside a door, not to compare its gravity."""
    value, threshold = gate.get("value"), gate.get("threshold")
    op = str(gate.get("op") or "").strip()
    if value is None or threshold is None or isinstance(value, bool):
        return None
    try:
        value, threshold = float(value), float(threshold)
    except (TypeError, ValueError):
        return None
    scale = abs(threshold) if abs(threshold) > 1e-12 else 1.0
    if op in _SMALLER_BETTER:
        return (value - threshold) / scale
    if op in _LARGER_BETTER:
        return (threshold - value) / scale
    if op == "==":
        return abs(value - threshold) / scale
    return None


def constant_gates(artifacts: list[dict[str, Any]]) -> set[str]:
    """Doors that give the same value in all specs: they do not order anything."""
    return {entry["gate"] for entry in gate_audit(artifacts) if entry["constant"]}


def closeness(artifact: dict[str, Any], ignore: set[str] | None = None) -> dict[str, Any]:
    """How many doors he passed and what was his smallest obstacle."""
    ignored = ignore or set()
    gates = {
        name: gate
        for name, gate in (artifact.get("gates") or {}).items()
        if isinstance(gate, dict) and name not in ignored
    }
    failed = {
        name: margin
        for name, margin in (
            (name, gate_margin(gate)) for name, gate in gates.items() if gate.get("pass") is False
        )
    }
    margins = {name: margin for name, margin in failed.items() if margin is not None}
    blocker = min(margins, key=lambda name: abs(margins[name])) if margins else None
    return {
        "passed": sum(1 for gate in gates.values() if gate.get("pass") is True),
        "measured": len(gates),
        "failed": len(failed),
        "blocker": blocker,
        "margin": margins.get(blocker) if blocker else None,
    }


def gate_audit(artifacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Doors that do not distinguish one spec from another.

    A door that gives the same value in all runs - or that does not pass
    none—does not inform: if it is also on the critical path, no spec
    can ever approve."""
    stats: dict[str, dict[str, Any]] = {}
    for artifact in artifacts:
        for name, gate in (artifact.get("gates") or {}).items():
            if not isinstance(gate, dict):
                continue
            entry = stats.setdefault(name, {"values": set(), "passes": 0, "total": 0})
            entry["total"] += 1
            entry["passes"] += 1 if gate.get("pass") is True else 0
            entry["values"].add(json.dumps(gate.get("value")))
    audit: list[dict[str, Any]] = []
    for name, entry in sorted(stats.items()):
        constant = len(entry["values"]) == 1 and entry["total"] > 1
        never = entry["passes"] == 0
        if not (constant or never):
            continue
        audit.append(
            {
                "gate": name,
                "constant": constant,
                "never_passes": never,
                "value": next(iter(entry["values"])) if constant else None,
                "specs": entry["total"],
            }
        )
    return audit


def ranking(
    artifacts: list[dict[str, Any]], ignore: set[str] | None = None
) -> list[dict[str, Any]]:
    """Sort by proximity to pass: fewer failed doors and minor obstacle."""
    rows: list[dict[str, Any]] = []
    for artifact in artifacts:
        metrics = (artifact.get("metrics") or {}).get("all") or {}
        row = {
            "id": _name(artifact.get("spec_id")),
            "version": str(artifact.get("version") or "0.0.0"),
            "family": _name(artifact.get("family") or "desconocida"),
            "timeframe": str((artifact.get("data") or {}).get("timeframe_signal") or "?"),
            "verdict": str(artifact.get("verdict") or "SIN VEREDICTO"),
            "pf_net": metrics.get("pf_net"),
            "trades": metrics.get("n"),
            **closeness(artifact, ignore),
        }
        rows.append(row)
    rows.sort(
        key=lambda row: (
            row["failed"],
            abs(row["margin"]) if row.get("margin") is not None else 9e9,
            -(row.get("pf_net") or 0.0),
        )
    )
    return rows


def grouped_ranking(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per family and frame: how many specs and which is the best of them.

    Without grouping, the podium is occupied by twenty variants of the same sweep, which are
    the same hypothesis told twenty times."""
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = (row["family"], row["timeframe"])
        group = groups.setdefault(
            key,
            {
                "family": row["family"],
                "timeframe": row["timeframe"],
                "specs": 0,
                "best": row,
            },
        )
        group["specs"] += 1
        best = group["best"]
        candidate = (row["failed"], abs(row["margin"]) if row.get("margin") is not None else 9e9)
        current = (best["failed"], abs(best["margin"]) if best.get("margin") is not None else 9e9)
        if candidate < current:
            group["best"] = row
    return sorted(
        groups.values(),
        key=lambda group: (
            group["best"]["failed"],
            abs(group["best"]["margin"]) if group["best"].get("margin") is not None else 9e9,
        ),
    )


def ranking_note(artifacts: list[dict[str, Any]]) -> str:
    ignored = constant_gates(artifacts)
    rows = ranking(artifacts, ignored)
    lines = [
        _frontmatter({"tipo": "ranking", "specs": len(rows), "tags": ["ranking"]}),
        "",
        "# Ranking by proximity",
        "",
        "> [!warning] It's a triage heuristic, not a probability",
        "> Sort by doors surpassed and, equally, by what was missing from the most",
        "> close in fraction of its threshold. Each door measures different things:",
        "> one is at 5% does not mean that it is easier to fix than another at",
        "> 40%. It helps you decide what to look at first. Index: [[index]].",
    ]
    if ignored:
        lines += [
            "",
            f"> [!note] Fuera del margen: {', '.join(sorted(ignored))}",
            "> They have the same value in all specs, so they do not order any: they",
            "> they count above as suspicious and not as an obstacle.",
        ]
    audit = gate_audit(artifacts)
    if audit:
        lines += ["", "> [!danger] Puertas que no discriminan"]
        for entry in audit:
            if entry["constant"]:
                lines.append(
                    f"> `{entry['gate']}` gives the same value ({entry['value']}) en las "
                    f"{entry['specs']} specs: no distingue nada."
                )
            else:
                lines.append(
                    f"> `{entry['gate']}`none of the{entry['specs']} specs."
                )
    lines += [
        "",
        "## Por familia y marco",
        "",
        "| family | frame | specs | better happened | obstacle | margin | the best |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for group in grouped_ranking(rows):
        best = group["best"]
        note = f"{best['id']}-v{best['version']}"
        lines.append(
            f"| {group['family']} | {group['timeframe']} | {group['specs']} | "
            f"{best['passed']}/{best['measured']} | {best['blocker'] or '—'} | "
            f"{_num(best['margin'], 3)} | [[{note}]] |"
        )
    lines += [
        "",
        "## The twenty closest",
        "",
        "| # | spec | frame | verdict | happened | failed | obstacle | margin |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for position, row in enumerate(rows[:20], start=1):
        note = f"{row['id']}-v{row['version']}"
        verdict = row["verdict"] or "SIN VEREDICTO"
        lines.append(
            f"| {position} | [[{note}]] | {row['timeframe']} | {verdict} | "
            f"{row['passed']}/{row['measured']} | {row['failed']} | "
            f"{row['blocker'] or '—'} | {_num(row['margin'], 3)} |"
        )
    return "\n".join(lines) + "\n"


def identity_path(artifact: dict[str, Any]) -> str:
    artifacts = artifact.get("artifacts") or {}
    return str(artifacts.get("spec_path") or "—")


def family_note(family: str, artifacts: list[dict[str, Any]]) -> tuple[str, str]:
    title = f"Familia - {family}"
    lines = [
        _frontmatter({"tipo": "familia", "family": family, "specs": len(artifacts), "tags": ["familia"]}),
        "",
        f"# {title}",
        "",
        f"{len(artifacts)}measured specifications. Index: [[index]].",
        "",
        "| spec | marco | veredicto | PF neto | operaciones |",
        "| --- | --- | --- | --- | --- |",
    ]
    for artifact in artifacts:
        note = f"{_name(artifact.get('spec_id'))}-v{artifact.get('version') or '0.0.0'}"
        metrics = (artifact.get("metrics") or {}).get("all") or {}
        lines.append(
            f"| [[{note}]] | {(artifact.get('data') or {}).get('timeframe_signal')} | "
            f"{artifact.get('verdict')} | {_num(metrics.get('pf_net'), 3)} | "
            f"{_num(metrics.get('n'))} |"
        )
    return title, "\n".join(lines) + "\n"


def frame_note(frame: str, artifacts: list[dict[str, Any]]) -> tuple[str, str]:
    title = f"Marco - {frame}"
    lines = [
        _frontmatter({"tipo": "marco", "timeframe": frame, "specs": len(artifacts), "tags": ["marco"]}),
        "",
        f"# {title}",
        "",
        f"{len(artifacts)}specifications measured in this framework. Index: [[index]].",
        "",
        "| spec | familia | veredicto | PF neto |",
        "| --- | --- | --- | --- |",
    ]
    for artifact in artifacts:
        note = f"{_name(artifact.get('spec_id'))}-v{artifact.get('version') or '0.0.0'}"
        metrics = (artifact.get("metrics") or {}).get("all") or {}
        lines.append(
            f"| [[{note}]] | {artifact.get('family')} | {artifact.get('verdict')} | "
            f"{_num(metrics.get('pf_net'), 3)} |"
        )
    return title, "\n".join(lines) + "\n"


def index_note(
    artifacts: list[dict[str, Any]],
    records: list[dict[str, Any]],
    days: list[str] | None = None,
) -> str:
    verdicts = Counter(str(artifact.get("verdict") or "SIN VEREDICTO") for artifact in artifacts)
    families = Counter(_name(artifact.get("family") or "desconocida") for artifact in artifacts)
    frames = Counter(str((artifact.get("data") or {}).get("timeframe_signal") or "?") for artifact in artifacts)
    lines = [
        _frontmatter({"tipo": "indice", "specs": len(artifacts), "corridas": len(records), "tags": ["indice"]}),
        "",
        "# Research report",
        "",
        "One note per engine device, grouped by family and by frame."
        "The figures come from the JSON of the engine: this vault does not calculate anything.",
        "",
        "## Veredictos",
        "",
        "| veredicto | specs |",
        "| --- | --- |",
    ]
    for verdict, count in sorted(verdicts.items()):
        lines.append(f"| {verdict} | {count} |")
    lines += ["", "## Familias", ""]
    for family, count in sorted(families.items()):
        lines.append(f"- [[Familia - {family}]] — {count} specs")
    lines += ["", "## Marcos", ""]
    for frame, count in sorted(frames.items()):
        lines.append(f"- [[Marco - {frame}]] — {count} specs")
    if artifacts:
        lines += ["", "## Ranking", "", "- [[Ranking]] — which spec is closest to passing and in which door"]
    if days:
        lines += ["", "## Log", ""]
        for day in days[-10:]:
            lines.append(f"- [[Bitacora - {day}]] — {len([r for r in records if str(r.get('ts') or '')[:10] == day])} corridas")
    lines += [
        "",
        "## Corridas",
        "",
        f"{len(records)} corridas en el ledger, "
        f"{sum(float(record.get('seconds') or 0) for record in records) / 60:.1f} min de motor.",
        "",
    ]
    return "\n".join(lines)


def bitacora_note(day: str, records: list[dict[str, Any]]) -> tuple[str, str]:
    title = f"Bitacora - {day}"
    lines = [
        _frontmatter({"tipo": "bitacora", "dia": day, "corridas": len(records), "tags": ["bitacora"]}),
        "",
        f"# {title}",
        "",
        "| spec | marco | veredicto | segundos |",
        "| --- | --- | --- | --- |",
    ]
    for record in records:
        lines.append(
            f"| {record.get('id')} | {record.get('timeframe')} | "
            f"{record.get('verdict') or 'sin veredicto'} | {_num(record.get('seconds'), 1)} |"
        )
    return title, "\n".join(lines) + "\n"


def _bitacora_days(records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    days: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        stamp = str(record.get("ts") or "")
        day = stamp[:10] if len(stamp) >= 10 else "sin-fecha"
        days.setdefault(day, []).append(record)
    return days


def write_vault(
    artifacts_dir: Path = ARTIFACTS,
    ledger: Path = LEDGER,
    out_dir: Path = VAULT,
) -> dict[str, int]:
    artifacts = read_artifacts(artifacts_dir)
    records = _read_ledger(ledger)
    files: dict[str, str] = {}

    by_family: dict[str, list[dict[str, Any]]] = {}
    by_frame: dict[str, list[dict[str, Any]]] = {}
    for artifact in artifacts:
        family = _name(artifact.get("family") or "desconocida")
        frame = str((artifact.get("data") or {}).get("timeframe_signal") or "?")
        by_family.setdefault(family, []).append(artifact)
        by_frame.setdefault(frame, []).append(artifact)
        title, body = spec_note(artifact)
        files[f"specs/{title}.md"] = body

    for family, group in by_family.items():
        title, body = family_note(family, group)
        files[f"Familias/{title}.md"] = body
    for frame, group in by_frame.items():
        title, body = frame_note(frame, group)
        files[f"Marcos/{title}.md"] = body
    days = _bitacora_days(records)
    for day, group in sorted(days.items()):
        title, body = bitacora_note(day, group)
        files[f"Bitacora/{title}.md"] = body
    if artifacts:
        files["Ranking.md"] = ranking_note(artifacts)
    files["index.md"] = index_note(artifacts, records, sorted(days))

    # The entire vault regenerates: a note from an artifact that no longer exists
    # it would be orphaned and the index would not link to it. Only the .md files that are
    # This bullfight he did not write; the rest (attachments) are respected.
    for path in out_dir.rglob("*.md"):
        if path.relative_to(out_dir).as_posix() not in files:
            path.unlink(missing_ok=True)

    for relative, body in files.items():
        path = out_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    links = sum(len(_LINK.findall(body)) for body in files.values())
    return {
        "notes": len(files),
        "specs": len(artifacts),
        "families": len(by_family),
        "frames": len(by_frame),
        "links": links,
    }


def lint_vault(out_dir: Path = VAULT) -> list[str]:
    """Lo que rompe un wiki cuando crece: enlaces muertos y notas sueltas."""
    notes = {path.stem.lower(): path for path in out_dir.rglob("*.md")}
    if not notes:
        return [f"empty vault:{out_dir}"]
    linked: set[str] = set()
    problems: list[str] = []
    for _stem, path in notes.items():
        text = path.read_text(encoding="utf-8")
        for target in _LINK.findall(text):
            key = target.strip().lower()
            if key not in notes:
                problems.append(f"enlace roto: [[{target}]] en {path.relative_to(out_dir)}")
            else:
                linked.add(key)
    for stem, path in notes.items():
        if stem != "index" and stem not in linked:
            problems.append(f"orphan note:{path.relative_to(out_dir)}")
    return problems
