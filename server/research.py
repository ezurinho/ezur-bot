"""The bot's sole control over the strategy engine.

The engine lives in its own tree because it needs pandas and its own record: two
dependencies that should not go into the .exe. What comes together here is the command —
a single command, a single ledger, a single threshold contract:

    python -m server.research --once # the next pending specification
    python -m server.research --loop # keep searching while the bot runs
    python -m server.research --list # what is there and what has already been measured

Each run is left in `data/research/runs.jsonl` with the spec footprint, like this
that restarting the loop does not repeat what has already been measured."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from server.vault import lint_vault, write_vault

REPO_ROOT = Path(__file__).resolve().parent.parent
# The engine lives inside the repo; EZUR_RESEARCH_HOME still sends if it exists.
DEFAULT_HOME = REPO_ROOT / "research_engine"
LEDGER = Path("data/research/runs.jsonl")
GENERATED = Path("data/research/specs")
SPECS_DIR = Path("runner") / "specs"
RUNNER = Path("runner") / "run_strategy.py"

# Grids by parameter. Only what the spec declares in `params` is swept, like this
# that a spec without `N` does not receive a made-up `N`. `fast`/`slow` are not swept:
# any unordered combination would break the entry rule.
GRIDS: dict[str, list[float | int]] = {
    "N": [20, 40, 60],
    "z": [1.5, 2.0, 2.5],
    "atr_k": [1.2, 2.0, 3.0],
    "tp_r": [2.0, 4.0],
    "range_bars": [2, 4, 6],
}
SWEEPABLE = ("N", "z", "atr_k", "tp_r", "range_bars")


class ResearchUnavailable(RuntimeError):
    """The engine is not where expected, or the interpreter is missing."""


def research_home(explicit: str | Path | None = None) -> Path:
    candidates = [explicit, os.getenv("EZUR_RESEARCH_HOME"), DEFAULT_HOME]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if (path / RUNNER).is_file():
            return path
    raise ResearchUnavailable(
        "no encuentro runner/run_strategy.py; define EZUR_RESEARCH_HOME"
    )


def interpreter(home: Path) -> str:
    """The one with the engine venv does exist: it is the only one with pandas."""
    override = os.getenv("EZUR_RESEARCH_PYTHON")
    if override:
        return override
    candidates = [
        home / ".venv" / "Scripts" / "python.exe",
        home / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def doctor(home: Path) -> dict[str, Any]:
    """Read-only preflight for the bridge: engine, interpreter, pandas and specs.

    The most common failure is a runner that starts and dies on `import pandas`,
    which lands in the ledger as a 30-character stderr tail. This answers the
    question before a run spends an hour on it.
    """
    python = interpreter(home)
    report: dict[str, Any] = {
        "home": str(home),
        "interpreter": python,
        "pandas": None,
        "specs": len(spec_paths(home)),
        "error": None,
    }
    try:
        done = subprocess.run(
            [python, "-c", "import pandas; print(pandas.__version__)"],
            cwd=home,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report["error"] = str(exc)
        return report
    if done.returncode == 0:
        report["pandas"] = done.stdout.strip() or "ok"
    else:
        report["error"] = (done.stderr or "").strip()[-400:] or None
    return report


def spec_paths(home: Path, generated: Path | None = None) -> list[Path]:
    """Engine seeds + variants that the bot has written."""
    paths: list[Path] = []
    for directory in (home / SPECS_DIR, GENERATED if generated is None else generated):
        if directory.is_dir():
            paths.extend(directory.glob("*.json"))
    return sorted(paths, key=lambda path: path.stat().st_mtime)


def _slug(value: float | int) -> str:
    return str(value).replace(".", "-")


_TOKENS = {"N": "N", "z": "Z", "atr_k": "K", "tp_r": "TP", "range_bars": "R"}
ID_PATTERN = re.compile(r"^BTC-[A-Z0-9]+(-[A-Z0-9]+)*$")
LABEL_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,48}$")


# The seeds live beside the package in a checkout. A test or a caller can chdir
# elsewhere; the default must still point at the file that ships with the bot.
SEEDS_FILE = REPO_ROOT / "config" / "research_seeds.json"
if not SEEDS_FILE.is_file():
    SEEDS_FILE = Path("config") / "research_seeds.json"


def seed_blueprints(path: Path | str = SEEDS_FILE) -> list[dict[str, Any]]:
    """Candidate seeds are data: `server/` does not know any strategy.

    They go in a configuration file for the same reason as the thresholds: the
    Infrastructure should not name strategy concepts."""
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(document["seeds"])


def _base_template(home: Path) -> dict[str, Any]:
    """A real spec of the engine, to inherit risk, costs and validation."""
    preferred = home / SPECS_DIR / "btc-trend-1d-donchian-40.json"
    candidates = [preferred] if preferred.is_file() else sorted((home / SPECS_DIR).glob("*.json"))
    if not candidates:
        raise ResearchUnavailable(f"there are no specs in{home / SPECS_DIR}")
    return json.loads(candidates[0].read_text(encoding="utf-8"))


def seed_documents(
    template: dict[str, Any], blueprints: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """New seeds from a real spec: no inventing fields."""
    documents: list[dict[str, Any]] = []
    for blueprint in (seed_blueprints() if blueprints is None else blueprints):
        document = json.loads(json.dumps(template))
        document.update(
            id=blueprint["id"],
            name=blueprint["name"],
            label=blueprint["label"],
            family=blueprint["family"],
            hypothesis=blueprint["hypothesis"],
            timeframe_signal=blueprint["timeframe_signal"],
            version="1.0.0",
        )
        document.pop("parent_version", None)
        document.pop("expected", None)  # performance figures are never invented
        document["entry"] = {
            "rule": blueprint["rule"],
            "long": blueprint["long"],
            "short": blueprint["short"],
            "cooldown_bars": 0,
        }
        if blueprint.get("sessions"):
            document["entry"]["sessions"] = list(blueprint["sessions"])
        document["exit"] = blueprint["exit"]
        document["params"] = blueprint["params"]
        document["failure_modes"] = blueprint["failure_modes"]
        document["validation"] = {**document.get("validation", {}), "trials_declared": 1}
        documents.append(document)
    return documents


def variants(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Cartesian product of the parameters that the spec declares.

    The combination equal to the seed is discarded: it is already measured by definition."""
    params = spec.get("params") or {}
    keys = [key for key in SWEEPABLE if key in params]
    if not keys:
        return []
    base_id = str(spec.get("id") or "SPEC")
    tag = fingerprint(spec)[:4]
    out: list[dict[str, Any]] = []
    for combo in itertools.product(*(GRIDS[key] for key in keys)):
        if all(params[key] == value for key, value in zip(keys, combo, strict=True)):
            continue
        suffix = "-".join(
            f"{_TOKENS.get(key, key)}{_slug(value)}"
            for key, value in zip(keys, combo, strict=True)
        ).upper()
        document = json.loads(json.dumps(spec))
        document["params"] = {**params, **dict(zip(keys, combo, strict=True))}
        document["id"] = f"{base_id}-{suffix}-{tag.upper()}"
        document["label"] = f"{spec.get('label', base_id)}-{suffix}".lower()[:49]
        # `parent_version` is the only lineage field the scheme supports;
        # a made-up field causes the engine to reject the entire spec.
        version = str(spec.get("version") or "1.0.0")
        document["parent_version"] = version if re.fullmatch(r"\d+\.\d+\.\d+", version) else "1.0.0"
        out.append(document)
    # The more combinations are tested, the more is picked by chance: declaring
    # only those from the seed would tell half the story.
    for document in out:
        validation = document.get("validation")
        if isinstance(validation, dict):
            declared = int(validation.get("trials_declared") or 0)
            validation["trials_declared"] = max(declared, len(out) + 1)
    return out


