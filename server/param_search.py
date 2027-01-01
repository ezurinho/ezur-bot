"""General train-only parameter search with one frozen out-of-sample judgment.

Freqtrade calls this hyperopt. The 0.39.0 walk-forward compared 2 values per
idea by hand; this module searches a wider space (grid or random) on the train
window only, freezes the candidate with the best train profit factor (net as
tie-break), runs it once on the test window and judges it with the same frozen
rule as the walk-forward: at least 40 trades, a profit factor of at least
1.335, a positive net and a profit factor above the frozen baseline.

The space is a plain dict of dotted parameter paths to choices or ranges, so a
round can search strategy, risk and portfolio knobs without code changes.
Results are cached per candidate and window under ``.build/param_search`` and
the summary is written to ``config/param-search.json``.

Run it with ``python -m server.param_search run --mode random --count 6``.
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from . import oos

ROOT = Path(__file__).resolve().parents[1]
RESULT_RELATIVE = Path("config") / "param-search.json"
CACHE_RELATIVE = Path(".build") / "param_search"
SECTIONS = ("strategy", "risk", "portfolio")

SPACE: dict[str, dict[str, Any]] = {
    "strategy.channel": {"choices": [20, 30, 40, 50]},
    "strategy.filter": {"choices": [100, 150, 200, 250]},
    "strategy.filter_slope_bars": {"choices": [5, 10, 15, 20]},
    "strategy.bbw_min": {"min": 1.0, "max": 5.0, "step": 0.5},
    "strategy.atr_pct_min": {"min": 0.0, "max": 1.0, "step": 0.1},
    "strategy.ma_sep_min": {"min": 0.0, "max": 1.0, "step": 0.1},
    "strategy.ma_sep_fast": {"choices": [20, 50]},
    "portfolio.vol_target": {"min": 0.25, "max": 0.55, "step": 0.05},
    "risk.max_cost_r": {"min": 0.02, "max": 0.25, "step": 0.01},
    "risk.no_trade_after_consecutive_losses": {"choices": [0, 2, 3]},
    "risk.loss_streak_cooldown_min": {"choices": [120, 240, 480]},
    "risk.max_daily_loss_pct": {"choices": [1.0, 1.5, 2.0]},
}

RULE: dict[str, Any] = {
    "train": {"start": oos.TRAIN_START.date().isoformat(), "end": oos.TRAIN_END.date().isoformat()},
    "test": {"start": oos.TEST_START.date().isoformat(), "end": oos.TEST_END.date().isoformat()},
    "accept_min_trades": oos.ACCEPT_MIN_TRADES,
    "accept_min_pf": oos.ACCEPT_MIN_PF,
    "must_beat_baseline": True,
    "must_be_positive_net": True,
    "choose_on": "best train profit factor, net as tie-break",
    "judge_once": True,
}

Progress = Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _result_path(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / RESULT_RELATIVE


def _cache_dir(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / CACHE_RELATIVE


def _section_and_name(path: str) -> tuple[str, str]:
    section, _, name = str(path).partition(".")
    if section not in SECTIONS or not name or "." in name:
        raise ValueError(f"unknown parameter path: {path!r}")
    return section, name


def _range_values(spec: dict[str, Any]) -> list[Any]:
    low = spec.get("min")
    high = spec.get("max")
    step = spec.get("step")
    if low is None or high is None or step is None or float(step) <= 0:
        raise ValueError(f"range needs min, max and a positive step: {spec!r}")
    integer = bool(spec.get("integer"))
    count = int(round((float(high) - float(low)) / float(step)))
    values: list[Any] = []
    for index in range(count + 1):
        value = float(low) + index * float(step)
        values.append(int(round(value)) if integer else round(value, 10))
    return values


def spec_values(spec: dict[str, Any]) -> list[Any]:
    if "choices" in spec:
        values = list(spec["choices"])
        if not values:
            raise ValueError("choices cannot be empty")
        return values
    return _range_values(spec)


def overrides_from_values(values: dict[str, Any]) -> dict[str, Any]:
    """Turn a dotted path -> value mapping into the override shape build_settings reads."""
    overrides: dict[str, Any] = {}
    for path, value in values.items():
        section, name = _section_and_name(path)
        overrides.setdefault(section, {})[name] = value
    return overrides


def grid_candidates(space: dict[str, dict[str, Any]], *, limit: int | None = None) -> list[dict[str, Any]]:
    """Every combination of the space, in a stable order, capped at `limit`."""
    paths = list(space)
    if not paths:
        return []
    value_lists = [spec_values(space[path]) for path in paths]
    out: list[dict[str, Any]] = []
    for combo in itertools.product(*value_lists):
        out.append(overrides_from_values(dict(zip(paths, combo, strict=True))))
        if limit is not None and len(out) >= limit:
            break
    return out


def random_candidates(
    space: dict[str, dict[str, Any]],
    count: int,
    *,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """`count` distinct random points of the space, deterministic for a seed."""
    if count <= 0:
        return []
    paths = list(space)
    if not paths:
        return []
    rng = random.Random(seed)
    value_lists = {path: spec_values(space[path]) for path in paths}
    total = 1
    for values in value_lists.values():
        total *= len(values)
    want = min(int(count), total)
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    attempts = 0
    while len(out) < want and attempts < want * 50 + 100:
        attempts += 1
        picked = {path: rng.choice(value_lists[path]) for path in paths}
        key = json.dumps(picked, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        out.append(overrides_from_values(picked))
    return out


def flat_values(overrides: dict[str, Any] | None) -> dict[str, Any]:
    """Flatten the override shape back into dotted path -> value."""
    out: dict[str, Any] = {}
    for section in SECTIONS:
        for name, value in ((overrides or {}).get(section) or {}).items():
            out[f"{section}.{name}"] = value
    return out


def neighbor_values(spec: dict[str, Any], value: Any) -> list[Any]:
    """The values next to `value` in the space: the step before and after."""
    values = spec_values(spec)
    if value not in values:
        return []
    index = values.index(value)
    out: list[Any] = []
    if index > 0:
        out.append(values[index - 1])
    if index + 1 < len(values):
        out.append(values[index + 1])
    return out


def refine_candidates(
    space: dict[str, dict[str, Any]],
    base_overrides: dict[str, Any],
    *,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """One-parameter moves around a candidate, walking the same space values."""
    base = flat_values(base_overrides)
    seen = {json.dumps(base, sort_keys=True)}
    out: list[dict[str, Any]] = []
    if limit is not None and limit <= 0:
        return out
    for path in space:
        if path not in base:
            continue
        for neighbor in neighbor_values(space[path], base[path]):
            picked = {**base, path: neighbor}
            key = json.dumps(picked, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            out.append(overrides_from_values(picked))
            if limit is not None and len(out) >= limit:
                return out
    return out


def build_candidates(
    space: dict[str, dict[str, Any]] | None = None,
    *,
    mode: str = "random",
    count: int = 6,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """The candidate list: grid (capped at count) or random (deterministic seed)."""
    chosen_space = space if space is not None else SPACE
    if mode == "grid":
        return grid_candidates(chosen_space, limit=count)
    if mode == "random":
        return random_candidates(chosen_space, count, seed=seed)
    raise ValueError(f"unknown search mode: {mode!r}")


def _shipped_cfg(profile_path: Path | None = None) -> dict[str, Any]:
    path = Path(profile_path) if profile_path is not None else ROOT / oos.SHIPPED_PROFILE
    return json.loads(path.read_text(encoding="utf-8"))


def _baseline_oos(
    root: Path | None = None,
    test_start: datetime | None = None,
    test_end: datetime | None = None,
) -> dict[str, Any]:
    """The frozen baseline for the test window: the full test block or its fold."""
    result = oos.load_result(root)
    if not isinstance(result, dict):
        return {}
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    test = ((result.get("window") or {}).get("test") or {}) if isinstance(result.get("window"), dict) else {}
    start = test_start.date().isoformat() if test_start is not None else str(test.get("start"))
    end = test_end.date().isoformat() if test_end is not None else str(test.get("end"))
    saved_start = test.get("start")
    saved_end = test.get("end")
    if (saved_start is None and saved_end is None) or (
        start == str(saved_start) and end == str(saved_end)
    ):
        block = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
        return dict(block)
    for fold in baseline.get("folds") or []:
        if not isinstance(fold, dict):
            continue
        if fold.get("from") == start and fold.get("to") == end:
            keys = (
                "trades", "wins", "losses", "win_rate", "profit_factor", "net",
                "fees", "funding", "max_drawdown", "max_drawdown_pct", "closed_max_drawdown",
            )
            return {key: fold.get(key) for key in keys}
    return {}


def run_parameter_search(
    *,
    space: dict[str, dict[str, Any]] | None = None,
    mode: str = "random",
    count: int = 6,
    seed: int = 42,
    refine: int = 4,
    folder: Path | None = None,
    profile_path: Path | None = None,
    root: Path | None = None,
    use_cache: bool = True,
    write: bool = True,
    progress: Progress = None,
    budget_s: float | None = None,
    train_start: datetime | None = None,
    train_end: datetime | None = None,
    test_start: datetime | None = None,
    test_end: datetime | None = None,
) -> dict[str, Any]:
    """Search the space on train only, then judge the frozen winner once on test.

    In ``serial`` mode a coarse random stage runs first, then one-parameter
    neighbor moves around the best coarse candidate are searched on the same
    train window; the best of both stages is frozen for the one test run.
    """
    started = time.time()
    chosen_space = copy.deepcopy(space if space is not None else SPACE)
    serial = mode == "serial"
    if serial:
        coarse = random_candidates(chosen_space, count, seed=seed)
        if not coarse:
            raise ValueError("the search space has no candidates")
        candidates = list(coarse)
    else:
        coarse = []
        candidates = build_candidates(chosen_space, mode=mode, count=count, seed=seed)
        if not candidates:
            raise ValueError("the search space has no candidates")
    base_cfg = _shipped_cfg(profile_path)
    symbols = list((base_cfg.get("portfolio") or {}).get("symbols") or [])
    train_from = train_start or oos.TRAIN_START
    train_to = train_end or oos.TRAIN_END
    test_from = test_start or oos.TEST_START
    test_to = test_end or oos.TEST_END
    baseline_oos = _baseline_oos(root, test_from, test_to)
    if not baseline_oos:
        raise ValueError(
            "no saved walk-forward baseline for this test window: run python -m server.oos run first"
        )
    cache = _cache_dir(root)
    cache.mkdir(parents=True, exist_ok=True)
    windows_done = 0
    run_seconds = 0.0
    ran_any = False

    def say(stage: str, detail: str) -> None:
        if progress is not None:
            progress(stage, detail)

    def run_one(label: str, overrides: dict[str, Any], settings: Any, start: datetime, end: datetime) -> dict[str, Any]:
        nonlocal windows_done, run_seconds, ran_any
        if budget_s is not None and ran_any and (budget_s <= 0 or run_seconds > budget_s):
            raise oos._BudgetReached(windows_done)
        block = oos.run_window(
            label, overrides, settings, start, end,
            folder=folder, cache_dir=cache, use_cache=use_cache, progress=progress,
            extra={"coins": symbols},
        )
        windows_done += 1
        if not block.get("cached"):
            ran_any = True
            run_seconds += float(block.get("elapsed_s") or 0.0)
        return block

    try:
        def run_candidates(items: list[dict[str, Any]], start_index: int, stage: str) -> list[dict[str, Any]]:
            rows: list[dict[str, Any]] = []
            for offset, overrides in enumerate(items):
                index = start_index + offset
                settings = oos.build_settings(base_cfg, overrides)
                block = run_one(f"search_g{index}_train", overrides, settings, train_from, train_to)
                rows.append(
                    {"index": index, "overrides": overrides, "metrics": block["metrics"], "stage": stage}
                )
            return rows

        train_rows: list[dict[str, Any]] = run_candidates(
            coarse if serial else candidates, 0, "coarse" if serial else mode
        )
        refine_rows: list[dict[str, Any]] = []
        refine_of: int | None = None
        if serial:
            best_coarse = oos.choose_on_train(train_rows)
            refine_of = int(best_coarse["index"])
            refine_count = max(0, int(refine))
            existing = {json.dumps(item, sort_keys=True) for item in candidates}
            refined = [
                item
                for item in refine_candidates(chosen_space, candidates[refine_of])
                if json.dumps(item, sort_keys=True) not in existing
            ][:refine_count]
            candidates = candidates + refined
            refine_rows = run_candidates(refined, len(candidates) - len(refined), "refine")
            train_rows.extend(refine_rows)
            say(
                "refine",
                f"around grid[{refine_of}]: {len(refined)} neighbor candidate(s)",
            )
        chosen = oos.choose_on_train(train_rows)
        chosen_index = int(chosen["index"])
        chosen_overrides = candidates[chosen_index]
        say("chosen", f"grid[{chosen_index}] on train: PF {chosen['metrics'].get('profit_factor')}")
        chosen_settings = oos.build_settings(base_cfg, chosen_overrides)
        test_block = run_one(
            f"search_g{chosen_index}_test", chosen_overrides, chosen_settings, test_from, test_to
        )
    except oos._BudgetReached as stop:
        say("budget", f"stopped after {stop.windows_done} windows; run again to continue")
        return {
            "incomplete": True,
            "windows_done": stop.windows_done,
            "elapsed_s": round(time.time() - started, 1),
        }

    test_metrics = test_block["metrics"]
    accepted, reason = oos.judge_idea(test_metrics, baseline_oos)
    result: dict[str, Any] = {
        "version": __version__,
        "generated_utc": _now_iso(),
        "kind": "train_only_search",
        "profile": oos.SHIPPED_PROFILE.as_posix(),
        "window": {
            "train": {"start": train_from.date().isoformat(), "end": train_to.date().isoformat()},
            "test": {"start": test_from.date().isoformat(), "end": test_to.date().isoformat()},
        },
        "symbols": symbols,
        "mode": mode,
        "seed": seed,
        "count": len(candidates),
        "coarse_count": len(coarse) if serial else len(candidates),
        "refine_count": len(refine_rows),
        "refine_of": refine_of,
        "refine": refine if serial else 0,
        "space": chosen_space,
        "rule": {**RULE, "train": {"start": train_from.date().isoformat(), "end": train_to.date().isoformat()}, "test": {"start": test_from.date().isoformat(), "end": test_to.date().isoformat()}},
        "baseline": {"oos": baseline_oos},
        "candidates": train_rows,
        "chosen_index": chosen_index,
        "chosen_overrides": chosen_overrides,
        "chosen_on": "train",
        "train": chosen["metrics"],
        "test": test_metrics,
        "folds": oos.fold_metrics(test_block["rows"]),
        "accepted": accepted,
        "verdict": "accepted" if accepted else "rejected",
        "reason": reason,
        "elapsed_s": round(time.time() - started, 1),
    }
    if write:
        path = _result_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        say("wrote", str(path))
    return result


def load_search(root: Path | None = None) -> dict[str, Any] | None:
    path = _result_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def check_search(result: dict[str, Any] | None) -> dict[str, Any]:
    """Validate a search result: train-only choice, one test judgment, consistent verdict."""
    if not isinstance(result, dict):
        return {"ok": False, "detail": "parameter search result missing or unreadable"}
    problems: list[str] = []
    if result.get("kind") != "train_only_search":
        problems.append("result is not a train-only search")
    window = result.get("window") if isinstance(result.get("window"), dict) else {}
    train = window.get("train") if isinstance(window.get("train"), dict) else {}
    test = window.get("test") if isinstance(window.get("test"), dict) else {}
    try:
        train_end = datetime.fromisoformat(str(train.get("end"))[:10])
        test_start = datetime.fromisoformat(str(test.get("start"))[:10])
        if train_end > test_start:
            problems.append(f"look-ahead: train ends {train_end.date()} after test starts {test_start.date()}")
    except ValueError:
        problems.append("window dates are missing or unreadable")
    candidates = result.get("candidates") if isinstance(result.get("candidates"), list) else []
    if not candidates:
        problems.append("no candidates in the result")
    for item in candidates:
        if not isinstance(item, dict):
            problems.append("candidate is not an object")
            continue
        problems.extend(oos._check_metrics(item.get("metrics"), f"candidate[{item.get('index')}].train"))
    chosen = result.get("chosen_index")
    if not isinstance(chosen, int) or not 0 <= chosen < len(candidates):
        problems.append("chosen_index out of range")
    elif isinstance(candidates[chosen], dict):
        if candidates[chosen].get("overrides") != result.get("chosen_overrides"):
            problems.append("chosen_overrides differs from the chosen candidate")
        if candidates[chosen].get("metrics") != result.get("train"):
            problems.append("train metrics differ from the chosen candidate")
    if result.get("chosen_on") != "train":
        problems.append("the candidate was not chosen on train")
    problems.extend(oos._check_metrics(result.get("test"), "test"))
    if not isinstance(result.get("folds"), list) or not result.get("folds"):
        problems.append("result misses the fold breakdown")
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    baseline_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    expected, reason = oos.judge_idea(result.get("test") or {}, baseline_oos)
    if bool(result.get("accepted")) != expected:
        problems.append(f"accepted={result.get('accepted')} but the rule says {expected}")
    expected_verdict = "accepted" if expected else "rejected"
    if result.get("verdict") != expected_verdict:
        problems.append(f"verdict {result.get('verdict')} differs from {expected_verdict}")
    if expected and result.get("reason") != reason:
        problems.append("reason does not match the rule")
    rule = result.get("rule") if isinstance(result.get("rule"), dict) else {}
    if rule.get("accept_min_trades") != oos.ACCEPT_MIN_TRADES or rule.get("accept_min_pf") != oos.ACCEPT_MIN_PF:
        problems.append("search rule targets differ from the paper gate")
    if rule.get("judge_once") is not True:
        problems.append("search rule is not judge-once")
    if result.get("mode") == "serial":
        coarse_count = result.get("coarse_count")
        refine_count = result.get("refine_count")
        refine_of = result.get("refine_of")
        if (
            not isinstance(coarse_count, int)
            or not isinstance(refine_count, int)
            or coarse_count < 1
            or refine_count < 0
        ):
            problems.append("serial search misses the coarse/refine counts")
        elif coarse_count + refine_count != len(candidates):
            problems.append("serial search counts do not match the candidates")
        elif not isinstance(refine_of, int) or not 0 <= refine_of < coarse_count:
            problems.append("serial search refine_of is out of range")
        elif all(isinstance(item, dict) for item in candidates):
            best_coarse = oos.choose_on_train(candidates[:coarse_count])
            if best_coarse.get("index") != refine_of:
                problems.append("serial search refined around a candidate that is not the best coarse one")
            base = flat_values(candidates[refine_of].get("overrides") or {})
            result_space = result.get("space") if isinstance(result.get("space"), dict) else SPACE
            for item in candidates[coarse_count:]:
                values = flat_values(item.get("overrides") or {})
                changed = [path for path in values if values.get(path) != base.get(path)]
                if set(values) != set(base) or len(changed) != 1:
                    problems.append("a serial refine candidate is not a one-parameter neighbor")
                    break
                spec = result_space.get(changed[0])
                if not isinstance(spec, dict) or values[changed[0]] not in spec_values(spec):
                    problems.append("a serial refine value is outside the space")
                    break
    if problems:
        return {"ok": False, "detail": "; ".join(problems[:6])}
    test_metrics = result.get("test") or {}
    return {
        "ok": True,
        "detail": (
            f"{len(candidates)} candidates searched on train; chosen grid[{chosen}] "
            f"PF {test_metrics.get('profit_factor')} over {test_metrics.get('trades')} trades on test "
            f"vs baseline {baseline_oos.get('profit_factor')} -> {expected_verdict}"
        ),
    }


def _print_search(result: dict[str, Any]) -> None:
    window = result.get("window") or {}
    print(
        f"parameter search {result.get('version')} · {result.get('mode')} · {result.get('count')} candidates"
        f" · train {window.get('train', {}).get('start')}..{window.get('train', {}).get('end')}"
        f" · test {window.get('test', {}).get('start')}..{window.get('test', {}).get('end')}"
    )
    for item in result.get("candidates") or []:
        metrics = item.get("metrics") or {}
        print(
            f"  grid[{item.get('index')}] train PF {metrics.get('profit_factor')} · net {metrics.get('net')}"
            f" · trades {metrics.get('trades')} · max DD {metrics.get('max_drawdown')} ({metrics.get('max_drawdown_pct')}%)"
        )
    test = result.get("test") or {}
    print(
        f"chosen grid[{result.get('chosen_index')}] on train: {json.dumps(result.get('chosen_overrides'))}"
    )
    print(
        f"test: PF {test.get('profit_factor')} · win {test.get('win_rate')} · net {test.get('net')}"
        f" · trades {test.get('trades')} · max DD {test.get('max_drawdown')} ({test.get('max_drawdown_pct')}%)"
        f" · fees {test.get('fees')} · funding {test.get('funding')}"
    )
    folds = result.get("folds") or []
    if folds:
        parts = [
            f"{fold['fold']}: PF {fold['profit_factor']} net {fold['net']} n {fold['trades']}"
            for fold in folds
        ]
        print("folds: " + " | ".join(parts))
    print(f"verdict: {result.get('verdict')} — {result.get('reason')}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m server.param_search",
        description="General train-only parameter search with one frozen out-of-sample judgment.",
    )
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="Run the search and write config/param-search.json.")
    run.add_argument(
        "--mode",
        choices=["random", "grid", "serial"],
        default="random",
        help="Search mode: random, grid or serial (coarse random then one-parameter refine moves).",
    )
    run.add_argument("--count", type=int, default=6, help="Number of coarse candidates.")
    run.add_argument("--seed", type=int, default=42, help="Random seed.")
    run.add_argument("--refine", type=int, default=4, help="Serial mode: number of refine neighbors.")
    run.add_argument("--json", action="store_true", help="Print the full result as JSON.")
    run.add_argument("--dry-run", action="store_true", help="Do not write the result file.")
    run.add_argument("--no-cache", action="store_true", help="Ignore the cached windows.")
    run.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    run.add_argument("--train-start", default=None, help="Train window start date (YYYY-MM-DD).")
    run.add_argument("--train-end", default=None, help="Train window end date (YYYY-MM-DD).")
    run.add_argument("--test-start", default=None, help="Test window start date (YYYY-MM-DD).")
    run.add_argument("--test-end", default=None, help="Test window end date (YYYY-MM-DD).")
    run.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help="Stop between windows after this many seconds; cached windows let the next run continue.",
    )
    show = sub.add_parser("show", help="Print the saved search table.")
    show.add_argument("--json", action="store_true", help="Print the saved result as JSON.")
    show.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root) if getattr(args, "root", None) else None
    if args.command == "run":
        def progress(stage: str, detail: str) -> None:
            print(f"[search] {stage}: {detail}", flush=True)

        try:
            def _day(value: str | None) -> datetime | None:
                if not value:
                    return None
                return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)

            result = run_parameter_search(
                mode=args.mode,
                count=args.count,
                seed=args.seed,
                refine=args.refine,
                root=root,
                train_start=_day(args.train_start),
                train_end=_day(args.train_end),
                test_start=_day(args.test_start),
                test_end=_day(args.test_end),
                use_cache=not args.no_cache,
                write=not args.dry_run,
                progress=None if args.json else progress,
                budget_s=args.budget_seconds,
            )
        except ValueError as error:
            print(f"search: {error}")
            return 1
        if result.get("incomplete"):
            print(
                f"search: budget reached after {result['windows_done']} windows"
                f" ({result['elapsed_s']}s); run again to continue",
                flush=True,
            )
            return 3
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_search(result)
            if args.dry_run:
                print("dry run: result file not written")
        return 0
    if args.command == "show":
        result = load_search(root)
        if result is None:
            print("search: no saved result; run `python -m server.param_search run`")
            return 1
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_search(result)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
