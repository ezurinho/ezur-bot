"""Nested walk-forward: base strategy params chosen inside each train window only.

The base channel_trend params in ``profiles/okx/config.json`` came from older
research on a 28-coin set. A walk-forward that keeps those params fixed cannot
say whether they would still be chosen without seeing the test years. This
nested evaluation re-chooses the base strategy params inside each train window
only and judges the frozen choice on the next unseen period:

* Folds: rolling two-year train, one-year test, with the train ending where the
  test starts (exclusive), so the choice never sees a test bar.
    2024: train 2022-01-01..2024-01-01, test 2024-01-01..2025-01-01
    2025: train 2023-01-01..2025-01-01, test 2025-01-01..2026-01-01
    2026: train 2024-01-01..2026-01-01, test 2026-01-01..2026-12-01
* Choice: the 4 pre-registered base-param candidates run on the train window
  only; the one with the best train profit factor (net as tie-break) is frozen.
* Judge: the frozen choice runs once on the test window and the frozen baseline
  profile runs on the same window. The same frozen rule as the walk-forward
  judges it: at least 40 trades, profit factor at least 1.335, positive net and
  profit factor above the baseline.
* Combined: the three nested test results are summed and judged with the same
  rule against the combined baseline. No profile change ships unless it passes;
  a rejected result leaves ``profiles/okx/config.json`` untouched.

Results are cached per window under ``.build/walk_forward_nested`` and the
summary is written to ``config/walk-forward-nested.json``.

Run it with ``python -m server.nested run``.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__
from . import oos

ROOT = Path(__file__).resolve().parents[1]
RESULT_RELATIVE = Path("config") / "walk-forward-nested.json"
CACHE_RELATIVE = Path(".build") / "walk_forward_nested"

NESTED_FOLDS: tuple[tuple[str, datetime, datetime, datetime, datetime], ...] = (
    (
        "2024",
        datetime(2022, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        datetime(2025, 1, 1, tzinfo=timezone.utc),
    ),
    (
        "2025",
        datetime(2023, 1, 1, tzinfo=timezone.utc),
        datetime(2025, 1, 1, tzinfo=timezone.utc),
        datetime(2025, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    ),
    (
        "2026",
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        oos.TEST_END,
    ),
)

NESTED_GRID: list[dict[str, Any]] = [
    {
        "id": "shipped_base",
        "overrides": {},
        "why": "The shipped base params as they are: channel 30, filter 200, slope 10, bandwidth 3.0, ATR 0.5, separation 0.5 at 50.",
    },
    {
        "id": "fast_channel",
        "overrides": {
            "strategy": {
                "channel": 20,
                "filter": 150,
                "filter_slope_bars": 10,
                "bbw_min": 3.0,
                "atr_pct_min": 0.5,
                "ma_sep_min": 0.5,
                "ma_sep_fast": 50,
            }
        },
        "why": "A faster, shorter channel and filter: channel 20, filter 150.",
    },
    {
        "id": "slow_wide",
        "overrides": {
            "strategy": {
                "channel": 40,
                "filter": 200,
                "filter_slope_bars": 20,
                "bbw_min": 2.0,
                "atr_pct_min": 0.9,
                "ma_sep_min": 0.3,
                "ma_sep_fast": 50,
            }
        },
        "why": "A slower channel with a wider trend filter and calmer volatility floors: channel 40, slope 20, bandwidth 2.0, ATR 0.9, separation 0.3.",
    },
    {
        "id": "loose_trend",
        "overrides": {
            "strategy": {
                "channel": 30,
                "filter": 200,
                "filter_slope_bars": 5,
                "bbw_min": 2.0,
                "atr_pct_min": 0.2,
                "ma_sep_min": 0.2,
                "ma_sep_fast": 20,
            }
        },
        "why": "Looser trend floors and a faster separation average: slope 5, bandwidth 2.0, ATR 0.2, separation 0.2 at 20.",
    },
]

NESTED_RULE: dict[str, Any] = {
    "accept_min_trades": oos.ACCEPT_MIN_TRADES,
    "accept_min_pf": oos.ACCEPT_MIN_PF,
    "must_beat_baseline": True,
    "must_be_positive_net": True,
    "choose_on": "best train profit factor, net as tie-break",
    "judge": (
        "same frozen rule as the walk-forward: at least 40 trades, PF at least 1.335, positive net "
        "and PF above the frozen baseline on the same test window; the combined test result across "
        "the folds is judged with the same rule against the combined baseline"
    ),
}

NESTED_NOTES = (
    "Each fold chooses the base strategy params on its own two-year train window only (best train profit factor, net as tie-break) and runs the frozen choice once on the next unseen period.",
    "The train window ends where the test window starts (exclusive), so the choice never sees a test bar.",
    "The frozen baseline profile runs on the same test window; the frozen rule needs at least 40 trades, PF at least 1.335, positive net and PF above the baseline.",
    "The combined test result across the three folds is judged with the same rule against the combined baseline; this is a validation only, so no profile change ships.",
    "The sealed holdout from 2026-12-01 stays closed: every test window ends at 2026-12-01 00:00 exclusive.",
)

Progress = Callable[[str, str], None] | None


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _result_path(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / RESULT_RELATIVE


def _cache_dir(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / CACHE_RELATIVE


def _public_grid() -> list[dict[str, Any]]:
    return [
        {"index": index, "id": item["id"], "overrides": item["overrides"], "why": item.get("why", "")}
        for index, item in enumerate(NESTED_GRID)
    ]


def _fold_block(
    label: str,
    train_start: datetime,
    train_end: datetime,
    test_start: datetime,
    test_end: datetime,
    *,
    chosen_index: int,
    grid_train: list[dict[str, Any]],
    test: dict[str, Any],
    baseline_test: dict[str, Any],
    accepted: bool,
    reason: str,
) -> dict[str, Any]:
    return {
        "fold": label,
        "train_window": {"start": train_start.date().isoformat(), "end": train_end.date().isoformat()},
        "test_window": {"start": test_start.date().isoformat(), "end": test_end.date().isoformat()},
        "chosen_index": chosen_index,
        "chosen_id": NESTED_GRID[chosen_index]["id"],
        "chosen_overrides": NESTED_GRID[chosen_index]["overrides"],
        "chosen_on": "train",
        "grid_train": grid_train,
        "train": grid_train[chosen_index]["metrics"],
        "test": test,
        "baseline_test": baseline_test,
        "accepted": accepted,
        "verdict": "accepted" if accepted else "rejected",
        "reason": reason,
    }


def run_nested(
    *,
    folder: Path | None = None,
    profile_path: Path | None = None,
    baseline_path: Path | None = None,
    root: Path | None = None,
    use_cache: bool = True,
    write: bool = True,
    progress: Progress = None,
    budget_s: float | None = None,
) -> dict[str, Any]:
    """Run the nested walk-forward and return the result.

    With ``budget_s`` the run stops between windows once the budget is spent and
    returns ``{"incomplete": True, "windows_done": n, ...}``; the cached windows
    let the next call continue where this one stopped.
    """
    started = time.time()
    base_cfg = oos.load_profile(Path(profile_path) if profile_path is not None else ROOT / oos.SHIPPED_PROFILE)
    baseline_cfg = oos.load_profile(
        Path(baseline_path) if baseline_path is not None else ROOT / oos.DEFAULT_PROFILE
    )
    symbols = list((base_cfg.get("portfolio") or {}).get("symbols") or [])
    cache = _cache_dir(root)
    cache.mkdir(parents=True, exist_ok=True)
    windows_done = 0
    run_seconds = 0.0
    ran_any = False

    def say(stage: str, detail: str) -> None:
        if progress is not None:
            progress(stage, detail)

    def run_one(
        label: str,
        overrides: dict[str, Any],
        settings: Any,
        start: datetime,
        end: datetime,
        fold: str,
    ) -> dict[str, Any]:
        nonlocal windows_done, run_seconds, ran_any
        if budget_s is not None and ran_any and (budget_s <= 0 or run_seconds > budget_s):
            raise oos._BudgetReached(windows_done)
        block = oos.run_window(
            label,
            overrides,
            settings,
            start,
            end,
            folder=folder,
            cache_dir=cache,
            use_cache=use_cache,
            progress=progress,
            extra={"coins": symbols, "fold": fold},
        )
        windows_done += 1
        if not block.get("cached"):
            ran_any = True
            run_seconds += float(block.get("elapsed_s") or 0.0)
        return block

    try:
        fold_blocks: list[dict[str, Any]] = []
        test_blocks: list[dict[str, Any]] = []
        baseline_blocks: list[dict[str, Any]] = []
        for label, train_start, train_end, test_start, test_end in NESTED_FOLDS:
            grid_train: list[dict[str, Any]] = []
            for index, candidate in enumerate(NESTED_GRID):
                settings = oos.build_settings(base_cfg, candidate["overrides"])
                block = run_one(
                    f"nested_{label}_g{index}_train",
                    candidate["overrides"],
                    settings,
                    train_start,
                    train_end,
                    label,
                )
                grid_train.append(
                    {
                        "index": index,
                        "id": candidate["id"],
                        "overrides": candidate["overrides"],
                        "metrics": block["metrics"],
                    }
                )
            chosen = oos.choose_on_train(grid_train)
            chosen_index = int(chosen["index"])
            chosen_overrides = NESTED_GRID[chosen_index]["overrides"]
            say(
                "chosen",
                f"fold {label}: grid[{chosen_index}] {NESTED_GRID[chosen_index]['id']} on train PF {chosen['metrics'].get('profit_factor')}",
            )
            chosen_settings = oos.build_settings(base_cfg, chosen_overrides)
            test = run_one(
                f"nested_{label}_chosen_test",
                chosen_overrides,
                chosen_settings,
                test_start,
                test_end,
                label,
            )
            baseline_settings = oos.build_settings(baseline_cfg, {})
            baseline_test = run_one(
                f"nested_{label}_baseline_test",
                {},
                baseline_settings,
                test_start,
                test_end,
                label,
            )
            fold_accepted, fold_reason = oos.judge_idea(test["metrics"], baseline_test["metrics"])
            fold_blocks.append(
                _fold_block(
                    label,
                    train_start,
                    train_end,
                    test_start,
                    test_end,
                    chosen_index=chosen_index,
                    grid_train=grid_train,
                    test=test["metrics"],
                    baseline_test=baseline_test["metrics"],
                    accepted=fold_accepted,
                    reason=fold_reason,
                )
            )
            test_blocks.append(test)
            baseline_blocks.append(baseline_test)
            say(
                "fold",
                f"{label}: nested PF {test['metrics'].get('profit_factor')} vs baseline {baseline_test['metrics'].get('profit_factor')} -> {'accepted' if fold_accepted else 'rejected'}",
            )
    except oos._BudgetReached as stop:
        say("budget", f"stopped after {stop.windows_done} windows; run again to continue")
        return {
            "incomplete": True,
            "windows_done": stop.windows_done,
            "elapsed_s": round(time.time() - started, 1),
        }

    nested_oos = oos.combine_holdout_blocks(test_blocks)
    baseline_oos = oos.combine_holdout_blocks(baseline_blocks)
    accepted, reason = oos.judge_idea(nested_oos, baseline_oos)
    baseline_folds = [
        oos._holdout_fold_block(label, test_start, test_end, block)
        for (label, _, _, test_start, test_end), block in zip(NESTED_FOLDS, baseline_blocks, strict=True)
    ]
    execution = base_cfg.get("execution") or {}
    costs = {
        "fee_taker_bps": execution.get("fee_taker_bps"),
        "slippage_ticks": execution.get("slippage_ticks"),
        "half_spread_bps": execution.get("half_spread_bps"),
        "funding": execution.get("funding"),
        "funding_files": sorted((execution.get("funding_files") or {}).keys()),
        "funding_note": "shipped funding CSVs for BTC, ETH, SOL and XRP; a coin without a file pays no funding",
    }
    result: dict[str, Any] = {
        "version": __version__,
        "generated_utc": _now_iso(),
        "kind": "nested_walk_forward",
        "profile": oos.SHIPPED_PROFILE.as_posix(),
        "baseline_profile": oos.DEFAULT_PROFILE.as_posix(),
        "symbols": symbols,
        "data_dir": "data/okx",
        "costs": costs,
        "window": {"folds": [label for label, _, _, _, _ in NESTED_FOLDS]},
        "grid": _public_grid(),
        "rule": NESTED_RULE,
        "notes": list(NESTED_NOTES),
        "baseline": {"profile": oos.DEFAULT_PROFILE.as_posix(), "oos": baseline_oos, "folds": baseline_folds},
        "folds": fold_blocks,
        "nested": {
            "oos": nested_oos,
            "folds_passed": sum(1 for fold in fold_blocks if fold["accepted"]),
            "folds_total": len(fold_blocks),
        },
        "accepted": accepted,
        "verdict": "accepted" if accepted else "rejected",
        "reason": reason,
        "profile_change": False,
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


def load_nested(root: Path | None = None) -> dict[str, Any] | None:
    path = _result_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _window_date(block: Any, key: str, edge: str) -> datetime:
    window = block.get(key) if isinstance(block, dict) else None
    if not isinstance(window, dict) or window.get(edge) is None:
        raise ValueError(f"missing {key}.{edge}")
    return datetime.fromisoformat(str(window[edge])[:10]).replace(tzinfo=timezone.utc)


def check_nested(result: dict[str, Any] | None) -> dict[str, Any]:
    """Validate a nested result: train-only choice, no leakage, consistent verdict."""
    if not isinstance(result, dict):
        return {"ok": False, "detail": "nested walk-forward result missing or unreadable"}
    problems: list[str] = []
    if result.get("kind") != "nested_walk_forward":
        problems.append("result is not a nested walk-forward")
    expected_labels = [label for label, _, _, _, _ in NESTED_FOLDS]
    window = result.get("window") if isinstance(result.get("window"), dict) else {}
    if (window.get("folds") or []) != expected_labels:
        problems.append("nested folds differ from the three yearly folds")
    expected_grid = _public_grid()
    grid = result.get("grid") if isinstance(result.get("grid"), list) else []
    if grid != expected_grid:
        problems.append("nested grid differs from the pre-registered grid")
    folds = result.get("folds") if isinstance(result.get("folds"), list) else []
    labels = [fold.get("fold") for fold in folds if isinstance(fold, dict)]
    if labels != expected_labels:
        problems.append("nested folds are incomplete")
    accepted_folds = 0
    for index, fold in enumerate(folds):
        if not isinstance(fold, dict):
            problems.append("fold is not an object")
            continue
        label = str(fold.get("fold") or "?")
        try:
            train_end = _window_date(fold, "train_window", "end")
            test_start = _window_date(fold, "test_window", "start")
            test_end = _window_date(fold, "test_window", "end")
            if train_end > test_start:
                problems.append(f"look-ahead: fold {label} train ends {train_end.date()} after test starts {test_start.date()}")
            if test_end > oos.HOLDOUT_END:
                problems.append(f"fold {label} test ends {test_end.date()} after {oos.HOLDOUT_END.date()}")
            if index < len(NESTED_FOLDS):
                expected = NESTED_FOLDS[index]
                if (
                    train_end != expected[2]
                    or test_start != expected[3]
                    or test_end != expected[4]
                ):
                    problems.append(f"fold {label} windows differ from the registered windows")
        except ValueError as error:
            problems.append(f"fold {label} window unreadable: {error}")
        grid_train = fold.get("grid_train") if isinstance(fold.get("grid_train"), list) else []
        if [item.get("index") for item in grid_train if isinstance(item, dict)] != list(range(len(NESTED_GRID))):
            problems.append(f"fold {label} grid_train is incomplete")
            continue
        for item in grid_train:
            problems.extend(oos._check_metrics(item.get("metrics"), f"fold {label} grid[{item.get('index')}]"))
        chosen_index = fold.get("chosen_index")
        if not isinstance(chosen_index, int) or not 0 <= chosen_index < len(NESTED_GRID):
            problems.append(f"fold {label} chosen_index out of range")
            continue
        if fold.get("chosen_on") != "train":
            problems.append(f"fold {label} was not chosen on train")
        if fold.get("chosen_overrides") != NESTED_GRID[chosen_index]["overrides"]:
            problems.append(f"fold {label} chosen_overrides differ from the grid")
        expected_chosen = oos.choose_on_train(grid_train)
        if expected_chosen.get("index") != chosen_index:
            problems.append(f"fold {label} chosen_index is not the best train candidate")
        problems.extend(oos._check_metrics(fold.get("train"), f"fold {label} train"))
        if fold.get("train") != grid_train[chosen_index]["metrics"]:
            problems.append(f"fold {label} train metrics differ from the chosen grid entry")
        problems.extend(oos._check_metrics(fold.get("test"), f"fold {label} test"))
        problems.extend(oos._check_metrics(fold.get("baseline_test"), f"fold {label} baseline_test"))
        expected_accepted, expected_reason = oos.judge_idea(fold.get("test") or {}, fold.get("baseline_test") or {})
        if bool(fold.get("accepted")) != expected_accepted:
            problems.append(f"fold {label} accepted={fold.get('accepted')} but the rule says {expected_accepted}")
        if expected_accepted and fold.get("reason") != expected_reason:
            problems.append(f"fold {label} reason does not match the rule")
        if expected_accepted:
            accepted_folds += 1
    nested = result.get("nested") if isinstance(result.get("nested"), dict) else {}
    nested_oos = nested.get("oos") if isinstance(nested.get("oos"), dict) else {}
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    baseline_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    problems.extend(oos._check_metrics(nested_oos, "nested.oos"))
    problems.extend(oos._check_metrics(baseline_oos, "baseline.oos"))
    if nested.get("folds_total") != len(NESTED_FOLDS):
        problems.append("nested folds_total differs from the three folds")
    if nested.get("folds_passed") != accepted_folds:
        problems.append("nested folds_passed differs from the folds")
    expected, _ = oos.judge_idea(nested_oos, baseline_oos)
    if bool(result.get("accepted")) != expected:
        problems.append(f"accepted={result.get('accepted')} but the rule says {expected}")
    expected_verdict = "accepted" if expected else "rejected"
    if result.get("verdict") != expected_verdict:
        problems.append(f"verdict {result.get('verdict')} differs from {expected_verdict}")
    if result.get("profile_change") is not False:
        problems.append("a rejected validation must not change the profile")
    rule = result.get("rule") if isinstance(result.get("rule"), dict) else {}
    if rule.get("accept_min_trades") != oos.ACCEPT_MIN_TRADES or rule.get("accept_min_pf") != oos.ACCEPT_MIN_PF:
        problems.append("nested rule targets differ from the paper gate")
    if problems:
        return {"ok": False, "detail": "; ".join(problems[:6])}
    return {
        "ok": True,
        "detail": (
            f"nested walk-forward on {len(folds)} folds: PF {nested_oos.get('profit_factor')} over "
            f"{nested_oos.get('trades')} trades vs baseline PF {baseline_oos.get('profit_factor')} "
            f"({accepted_folds}/{len(folds)} folds passed) -> {expected_verdict}"
        ),
    }


def _print_nested(result: dict[str, Any]) -> None:
    print(
        f"nested walk-forward {result.get('version')} · {len(result.get('symbols') or [])} coins"
        f" · folds {', '.join(result.get('window', {}).get('folds') or [])}"
        f" · {len(result.get('grid') or [])} base-param candidates"
    )

    def line(label: str, metrics: dict[str, Any]) -> str:
        pf = metrics.get("profit_factor")
        wr = metrics.get("win_rate")
        win = f"{wr * 100:.1f}%" if isinstance(wr, (int, float)) else "n/a"
        return (
            f"{label:<16} PF {str(pf):>6} · win {win:>6}"
            f" · net {metrics.get('net'):>10} · trades {metrics.get('trades'):>4}"
            f" · max DD {metrics.get('max_drawdown')} ({metrics.get('max_drawdown_pct')}%)"
            f" · fees {metrics.get('fees')} · funding {metrics.get('funding')}"
        )

    for fold in result.get("folds") or []:
        print(
            f"fold {fold['fold']} · train {fold['train_window']['start']}..{fold['train_window']['end']}"
            f" · test {fold['test_window']['start']}..{fold['test_window']['end']}"
            f" · chose grid[{fold['chosen_index']}] {fold.get('chosen_id')} on train"
        )
        print("    " + line("nested test", fold.get("test") or {}))
        print("    " + line("baseline test", fold.get("baseline_test") or {}))
        print(f"    {fold.get('verdict')}: {fold.get('reason')}")
    nested = result.get("nested") or {}
    baseline = result.get("baseline") or {}
    print(line("nested OOS", nested.get("oos") or {}))
    print(line("baseline OOS", baseline.get("oos") or {}))
    print(
        f"folds passed: {nested.get('folds_passed')}/{nested.get('folds_total')}"
        f" · verdict: {result.get('verdict')} — {result.get('reason')}"
    )
    for note in result.get("notes") or []:
        print(f"note: {note}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m server.nested",
        description="Nested walk-forward: base strategy params chosen inside each train window only.",
    )
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="Run the nested walk-forward and write config/walk-forward-nested.json.")
    run.add_argument("--json", action="store_true", help="Print the full result as JSON.")
    run.add_argument("--dry-run", action="store_true", help="Do not write the result file.")
    run.add_argument("--no-cache", action="store_true", help="Ignore the cached windows.")
    run.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    run.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help="Stop between windows after this many seconds; cached windows let the next run continue.",
    )
    show = sub.add_parser("show", help="Print the saved nested walk-forward table.")
    show.add_argument("--json", action="store_true", help="Print the saved result as JSON.")
    show.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root) if getattr(args, "root", None) else None
    if args.command == "run":
        def progress(stage: str, detail: str) -> None:
            print(f"[nested] {stage}: {detail}", flush=True)

        result = run_nested(
            root=root,
            use_cache=not args.no_cache,
            write=not args.dry_run,
            progress=None if args.json else progress,
            budget_s=args.budget_seconds,
        )
        if result.get("incomplete"):
            print(
                f"nested: budget reached after {result['windows_done']} windows"
                f" ({result['elapsed_s']}s); run again to continue",
                flush=True,
            )
            return 3
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_nested(result)
            if args.dry_run:
                print("dry run: result file not written")
        return 0
    if args.command == "show":
        result = load_nested(root)
        if result is None:
            print("nested: no saved result; run `python -m server.nested run`")
            return 1
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_nested(result)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