def write_variants(
    specs: list[dict[str, Any]], directory: Path | str = GENERATED
) -> tuple[int, int]:
    """Write new variants; returns (written, already existing)."""
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    for spec in specs:
        name = f"{str(spec['id']).lower()}.json"
        path = target / name
        document = json.dumps(spec, indent=2, ensure_ascii=False)
        if path.exists():
            if path.read_text(encoding="utf-8") == document:
                skipped += 1
                continue
            # An old spec with a field that the schema no longer supports is fixed.
            path.write_text(document, encoding="utf-8")
            written += 1
            continue
        path.write_text(document, encoding="utf-8")
        written += 1
    return written, skipped


def fingerprint(spec: dict[str, Any]) -> str:
    canonical = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def load_ledger(path: Path | str = LEDGER) -> list[dict[str, Any]]:
    target = Path(path)
    if not target.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def measured(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Footprint → last good run. A bug does not mark the spec as a measure."""
    done: dict[str, dict[str, Any]] = {}
    for record in records:
        if record.get("verdict"):
            done[str(record.get("fingerprint"))] = record
    return done


def summarize(records: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, int]]:
    """Tell verdicts by family and frame: what the loop has found out."""
    groups: dict[tuple[str, str], dict[str, int]] = {}
    for record in records:
        key = (str(record.get("family") or "?"), str(record.get("timeframe") or "?"))
        group = groups.setdefault(
            key,
            {"total": 0, "APPROVED": 0, "REJECTED": 0, "INCONCLUSIVE": 0, "no verdict": 0},
        )
        group["total"] += 1
        verdict = record.get("verdict")
        if verdict in ("APPROVED", "REJECTED", "INCONCLUSIVE"):
            group[verdict] += 1
        else:
            group["no verdict"] += 1
    return groups


def _append(record: dict[str, Any], path: Path | str = LEDGER) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def pending(home: Path, records: list[dict[str, Any]]) -> list[Path]:
    done = measured(records)
    queue = []
    for path in spec_paths(home):
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if fingerprint(spec) not in done:
            queue.append(path)
    return queue


def _parse_verdict(output: str) -> str | None:
    for line in reversed(output.splitlines()):
        line = line.strip()
        if line.startswith("VERDICT "):
            return line.split(" ", 1)[1].strip() or None
    return None


def _artifact_path(out_dir: Path, spec: dict[str, Any]) -> Path:
    return Path(out_dir).resolve() / f"{spec.get('id')}-v{spec.get('version')}.json"


_MISSING = object()


def _artifact_stamp(path: Path) -> tuple[int, int] | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return (info.st_mtime_ns, info.st_size)


def _artifact_evidence(
    out_dir: Path,
    spec: dict[str, Any],
    started_at: float,
    before: Any = _MISSING,
) -> dict[str, Any]:
    """The verdict and traces are result data, not log lines.

    Reading them from JSON avoids depending on stdout arriving complete; the parsing of
    The `VERDICT` line is only a safety net for old devices.
    An artifact from another spec or prior to this run is not valid as evidence.

    The data and code fingerprints travel with the verdict because without them the
    ledger can't say what it was measured on, and two runs that look the same
    They are not: it is the same hole that left incomparable rows in MEASUREMENTS."""
    path = _artifact_path(out_dir, spec)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    canonical = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    declared = str((document.get("artifacts") or {}).get("spec_hash") or "")
    if declared:
        if declared.removeprefix("sha256:") != expected:
            return {}
    elif before is not _MISSING:
        # A run rewrites its artifact. One that was already there and kept the
        # same stamp is from an earlier run: on Windows the file time is rounded
        # to the clock tick and can look newer than started_at.
        if before is not None and _artifact_stamp(path) == before:
            return {}
    elif path.stat().st_mtime < started_at:
        return {}
    artifacts = document.get("artifacts") or {}
    evidence: dict[str, Any] = {
        "data_hash": artifacts.get("data_hash"),
        "code_sha": artifacts.get("code_sha"),
    }
    verdict = document.get("verdict")
    if isinstance(verdict, str) and verdict:
        evidence["verdict"] = verdict
    return evidence


def _verdict_from_artifact(
    out_dir: Path, spec: dict[str, Any], started_at: float
) -> str | None:
    return _artifact_evidence(out_dir, spec, started_at).get("verdict")


def run_spec(
    home: Path,
    python: str,
    spec: Path,
    *,
    out_dir: Path,
    timeout: float = 3600.0,
    validation: Path | None = None,
) -> dict[str, Any]:
    """Run a spec with the engine and return the log to the ledger."""
    started = time.time()
    # The runner runs with cwd in its tree: a path relative to the bot does not exist there.
    spec = Path(spec).resolve()
    spec_doc = json.loads(spec.read_text(encoding="utf-8"))
    artifact_before = _artifact_stamp(_artifact_path(out_dir, spec_doc))
    command = [
        python,
        str(RUNNER),
        "--spec",
        str(spec),
        "--out",
        str(Path(out_dir).resolve()),
    ]
    if validation is not None:
        # Without this the runner grabs the most recent cycle from the directory, which can
        # be that of another family: a foreign PBO judging this spec.
        command += ["--validation", str(Path(validation).resolve())]
    try:
        done = subprocess.run(
            command,
            cwd=home,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output, error, code = done.stdout, done.stderr, done.returncode
    except subprocess.TimeoutExpired as expired:
        output = (expired.stdout or "") if isinstance(expired.stdout, str) else ""
        error = f"timeout after {timeout:.0f}s"
        code = -9

    evidence: dict[str, Any] = {}
    verdict = None
    if code == 0:
        evidence = _artifact_evidence(out_dir, spec_doc, started, before=artifact_before)
        verdict = evidence.get("verdict") or _parse_verdict(output)
    requirements = spec_doc.get("data_requirements") or {}
    datasets = requirements.get("datasets") if isinstance(requirements, dict) else None
    return {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "spec": str(spec.relative_to(home)) if spec.is_relative_to(home) else str(spec),
        "id": spec_doc.get("id"),
        "family": spec_doc.get("family"),
        "timeframe": spec_doc.get("timeframe_signal"),
        "fingerprint": fingerprint(spec_doc),
        "datasets": datasets,
        "data_hash": evidence.get("data_hash"),
        "code_sha": evidence.get("code_sha"),
        "verdict": verdict,
        "returncode": code,
        "seconds": round(time.time() - started, 1),
        "validation": str(validation) if validation is not None else None,
        "error": (error or "").strip()[-800:] or None,
        "output": (output or "").strip()[-800:] or None,
    }


CYCLE_SCRIPT = Path("runner") / "selection_cycle.py"
CYCLES = Path("data/research/cycles")


def run_cycle(
    home: Path,
    python: str,
    spec: Path,
    *,
    axis: str = "N",
    cycle: str | None = None,
    timeout: float = 3600.0,
) -> dict[str, Any]:
    """It measures the selection cycle of a universe of variants of a base spec.

    The engine leaves PBO, DSR, MinBTL and WFA null on a loose run because they are
    properties of a *selection*, not a backtest. `selection_cycle`
    calculate over a universe of neighbors and write `runner/validation/<cycle>.json`;
    the runner consumes the most recent one, so the following runs already use it."""
    spec = Path(spec).resolve()
    name = cycle or f"CYCLE-BOT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    # The cycles live in the bot and are passed with `--validation`: write to the
    # engine directory would quietly change the verdict of other families.
    out_dir = CYCLES.resolve()
    command = [
        python,
        str(CYCLE_SCRIPT),
        "--spec",
        str(spec),
        "--param",
        axis,
        "--cycle",
        name,
        "--out",
        str(out_dir),
        "--quiet",
    ]
    started = time.time()
    try:
        done = subprocess.run(
            command,
            cwd=home,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output, error, code = done.stdout, done.stderr, done.returncode
    except subprocess.TimeoutExpired as expired:
        output = (expired.stdout or "") if isinstance(expired.stdout, str) else ""
        error = f"timeout after {timeout:.0f}s"
        code = -9

    path = out_dir / f"{name}.json"
    document: dict[str, Any] = {}
    if path.is_file():
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            document = {}
    return {
        "cycle": name,
        "path": str(path),
        "returncode": code,
        "seconds": round(time.time() - started, 1),
        "error": (error or "").strip()[-800:] or None,
        "output": (output or "").strip()[-800:] or None,
        "pbo": (document.get("pbo") or {}).get("pbo"),
        "dsr": (document.get("dsr") or {}).get("dsr"),
        "minbtl_years": (document.get("minbtl") or {}).get("minbtl_years"),
        "universe_size": (document.get("inputs") or {}).get("universe_size"),
    }


def spec_by_id(home: Path, ident: str) -> Path | None:
    """The spec of the queue whose `id` matches, so that it can be requested by name."""
    for path in spec_paths(home):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if document.get("id") == ident:
            return path
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Single bridge to the strategy engine"
    )
    parser.add_argument("--home", default=None, help="engine root (or EZUR_RESEARCH_HOME)")
    parser.add_argument("--seeds", action="store_true", help="create seeds from families that are not measured")
    parser.add_argument("--generate", action="store_true", help="create variants of the seed specs")
    parser.add_argument("--report", action="store_true", help="summarize the ledger by family and setting")
    parser.add_argument("--rank", action="store_true", help="which specs are closest to passing")
    parser.add_argument("--cycle", action="store_true", help="measures the selection cycle of a universe")
    parser.add_argument("--cycle-spec", default=None, help="spec base(id or path); by default the best in the ranking")
    parser.add_argument("--cycle-axis", default="N", help="axis swept around the base")
    parser.add_argument("--cycle-id", default=None, help="name of the cycle to write")
    parser.add_argument("--validation", default=None, help="validation cycle with which to measure")
    parser.add_argument("--vault", action="store_true", help="write Markdown vault with memory")
    parser.add_argument("--vault-lint", action="store_true", help="check broken links and orphaned notes")
    parser.add_argument("--vault-dir", default=None, help="where to write the vault")
    parser.add_argument("--list", action="store_true", help="specs and status, unexecuted")
    parser.add_argument("--doctor", action="store_true", help="check engine, interpreter and pandas")
    parser.add_argument("--once", action="store_true", help="execute the following slope")
    parser.add_argument("--loop", action="store_true", help="keep searching until --max-runs")
    parser.add_argument("--max-runs", type=int, default=0, help="0 = no limit")
    parser.add_argument("--cooldown", type=float, default=5.0, help="seconds between runs")
    parser.add_argument("--timeout", type=float, default=3600.0)
    parser.add_argument("--force", action="store_true", help="repeats specs already measured")
    parser.add_argument("--ledger", default=str(LEDGER))
    args = parser.parse_args(argv)

    try:
        home = research_home(args.home)
    except ResearchUnavailable as error:
        print(f"error:{error}", file=sys.stderr)
        return 2
    python = interpreter(home)
    ledger = Path(args.ledger)
    records = load_ledger(ledger)

    if args.doctor:
        report = doctor(home)
        print(f"engine: {report['home']}")
        print(f"interpreter:{report['interpreter']}")
        print(f"pandas: {report['pandas'] or 'NO'}")
        print(f"specs: {report['specs']} · ledger: {len(records)} registros")
        if report["error"]:
            print(f"error:{report['error']}", file=sys.stderr)
        return 0 if report["pandas"] else 1

    if args.seeds:
        documents = seed_documents(_base_template(home))
        written, skipped = write_variants(documents, home / SPECS_DIR)
        print(
            f"semillas: {written} nuevas, {skipped}They already existed ({len(documents)} propuestas)",
            flush=True,
        )
        return 0

    if args.generate:
        seeds = sorted((home / SPECS_DIR).glob("*.json"))
        created: list[dict[str, Any]] = []
        for path in seeds:
            try:
                created.extend(variants(json.loads(path.read_text(encoding="utf-8"))))
            except (OSError, json.JSONDecodeError):
                continue
        written, skipped = write_variants(created)
        print(
            f"variantes: {written} nuevas, {skipped}they already existed"
            f"({len(created)} calculadas de {len(seeds)} semillas)"
        )
        return 0

    if args.cycle:
        from server.vault import ARTIFACTS as ARTIFACTS_DIR
        from server.vault import constant_gates, ranking, read_artifacts

        base: Path | None = None
        if args.cycle_spec:
            candidate = Path(args.cycle_spec)
            base = candidate if candidate.is_file() else spec_by_id(home, args.cycle_spec)
        else:
            artifacts = read_artifacts(ARTIFACTS_DIR)
            rows = ranking(artifacts, constant_gates(artifacts))
            if rows:
                base = spec_by_id(home, rows[0]["id"])
        if base is None:
            print("I can't find the base spec; pass --cycle-spec with an id or a path", flush=True)
            return 1
        print(f"cycle over {base.name} sweeping {args.cycle_axis}...", flush=True)
        record = run_cycle(
            home, interpreter(home), base, axis=args.cycle_axis, cycle=args.cycle_id
        )
        if record["returncode"] != 0 or not record["universe_size"]:
            print(f"cycle failed (rc{record['returncode']}): {(record['error'] or '')[-400:]}")
            return 1
        print(
            f"cycle {record['cycle']}: {record['universe_size']} configurations, "
            f"PBO {record['pbo']}, DSR {record['dsr']}, "
            f"MinBTL {record['minbtl_years']}years ({record['seconds']:.0f}s)",
            flush=True,
        )
        print(f"written to {record['path']}", flush=True)
        print(
            "to measure with it: --once --validation" + record["path"],
            flush=True,
        )
        return 0

    if args.rank:
        from server.vault import ARTIFACTS as ARTIFACTS_DIR
        from server.vault import ranking, read_artifacts

        from server.vault import constant_gates, grouped_ranking

        artifacts = read_artifacts(ARTIFACTS_DIR)
        rows = ranking(artifacts, constant_gates(artifacts))
        if not rows:
            print(f"no artifacts in {ARTIFACTS_DIR}", flush=True)
            return 0
        print(
            f"{'family':<16} {'frame':<5} {'specs':>5} {'best':>7} {'blocker':<16} "
            f"{'margin':>7} best spec",
            flush=True,
        )
        ignored = constant_gates(artifacts)
        if ignored:
            print(f"constants outside the margin: {', '.join(sorted(ignored))}", flush=True)
        for group in grouped_ranking(rows):
            best = group["best"]
            margin = best["margin"]
            shown = f"{margin:+.3f}" if margin is not None else "—"
            print(
                f"{group['family'][:16]:<16} {group['timeframe']:<5} {group['specs']:>5} "
                f"{best['passed']}/{best['measured']:<4} {str(best['blocker'] or '—')[:16]:<16} "
                f"{shown:>7} {best['id'][:34]}",
                flush=True,
            )
        return 0

    if args.vault_lint:
        from server.vault import VAULT

        problems = lint_vault(Path(args.vault_dir or VAULT))
        for problem in problems:
            print(problem, flush=True)
        state = "ok" if not problems else "review"
        print(f"vault {state}: {len(problems)} problems", flush=True)
        return 1 if problems else 0

    if args.vault:
        from server.vault import VAULT

        target = Path(args.vault_dir or VAULT)
        summary = write_vault(out_dir=target)
        print(
            f"vault: {summary['notes']} notas, {summary['specs']} specs, "
            f"{summary['families']} families, {summary['frames']} frames, "
            f"{summary['links']} enlaces -> {target}",
            flush=True,
        )
        return 0

    if args.report:
        if not records:
            print(f"empty ledger:{ledger}")
            return 0
        groups = summarize(records)
        print(f"{'family':<12} {'frame':<5} {'total':>6} {'APPROVED':>9} {'REJECTED':>9} "
              f"{'INCONCLUSIVE':>13} {'failures':>9}")
        for (family, frame), group in sorted(groups.items()):
            print(
                f"{family:<12} {frame:<5} {group['total']:>6} {group['APPROVED']:>9} "
                f"{group['REJECTED']:>9} {group['INCONCLUSIVE']:>11} {group['no verdict']:>7}"
            )
        interesting = [
            record for record in records
            if record.get("verdict") in ("APPROVED", "INCONCLUSIVE")
        ]
        if interesting:
            print("\nnot rejected:")
            for record in interesting:
                print(f"  {record.get('id')} {record.get('timeframe')} -> {record.get('verdict')}")
        else:
            print("\nno spec has passed the filter yet")
        seconds = sum(float(record.get("seconds") or 0) for record in records)
        print(f"\n{len(records)} runs · {seconds/60:.1f} min of engine")
        return 0

    if args.list:
        done = measured(records)
        for path in spec_paths(home):
            spec = json.loads(path.read_text(encoding="utf-8"))
            record = done.get(fingerprint(spec))
            state = record["verdict"] if record else "pending"
            print(f"{spec.get('id', path.stem):<28} {spec.get('timeframe_signal', ''):<4} {state}")
        print(f"\nengine   {home}\npython   {python}\nledger   {ledger} ({len(records)} runs)")
        return 0

    if not (args.once or args.loop):
        parser.print_help()
        return 0

    out_dir = Path("data/research/artifacts")
    runs = 0
    failures = 0
    while True:
        queue = spec_paths(home) if args.force else pending(home, load_ledger(ledger))
        if not queue:
            print("nothing pending: all specs are measured")
            return 0
        record = run_spec(
            home,
            python,
            queue[0],
            out_dir=out_dir,
            timeout=args.timeout,
            validation=Path(args.validation) if args.validation else None,
        )
        _append(record, ledger)
        runs += 1
        if record["verdict"]:
            failures = 0
            print(
                f"{record['id']} {record['timeframe']} -> {record['verdict']}"
                f" ({record['seconds']:.0f}s)",
                flush=True,
            )
        else:
            failures += 1
            detail = (record["error"] or record["output"] or "").splitlines()
            print(
                f"{record['id']}failed (rc{record['returncode']}): "
                f"{detail[-1] if detail else 'no output'}",
                file=sys.stderr,
            )
            if failures >= 3:
                print("three failures in a row: stop instead of burning time in a loop", file=sys.stderr)
                return 1
        if args.once:
            return 0 if record["verdict"] else 1
        if args.max_runs and runs >= args.max_runs:
            return 0
        time.sleep(max(args.cooldown, 0.0))


if __name__ == "__main__":
    raise SystemExit(main())
