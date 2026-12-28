"""Latest research round summary for the dashboard.

Reads the newest ``docs/research/round-*-report.json`` and returns a small
block: what was tested, what passed, the baseline and the decision. Research
is in-sample: the forward paper test stays the gate.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .paths import app_dir, bundle_dir

REPORT_PATTERN = re.compile(r"^round-(\d+(?:\.\d+)*)-report\.json$")
NOTE = "In-sample research, not a promise. The forward test stays the gate."


def _version(path: Path) -> tuple[int, ...]:
    match = REPORT_PATTERN.match(path.name)
    if match is None:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def report_path() -> Path | None:
    """The newest research report, from the bundle or the repo."""
    candidates: list[Path] = []
    for base in (bundle_dir(), app_dir()):
        folder = base / "docs" / "research"
        if not folder.is_dir():
            continue
        for path in folder.glob("round-*-report.json"):
            if REPORT_PATTERN.match(path.name) and path not in candidates:
                candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda path: (_version(path), path.stat().st_mtime))


def _summary(item: dict[str, Any]) -> dict[str, Any]:
    summary = item.get("summary") or {}
    return {
        "trades": int(summary.get("trades", 0)),
        "profit_factor": round(float(summary.get("profit_factor", 0.0)), 3),
        "win_rate": round(float(summary.get("win_rate", 0.0)), 4),
        "net": round(float(summary.get("pnl_net", 0.0)), 2),
        "max_drawdown_pct": round(float(summary.get("max_drawdown_peak_pct", 0.0)), 2),
        "marked_max_drawdown_pct": round(float(summary.get("marked_max_drawdown_peak_pct", 0.0)), 2),
        "losing_years": [int(year) for year in (summary.get("losing_years") or [])],
    }


def _ideas(items: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name, item in items.items():
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "name": name,
                "passes": bool(item.get("passes")),
                "cagr7": round(float(item.get("cagr7", 0.0)), 2),
                "why": str(item.get("why") or ""),
            }
        )
    return out


def _proposals(items: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return out
    for item in items:
        if not isinstance(item, dict):
            continue
        result = item.get("result") if isinstance(item.get("result"), dict) else {}
        stage = result.get("base_28") or result.get("active_8") or {}
        if not isinstance(stage, dict):
            stage = {}
        out.append(
            {
                "name": str(item.get("name") or ""),
                "passes": bool(result.get("passes")),
                "cagr7": round(float(stage.get("cagr7") or 0.0), 2),
                "why": str(result.get("why") or ""),
                "family": str(item.get("family") or ""),
                "source": str(item.get("source") or ""),
            }
        )
    return out


def summarize(report: dict[str, Any], source: str) -> dict[str, Any]:
    """Turn a full research report into the small dashboard block."""
    rules = _ideas(report.get("rules") or {})
    strategy = _ideas(report.get("strategy") or {})
    proposals = _proposals(report.get("proposals"))
    crowd = _ideas(report.get("crowd") or {})
    overlay = _ideas(report.get("overlay") or {})
    day = _ideas(report.get("day") or {})
    hour = _ideas(report.get("hour") or {})
    breadth = _ideas(report.get("breadth") or {})
    ethbtc = _ideas(report.get("ethbtc") or {})
    regime = _ideas(report.get("regime") or {})
    month = _ideas(report.get("month") or {})
    vol = _ideas(report.get("vol") or {})
    sentiment = _ideas(report.get("sentiment") or {})
    onchain = _ideas(report.get("onchain") or {})
    timeframe = _ideas(report.get("timeframe") or {})
    combo = _ideas(report.get("combo") or {})
    baseline = report.get("baseline") or {}
    chosen = report.get("chosen") or {}
    decision = report.get("decision") or {}
    hypotheses = report.get("hypotheses") or {}
    engine = report.get("engine") or {}
    monte_carlo = report.get("monte_carlo") or None
    families = (
        rules + strategy + proposals + crowd + overlay + day + hour + breadth + ethbtc + regime + month + vol + sentiment + onchain + timeframe + combo
    )
    tested = len(families)
    passed = sum(1 for item in families if item["passes"])
    engine_match = bool(engine) and all(bool((item or {}).get("match", {}).get("accepted")) for item in engine.values())
    mc_block = None
    if isinstance(monte_carlo, dict) and monte_carlo.get("return_pct"):
        mc_block = {
            "runs": int(monte_carlo.get("runs", 0)),
            "median_return_pct": round(float(monte_carlo["return_pct"].get("median", 0.0)), 2),
            "median_max_drawdown_pct": round(float((monte_carlo.get("max_drawdown_pct") or {}).get("median", 0.0)), 2),
            "chance_losing_year": round(float(monte_carlo.get("chance_losing_year", 0.0)), 3),
            "chance_ruin": round(float(monte_carlo.get("chance_ruin", 0.0)), 3),
        }
    labels = report.get("labels") or {}
    label_block = {
        "rules": str(labels.get("rules") or "coin rules"),
        "strategy": str(labels.get("strategy") or "strategy variants"),
    }
    hypotheses_block = {
        "rules": int(hypotheses.get("rules", len(rules))),
        "strategy": int(hypotheses.get("strategy", len(strategy))),
    }
    if proposals or "proposals" in hypotheses or "proposals" in labels:
        hypotheses_block["proposals"] = int(hypotheses.get("proposals", len(proposals)))
        label_block["proposals"] = str(labels.get("proposals") or "agent proposals")
    if "ensemble" in hypotheses or "ensemble" in labels:
        hypotheses_block["ensemble"] = int(hypotheses.get("ensemble", 0))
        label_block["ensemble"] = str(labels.get("ensemble") or "channel ensemble variants")
    if crowd or "crowd" in hypotheses or "crowd" in labels:
        hypotheses_block["crowd"] = int(hypotheses.get("crowd", len(crowd)))
        label_block["crowd"] = str(labels.get("crowd") or "funding crowding filters")
    if overlay or "overlay" in hypotheses or "overlay" in labels:
        hypotheses_block["overlay"] = int(hypotheses.get("overlay", len(overlay)))
        label_block["overlay"] = str(labels.get("overlay") or "market de-risk overlays")
    if day or "day" in hypotheses or "day" in labels:
        hypotheses_block["day"] = int(hypotheses.get("day", len(day)))
        label_block["day"] = str(labels.get("day") or "day-of-week entry filters")
    if hour or "hour" in hypotheses or "hour" in labels:
        hypotheses_block["hour"] = int(hypotheses.get("hour", len(hour)))
        label_block["hour"] = str(labels.get("hour") or "hour-of-day entry filters")
    if breadth or "breadth" in hypotheses or "breadth" in labels:
        hypotheses_block["breadth"] = int(hypotheses.get("breadth", len(breadth)))
        label_block["breadth"] = str(labels.get("breadth") or "market breadth filters")
    if ethbtc or "ethbtc" in hypotheses or "ethbtc" in labels:
        hypotheses_block["ethbtc"] = int(hypotheses.get("ethbtc", len(ethbtc)))
        label_block["ethbtc"] = str(labels.get("ethbtc") or "ETH/BTC regime filters")
    if regime or "regime" in hypotheses or "regime" in labels:
        hypotheses_block["regime"] = int(hypotheses.get("regime", len(regime)))
        label_block["regime"] = str(labels.get("regime") or "regime risk scaling variants")
    if month or "month" in hypotheses or "month" in labels:
        hypotheses_block["month"] = int(hypotheses.get("month", len(month)))
        label_block["month"] = str(labels.get("month") or "month-of-year entry filters")
    if vol or "vol" in hypotheses or "vol" in labels:
        hypotheses_block["vol"] = int(hypotheses.get("vol", len(vol)))
        label_block["vol"] = str(labels.get("vol") or "Bitcoin volatility regime filters")
    if sentiment or "sentiment" in hypotheses or "sentiment" in labels:
        hypotheses_block["sentiment"] = int(hypotheses.get("sentiment", len(sentiment)))
        label_block["sentiment"] = str(labels.get("sentiment") or "Fear & Greed filters")
    if onchain or "onchain" in hypotheses or "onchain" in labels:
        hypotheses_block["onchain"] = int(hypotheses.get("onchain", len(onchain)))
        label_block["onchain"] = str(labels.get("onchain") or "on-chain filters")
    if timeframe or "timeframe" in hypotheses or "timeframe" in labels:
        hypotheses_block["timeframe"] = int(hypotheses.get("timeframe", len(timeframe)))
        label_block["timeframe"] = str(labels.get("timeframe") or "timeframe variants")
    if combo or "combo" in hypotheses or "combo" in labels:
        hypotheses_block["combo"] = int(hypotheses.get("combo", len(combo)))
        label_block["combo"] = str(labels.get("combo") or "combinations")
    construction = chosen.get("params") if isinstance(chosen.get("params"), dict) else {}
    brake = chosen.get("brake") if isinstance(chosen.get("brake"), dict) else {}
    risk_block = None
    if construction:
        risk_block = {
            "risk_pct": round(float(construction.get("risk_pct", 0.0)), 3),
            "max_concurrent": int(construction.get("max_concurrent", 0)),
            "max_open_risk_pct": round(float(construction.get("max_open_risk_pct", 0.0)), 3),
            "max_correlation": round(float(construction.get("max_correlation", 0.0) or 0.0), 3),
            "short_weight": round(float(construction.get("short_weight", 1.0)), 3),
            "vol_target": round(float(construction["vol_target"]), 3) if construction.get("vol_target") is not None else None,
            "brake_limit": round(float(brake.get("limit", 0.0)), 3),
            "brake_floor": round(float(brake.get("floor", 0.0)), 3),
            "brake_halt": round(float(brake.get("halt", 0.0)), 3),
        }
    return {
        "available": True,
        "round": source.removeprefix("round-").removesuffix("-report.json"),
        "generated_utc": report.get("generated_utc"),
        "window": report.get("window") or {},
        "hypotheses": hypotheses_block,
        "labels": label_block,
        "tested_line": str(report.get("tested_line") or ""),
        "risk": risk_block,
        "tested": tested,
        "passed": passed,
        "baseline": {**_summary(baseline), "cagr7": round(float(baseline.get("cagr7", 0.0)), 2)},
        "chosen": {
            "name": str(chosen.get("name") or "baseline"),
            "stage": str(chosen.get("stage") or "baseline"),
            "cagr7": round(float(chosen.get("cagr7", 0.0)), 2),
            **_summary(chosen),
        },
        "decision": {
            "ship": bool(decision.get("ship")),
            "reason": str(decision.get("reason") or ""),
            "name": str(decision.get("name") or "baseline"),
            "stage": str(decision.get("stage") or "baseline"),
            "engine_match": bool(decision.get("engine_match", engine_match)),
        },
        "rules": rules,
        "strategy": strategy,
        "proposals": proposals,
        "crowd": crowd,
        "overlay": overlay,
        "day": day,
        "hour": hour,
        "breadth": breadth,
        "ethbtc": ethbtc,
        "regime": regime,
        "month": month,
        "vol": vol,
        "sentiment": sentiment,
        "onchain": onchain,
        "timeframe": timeframe,
        "combo": combo,
        "engine_match": engine_match,
        "monte_carlo": mc_block,
        "note": NOTE,
        "source": f"docs/research/{source}",
    }


def latest_research() -> dict[str, Any]:
    """The newest research round summary, or ``{"available": False}``."""
    path = report_path()
    if path is None:
        return {"available": False}
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"available": False}
    if not isinstance(report, dict):
        return {"available": False}
    return summarize(report, path.name)


def history_paths() -> list[Path]:
    """Every research report with proposals, oldest round first."""
    seen: dict[str, Path] = {}
    for base in (bundle_dir(), app_dir()):
        folder = base / "docs" / "research"
        if not folder.is_dir():
            continue
        for path in folder.glob("round-*-report.json"):
            if REPORT_PATTERN.match(path.name) and path.name not in seen:
                seen[path.name] = path
    return sorted(seen.values(), key=_version)


def _stage_cagr(result: dict[str, Any]) -> float:
    for key in ("base_28", "active_8", "pool_40"):
        stage = result.get(key)
        if isinstance(stage, dict) and stage.get("cagr7") is not None:
            return round(float(stage.get("cagr7") or 0.0), 2)
    return 0.0


def _history_round(report: dict[str, Any], source: str) -> dict[str, Any]:
    proposals = report.get("proposals") if isinstance(report.get("proposals"), list) else []
    families: list[dict[str, Any]] = []
    for item in proposals:
        if not isinstance(item, dict):
            continue
        result = item.get("result") if isinstance(item.get("result"), dict) else {}
        families.append(
            {
                "family": str(item.get("family") or ""),
                "name": str(item.get("name") or ""),
                "source": str(item.get("source") or "agent"),
                "passes": bool(result.get("passes")),
                "cagr7": _stage_cagr(result),
                "why": str(result.get("why") or ""),
            }
        )
    best = max(families, key=lambda item: item["cagr7"]) if families else None
    decision = report.get("decision") if isinstance(report.get("decision"), dict) else {}
    baseline = report.get("baseline") if isinstance(report.get("baseline"), dict) else {}
    memory = report.get("memory") if isinstance(report.get("memory"), dict) else {}
    return {
        "round": source.removeprefix("round-").removesuffix("-report.json"),
        "generated_utc": report.get("generated_utc"),
        "tested": len(families),
        "passed": sum(1 for item in families if item["passes"]),
        "ship": bool(decision.get("ship")),
        "decision": str(decision.get("name") or "baseline"),
        "reason": str(decision.get("reason") or ""),
        "baseline_cagr7": round(float(baseline.get("cagr7", 0.0) or 0.0), 2),
        "best": best,
        "families": families,
        "prior_trials": int(memory.get("prior_trials", 0) or 0),
        "seeded": int(memory.get("seeded", 0) or 0),
    }


def research_history() -> dict[str, Any]:
    """Every research round with proposals, oldest first, and the best family of each."""
    rounds: list[dict[str, Any]] = []
    for path in history_paths():
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(report, dict):
            continue
        item = _history_round(report, path.name)
        if item["families"]:
            rounds.append(item)
    if not rounds:
        return {"available": False}
    best_round = max(rounds, key=lambda item: (item["best"] or {}).get("cagr7", 0.0))
    return {
        "available": True,
        "rounds": rounds,
        "count": len(rounds),
        "tested": sum(item["tested"] for item in rounds),
        "passed": sum(item["passed"] for item in rounds),
        "best_round": best_round["round"],
        "best_family": best_round["best"],
        "note": NOTE,
    }
