"""The paper account, without starting the server.

    python -m server.paper # data/terminal.db
    python -m server.paper --profile profiles/okx # the profile that operates
    python -m server.paper --json # to hook it to something

Read the base in read-only: if the bot is stopped, the account is still there. Each
closed operation is inserted only once (`insert_trade_once`), so a
Restart with backfill does not duplicate the history or falsify the result."""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any

from .config import Settings
from .db import row_to_trade
from .models import TradeRecord
from .promotion import evaluate_paths, execution_model, load
from .stats import aggregate


def read_trades(db_path: Path) -> list[TradeRecord]:
    uri = f"file:{(db_path.resolve()).as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in conn.execute("SELECT * FROM trades ORDER BY closed_ts")]
    finally:
        conn.close()
    return [TradeRecord.model_validate(row_to_trade(row)) for row in rows]


def summary(db_path: Path, capital: float) -> dict[str, Any]:
    return aggregate(read_trades(db_path), capital)


PAPER_GATE: dict[str, float] = {
    "min_trades": 100,
    "max_weeks": 12.0,
    "min_profit_factor": 1.10,
    "min_expectancy_r": 0.05,
    "max_drawdown_pct": 2.5,
    "max_daily_loss_pct": 1.0,
}


def _parse_instant(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


def gate(summary: dict[str, Any], capital: float) -> dict[str, Any]:
    """Evaluate the paper of the plan, not the promotion of the strategy."""
    closed = summary.get("closed") or {}
    trades = int(closed.get("trades") or 0)
    pf = float(closed.get("profit_factor") or 0.0)
    expectancy = float(closed.get("expectancy_r") or 0.0)
    drawdown = float(closed.get("max_drawdown") or 0.0)
    drawdown_pct = round(drawdown / capital * 100, 4) if capital > 0 else None
    by_day = summary.get("by_day") or {}
    daily = [
        float((day or {}).get("pnl_net") or 0.0)
        for day in by_day.values()
        if isinstance(day, dict)
    ]
    worst_day = min(daily) if daily else 0.0
    worst_day_pct = round(worst_day / capital * 100, 4) if capital > 0 else None
    first = _parse_instant(closed.get("first_ts"))
    last = _parse_instant(closed.get("last_ts"))
    weeks = (
        max(0.0, (last - first).total_seconds() / (7 * 86_400))
        if first is not None and last is not None
        else 0.0
    )
    criteria = [
        {
            "name": "muestra",
            "passed": trades >= PAPER_GATE["min_trades"],
            "value": trades,
            "threshold": PAPER_GATE["min_trades"],
        },
        {
            "name": "factor de beneficio",
            "passed": pf > PAPER_GATE["min_profit_factor"],
            "value": round(pf, 4),
            "threshold": PAPER_GATE["min_profit_factor"],
        },
        {
            "name": "esperanza",
            "passed": expectancy > PAPER_GATE["min_expectancy_r"],
            "value": round(expectancy, 4),
            "threshold": PAPER_GATE["min_expectancy_r"],
        },
        {
            "name": "drawdown",
            "passed": drawdown_pct is not None
            and drawdown_pct <= PAPER_GATE["max_drawdown_pct"],
            "value": drawdown_pct,
            "threshold": PAPER_GATE["max_drawdown_pct"],
        },
        {
            "name": "worst day",
            "passed": worst_day_pct is not None
            and worst_day_pct >= -PAPER_GATE["max_daily_loss_pct"],
            "value": worst_day_pct,
            "threshold": -PAPER_GATE["max_daily_loss_pct"],
        },
    ]
    if capital <= 0:
        status, reason = "falla", "invalid capital"
    elif trades == 0:
        status, reason = "pendiente", "no closed operations"
    elif trades < PAPER_GATE["min_trades"] and weeks < PAPER_GATE["max_weeks"]:
        missing = int(PAPER_GATE["min_trades"] - trades)
        status = "pendiente"
        reason = (
            f"missing {missing} operations or "
            f"{PAPER_GATE['max_weeks'] - weeks:.1f} weeks"
        )
    elif trades < PAPER_GATE["min_trades"]:
        status = "muestra_insuficiente"
        reason = f"{trades} operations in {weeks:.1f} weeks"
    else:
        failed = [item for item in criteria if not item["passed"]]
        status = "falla" if failed else "pasa"
        reason = (
            failed[0]["name"] if failed else "all metrics inside the door"
        )
    return {
        "status": status,
        "passed": status == "pasa",
        "reason": reason,
        "trades": trades,
        "weeks": round(weeks, 2),
        "window_complete": trades >= PAPER_GATE["min_trades"]
        or weeks >= PAPER_GATE["max_weeks"],
        "sample_ready": trades >= PAPER_GATE["min_trades"],
        "metrics": {
            "profit_factor": round(pf, 4),
            "expectancy_r": round(expectancy, 4),
            "expectancy_ci80_low": closed.get("expectancy_ci80_low"),
            "max_drawdown": round(drawdown, 2),
            "max_drawdown_pct": drawdown_pct,
            "worst_day": round(worst_day, 2),
            "worst_day_pct": worst_day_pct,
        },
        "criteria": criteria,
        "thresholds": dict(PAPER_GATE),
    }


def render_gate(result: dict[str, Any]) -> str:
    title = {
        "pasa": "PASS",
        "falla": "FAIL",
        "pendiente": "PENDING",
        "muestra_insuficiente": "INSUFFICIENT SAMPLE",
    }.get(str(result.get("status")), str(result.get("status")))
    lines = [
        f"paper gate: {title} — {result.get('reason')}",
        f"sample: {int(result.get('trades') or 0)}/100 ops · "
        f"{float(result.get('weeks') or 0):.1f}/12 weeks",
    ]
    for item in result.get("criteria") or []:
        mark = "passes" if item.get("passed") else "fails"
        lines.append(
            f"  - {item.get('name')}: {item.get('value')} "
            f"(threshold {item.get('threshold')}) {mark}"
        )
    return "\n".join(lines)


def _instant(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def exposure(
    trades: list[TradeRecord], capital: float, contract_size: float | None = None
) -> dict[str, Any]:
    """How many times the capital was moved in each operation (notional).

    The contract size comes from `tick_value / tick_size` of the profile. Without that
    The BTC scale is not invented: the multiples remain unmeasured."""
    if not trades:
        return {"trades": 0, "max_multiple": None, "median_multiple": None, "max_notional": None}
    if contract_size is None or not math.isfinite(contract_size) or contract_size <= 0:
        return {
            "trades": len(trades),
            "max_multiple": None,
            "median_multiple": None,
            "max_notional": None,
            "contract_size": None,
        }
    running = float(capital)
    multiples: list[float] = []
    max_notional = 0.0
    for trade in trades:
        notional = float(trade.units) * float(contract_size) * float(trade.entry_price)
        base = running if running > 0 else float(capital)
        multiples.append(notional / base if base else 0.0)
        max_notional = max(max_notional, notional)
        running += float(trade.pnl_net or 0.0)
    return {
        "trades": len(multiples),
        "max_multiple": round(max(multiples), 2),
        "median_multiple": round(median(multiples), 2),
        "max_notional": round(max_notional, 2),
    }


def costs(
    trades: list[TradeRecord],
    contract_size: float | None = None,
    limit_r: float | None = None,
) -> dict[str, Any]:
    """How much friction weighs against the risk assumed in each operation."""
    if not trades:
        return {
            "trades": 0,
            "fees": 0.0,
            "avg_cost_r": None,
            "max_cost_r": None,
            "avg_fee_bps": None,
            "limit_r": limit_r,
            "within_limit": None,
        }
    fees = sum(float(trade.fees or 0.0) for trade in trades)
    cost_rs: list[float] = []
    fee_bps: list[float] = []
    for trade in trades:
        r_multiple = float(trade.r_multiple or 0.0)
        pnl = float(trade.pnl_net or 0.0)
        risk = abs(pnl / r_multiple) if r_multiple else 0.0
        if risk > 0:
            cost_rs.append(float(trade.fees or 0.0) / risk)
        if contract_size:
            notional = float(trade.units) * contract_size * float(trade.entry_price)
            if notional > 0:
                fee_bps.append(float(trade.fees or 0.0) / (2 * notional) * 10_000)
    average = sum(cost_rs) / len(cost_rs) if cost_rs else None
    worst = max(cost_rs) if cost_rs else None
    return {
        "trades": len(trades),
        "fees": round(fees, 2),
        "avg_cost_r": round(average, 4) if average is not None else None,
        "max_cost_r": round(worst, 4) if worst is not None else None,
        "avg_fee_bps": round(sum(fee_bps) / len(fee_bps), 4) if fee_bps else None,
        "limit_r": limit_r,
        "within_limit": (
            worst <= float(limit_r)
            if worst is not None and limit_r is not None
            else None
        ),
    }


def impossible(trades: list[TradeRecord], capital: float) -> dict[str, Any]:
    """Operations that exited before entering: the book counts them the same.

    They are not corrected from here—a row in the book is only touched with a decision
    explicit—but the report has to say how much they weigh and what the
    equity without them, so that the difference is not discovered by surprise."""
    broken = [
        trade for trade in trades if _instant(trade.closed_ts) < _instant(trade.opened_ts)
    ]
    pnl = sum(float(trade.pnl_net or 0.0) for trade in broken)
    total = sum(float(trade.pnl_net or 0.0) for trade in trades)
    valid = [
        trade for trade in trades if _instant(trade.closed_ts) >= _instant(trade.opened_ts)
    ]
    wins = sum(
        float(trade.pnl_net or 0.0) for trade in valid if float(trade.pnl_net or 0.0) > 0
    )
    losses = sum(
        float(trade.pnl_net or 0.0) for trade in valid if float(trade.pnl_net or 0.0) < 0
    )
    return {
        "trades": len(broken),
        "pnl_net": round(pnl, 8),
        "equity_without": round(float(capital) + total - pnl, 8),
        "trades_without": len(valid),
        "pf_without": round(wins / abs(losses), 4) if losses else None,
    }


def promotion_state(profile: Path) -> dict[str, Any] | None:
    """The door as applied by the boot, without booting the server."""
    config = profile / "config.json"
    if not config.is_file():
        return None
    try:
        document = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    block = document.get("promotion")
    if not isinstance(block, dict) or not block.get("required"):
        return None
    strategy = document.get("strategy") or {}
    try:
        settings = Settings.model_validate(document)
    except ValueError:
        settings = None
    if settings is None:
        execution = None
        config_hash = None
        research_hash = None
        profile_hash = None
        brakes = None
    else:
        from .backtest import (
            config_fingerprint,
            profile_fingerprint,
            research_fingerprint,
            risk_brakes,
        )

        execution = execution_model(settings)
        config_hash = config_fingerprint(settings)
        research_hash = research_fingerprint(settings)
        profile_hash = profile_fingerprint(settings)
        brakes = risk_brakes(settings)
    verdict = evaluate_paths(
        block.get("evidence"),
        block.get("stress_evidence"),
        block.get("cycle"),
        {"id": strategy.get("id"), "version": strategy.get("version")}
        if strategy.get("id")
        else None,
        config_hash=config_hash,
        execution=execution,
        research_hash=research_hash,
        profile_hash=profile_hash,
        brakes=brakes,
    )
    cycle = load(block.get("cycle"))
    checks: list[dict[str, Any]] = []
    for check in verdict["checks"]:
        checks.append(
            {
                "name": str(check.get("name") or ""),
                "passed": bool(check.get("pass")),
                "value": check.get("value"),
                "threshold": check.get("threshold"),
                "reason": check.get("reason") or "",
            }
        )
    failed = [check for check in checks if not check["passed"]]
    blocking = failed[0] if failed else None
    by_name = {check["name"]: check for check in checks}
    pbo_check = by_name.get("pbo_del_ciclo") or {}
    dsr_check = by_name.get("dsr_del_ciclo") or {}
    stress_check = by_name.get("pf_con_coste_duplicado") or {}
    pbo_block = (cycle or {}).get("pbo") or {}
    dsr_block = (cycle or {}).get("dsr") or {}
    wfa = (cycle or {}).get("wfa") or {}
    if not isinstance(pbo_block, dict):
        pbo_block = {}
    if not isinstance(dsr_block, dict):
        dsr_block = {}
    if not isinstance(wfa, dict):
        wfa = {}
    stress_block = (cycle or {}).get("stress") or {}
    if not isinstance(stress_block, dict):
        stress_block = {}
    folds = wfa.get("folds") or []
    if not isinstance(folds, list):
        folds = []
    wfa_trades = wfa.get("total_oos_trades")
    if wfa_trades is None:
        wfa_trades = sum(
            int(fold.get("oos_trades") or 0)
            for fold in folds
            if isinstance(fold, dict)
        )
    risk_pct = (document.get("risk") or {}).get("risk_per_trade_pct")
    size_factor = block.get("size_factor")
    mode = block.get("mode") or "block"
    effective_risk_pct = risk_pct
    if (
        not verdict["passed"]
        and mode == "reduce"
        and isinstance(risk_pct, (int, float))
        and isinstance(size_factor, (int, float))
    ):
        effective_risk_pct = round(float(risk_pct) * float(size_factor), 6)
    return {
        "required": True,
        "passed": bool(verdict["passed"]),
        "reason": verdict["reason"],
        "mode": mode,
        "size_factor": size_factor,
        "configured_risk_pct": risk_pct,
        "effective_risk_pct": effective_risk_pct,
        "pbo": pbo_block.get("pbo"),
        "pbo_threshold": pbo_check.get("threshold"),
        "dsr": dsr_block.get("dsr"),
        "dsr_threshold": dsr_check.get("threshold"),
        "candidate": (cycle or {}).get("candidate") or dsr_block.get("config"),
        "stress_candidate": stress_block.get("selected"),
        "config_hash": config_hash,
        "wfa_oos_trades": wfa_trades,
        "wfa_folds": wfa.get("evaluated_folds", len(folds)),
        "wfa_pf": wfa.get("oos_pf_aggregate"),
        "stress_pf": stress_check.get("value"),
        "blocking_gate": blocking["name"] if blocking else None,
        "blocking_detail": blocking["reason"] if blocking else None,
        "blocking_value": blocking["value"] if blocking else None,
        "blocking_threshold": blocking["threshold"] if blocking else None,
        "checks": checks,
        "cycle_path": block.get("cycle"),
        "cycle_generated_at": (cycle or {}).get("generated_at"),
        "cycle_id": (cycle or {}).get("cycle_id"),
    }


def _kv(connection: sqlite3.Connection, key: str) -> Any:
    try:
        row = connection.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    except sqlite3.OperationalError:
        return None
    if row is None:
        return None
    try:
        return json.loads(row["value"])
    except (TypeError, ValueError):
        return None


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def open_exposure(
    position: dict[str, Any] | None,
    contract_size: float | None,
    capital: float,
) -> dict[str, Any] | None:
    """Notional of the live position, measured against the initial equity."""
    if not isinstance(position, dict) or not contract_size or capital <= 0:
        return None
    units = _number(position.get("units"))
    price = _number(position.get("entry_price"))
    if not units or not price or units <= 0 or price <= 0:
        return None
    notional = units * contract_size * price
    return {
        "symbol": str(position.get("symbol") or "?"),
        "side": str(position.get("side") or "?"),
        "units": units,
        "entry_price": price,
        "notional": round(notional, 2),
        "multiple": round(notional / capital, 2),
    }


def _profile_risk(profile: Path) -> dict[str, Any]:
    config = profile / "config.json"
    try:
        document = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return document.get("risk") or {}


def _heartbeat_age(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - stamp).total_seconds()


def health_state(
    profile: Path, capital: float, pnl: float, books_state: dict[str, Any]
) -> dict[str, Any]:
    """Operational health: drawdown, hard stop, heartbeat and emergency."""
    risk = _profile_risk(profile)
    peak = _number(books_state.get("peak"))
    equity = float(capital) + float(pnl)
    drawdown = (peak - equity) / peak * 100 if peak and peak > 0 else None
    halt_at = None
    if risk.get("soft_brakes") and risk.get("max_drawdown_pct"):
        halt_at = float(risk["max_drawdown_pct"]) * float(
            risk.get("soft_brake_halt_multiple") or 1.0
        )
    age = _heartbeat_age(books_state.get("heartbeat"))
    loss_pct = _number(risk.get("max_daily_loss_pct"))
    max_trades = _number(risk.get("max_trades_per_day"))
    return {
        "drawdown_pct": drawdown,
        "daily_loss_limit": (
            -abs(float(capital) * loss_pct / 100) if loss_pct else None
        ),
        # Same encoding as the snapshot: 0 is the off limit.
        "max_daily_trades": int(max_trades) if max_trades is not None else None,
        "halt_at_pct": halt_at,
        "halted": bool(
            halt_at is not None and drawdown is not None and drawdown >= halt_at
        ),
        "heartbeat_s": age,
        "emergency": bool(books_state.get("emergency") or False),
    }


# One beat older than this is no longer a normal market pause.
STALE_SECONDS = 600.0


def alarms(
    health: dict[str, Any] | None,
    promotion: dict[str, Any] | None,
    stored: dict[str, Any],
) -> list[str]:
    """What an operator should look at without reading the entire report."""
    problems: list[str] = []
    if health:
        if health.get("halted"):
            problems.append("hard stop")
        if health.get("emergency"):
            problems.append("emergency")
        age = health.get("heartbeat_s")
    else:
        age = _heartbeat_age(stored.get("heartbeat"))
    if age is None:
        problems.append("no heartbeat")
    elif float(age) > STALE_SECONDS:
        problems.append("stale heartbeat")
    if promotion is not None and not promotion.get("passed"):
        if (promotion.get("mode") or "block") == "block":
            problems.append("no promotion")
    return problems


def books(db_path: Path) -> dict[str, Any]:
    """What was kept apart from the book: last row of the curve and equity of the state.

    If these numbers and the book do not match, the panel shows a figure and the
    another paper account. They are read here to be able to notify without opening the server."""
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        # A half-created base may not yet have a curve or state: be warned
        # with `None`, the reading of the book is not interrupted.
        try:
            row = conn.execute("SELECT equity FROM equity ORDER BY id DESC LIMIT 1").fetchone()
            curve_rows = int(conn.execute("SELECT COUNT(*) FROM equity").fetchone()[0])
        except sqlite3.OperationalError:
            row = None
            curve_rows = None
        state = _kv(conn, "equity")
        peak = _kv(conn, "peak_equity")
        heartbeat = _kv(conn, "heartbeat")
        emergency = _kv(conn, "emergency")
        day = _kv(conn, "day_stats")
        session = _kv(conn, "session_id")
        position = _kv(conn, "position")
    finally:
        conn.close()
    return {
        "curve": float(row["equity"]) if row else None,
        "rows": curve_rows,
        "state": _number(state),
        "peak": _number(peak),
        "heartbeat": heartbeat,
        "emergency": bool(emergency) if emergency is not None else None,
        "day": day if isinstance(day, dict) else None,
        "session": session if isinstance(session, str) else None,
        "position": position if isinstance(position, dict) else None,
    }


def _money(value: Any) -> str:
    return f"{float(value or 0.0):,.2f}".replace(",", " ")


def _times(value: Any) -> str:
    number = float(value)
    return f"{number:,.0f}".replace(",", " ") if abs(number) >= 10 else f"{number:,.1f}"


def _gate_line(info: dict[str, Any]) -> str:
    status = {"pasa": "PASS", "falla": "FAIL", "pendiente": "PENDING", "muestra_insuficiente": "INSUFFICIENT SAMPLE"}.get(str(info.get("status") or "?"), str(info.get("status") or "?").upper())
    return (
        f"paper gate: {status} — {info.get('reason')} · "
        f"{int(info.get('trades') or 0)}/100 ops · "
        f"{float(info.get('weeks') or 0):.1f}/12 weeks"
    )


def _open_line(info: dict[str, Any]) -> str:
    return (
        f"open position: {info.get('side')} {info.get('symbol')} "
        f"{_times(info.get('units'))} u notional {_money(info.get('notional'))} "
        f"({float(info.get('multiple') or 0):.2f}× the capital)"
    )


def render(
    summary: dict[str, Any],
    capital: float,
    label: str,
    books_state: dict[str, Any] | None = None,
    exposure_info: dict[str, Any] | None = None,
    anomalies: dict[str, Any] | None = None,
    promotion: dict[str, Any] | None = None,
    health: dict[str, Any] | None = None,
    gate_info: dict[str, Any] | None = None,
    cost_info: dict[str, Any] | None = None,
    open_info: dict[str, Any] | None = None,
) -> str:
    closed = summary.get("closed") or {}
    trades = int(closed.get("trades") or 0)
    lines = [f"paper account{label}", ""]
    if not trades:
        lines.append(f"capital {capital:,.2f} · no operations closed yet".replace(",", " "))
        if open_info:
            lines.append(_open_line(open_info))
        if gate_info is not None:
            lines.append(_gate_line(gate_info))
        return "\n".join(lines)

    pnl = float(closed.get("pnl_net") or 0.0)
    fees = float(closed.get("fees") or 0.0)
    gross = pnl + fees
    share = (fees / abs(gross) * 100) if gross else 0.0
    lines += [
        f"initial capital {_money(capital)} · result {_money(pnl)} · "
        f"equity {_money(capital + pnl)}",
        f"{trades} closed · {int(closed.get('wins') or 0)} wins · "
        f"{int(closed.get('losses') or 0)} losses · "
        f"win rate {float(closed.get('win_rate') or 0) * 100:.1f} %",
        f"profit factor {float(closed.get('profit_factor') or 0):.2f} · "
        f"expectancy {float(closed.get('expectancy_r') or 0):+.3f} R",
        f"gross {_money(gross)} · fees {_money(fees)} "
        f"({share:.0f} % of gross)",
        f"worst streak {int(closed.get('max_loss_streak') or 0)} · "
        f"best operation {_money(closed.get('best_trade'))} · "
        f"worst {_money(closed.get('worst_trade'))}",
    ]
    if exposure_info and exposure_info.get("max_multiple") is not None:
        lines.append(
            f"exposure: maximum notional {_money(exposure_info.get('max_notional'))} "
            f"({_times(exposure_info['max_multiple'])}× the capital) · "
            f"median {_times(exposure_info.get('median_multiple') or 0)}×"
        )
    if open_info:
        lines.append(_open_line(open_info))
    if cost_info and cost_info.get("avg_cost_r") is not None:
        detail = (
            f"average cost {float(cost_info['avg_cost_r']):.3f} R · "
            f"maximum {float(cost_info.get('max_cost_r') or 0):.3f} R"
        )
        if cost_info.get("limit_r") is not None:
            detail += f" (limit {float(cost_info['limit_r']):.2f} R)"
            if cost_info.get("within_limit") is False:
                detail += " EXCEEDED"
        if cost_info.get("avg_fee_bps") is not None:
            detail += f" · {float(cost_info['avg_fee_bps']):.2f} bps"
        lines.append(detail)
    if anomalies and int(anomalies.get("trades") or 0):
        pf_without = anomalies.get("pf_without")
        pf_text = "—" if pf_without is None else f"{float(pf_without):.3f}"
        lines.append(
            f"book: {int(anomalies['trades'])} closes before the open · "
            f"P&L {_money(anomalies.get('pnl_net'))} included · "
            f"equity without them {_money(anomalies.get('equity_without'))} · "
            f"PF without them {pf_text}"
        )
    if promotion is not None:
        if promotion.get("passed"):
            lines.append("door: promoted · full risk")
        else:
            size = promotion.get("size_factor")
            brake = (
                f" · mode {promotion.get('mode')} at {float(size) * 100:.0f} %"
                if size is not None and float(size) < 1
                else f" · mode {promotion.get('mode')}"
            )
            lines.append(f"gate: not promoted ({promotion.get('reason')}){brake}")
    if health is not None and health.get("drawdown_pct") is not None:
        parts = [f"drawdown {float(health['drawdown_pct']):.2f} %"]
        if health.get("halt_at_pct") is not None:
            parts.append(
                f"hard stop at {float(health['halt_at_pct']):.2f} %"
                + (" ACTIVE" if health.get("halted") else "")
            )
        age = health.get("heartbeat_s")
        parts.append(f"heartbeat {_ago(age)} ago" if age is not None else "no heartbeat")
        if health.get("emergency"):
            parts.append("emergency active")
        lines.append("state: " + " · ".join(parts))
    day = (books_state or {}).get("day")
    if isinstance(day, dict) and day.get("trades") is not None:
        session = (books_state or {}).get("session")
        limit = health.get("daily_loss_limit") if health else None
        max_trades = health.get("max_daily_trades") if health else None
        trades = int(day.get("trades") or 0)
        if max_trades:
            ops = f"{trades}/{max_trades} ops"
        elif max_trades == 0:
            ops = f"{trades} ops (no limit)"
        else:
            ops = f"{trades} ops"
        pnl_text = f"P&L {_money(day.get('pnl'))}"
        if limit is not None:
            pnl_text += f" from {_money(limit)}"
        detail = (
            f"day: {ops} · {pnl_text} · "
            f"streak {int(day.get('consecutive_losses') or 0)}"
        )
        if session:
            detail += f" · session {session}"
        lines.append(detail)
    if books_state:
        expected = capital + pnl
        curve = books_state.get("curve")
        state = books_state.get("state")
        rows = books_state.get("rows")
        closed_trades = int(closed.get("trades") or 0)
        agree = (
            curve is not None
            and abs(float(curve) - expected) < 0.01
            and (state is None or abs(float(state) - expected) < 0.01)
            and (rows is None or int(rows) == closed_trades)
        )
        lines.append(
            f"curve {_money(curve)} · state {_money(state)} · "
            + ("fits with the book" if agree else "Does NOT fit the book")
        )
        if rows is not None and int(rows) != closed_trades:
            lines.append(
                f"curve rows: {int(rows)} for {closed_trades} closed operations"
            )
    if gate_info is not None:
        lines.append(_gate_line(gate_info))
    return "\n".join(lines)


def _ago(seconds: float) -> str:
    if seconds < 90:
        return f"{seconds:.0f} s"
    if seconds < 5400:
        return f"{seconds / 60:.0f} min"
    return f"{seconds / 3600:.1f} h"


def _profile_defaults(profile: Path) -> tuple[Path, float]:
    db = profile / "terminal.db"
    capital = 25_000.0
    config = profile / "config.json"
    if config.is_file():
        try:
            document = json.loads(config.read_text(encoding="utf-8"))
            capital = float((document.get("risk") or {}).get("initial_capital") or capital)
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass
    return db, capital


def _profile_contract_size(profile: Path | None) -> float | None:
    if profile is None:
        return None
    try:
        document = json.loads((profile / "config.json").read_text(encoding="utf-8"))
        items = (document.get("instruments") or {}).get("items") or []
        primary = (document.get("instruments") or {}).get("primary")
        item = next((row for row in items if row.get("symbol") == primary), None)
        if not item:
            return None
        size = item.get("contract_size")
        if "contract_size" in item and size is None:
            # An explicit null means "unknown scale": it is not invented
            # starting from tick_value / tick_size. The absence of the key yes
            # preserves legacy bypass for old profiles.
            return None
        if size is None:
            tick_size = float(item.get("tick_size") or 0)
            tick_value = float(item.get("tick_value") or 0)
            size = tick_value / tick_size if tick_size else None
        if size is None:
            return None
        size = float(size)
        return size if math.isfinite(size) and size > 0 else None
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paper Account Summary")
    parser.add_argument("--db", default=None, help="base SQLite a leer")
    parser.add_argument("--profile", default=None, help="profile folder")
    parser.add_argument("--capital", type=float, default=None, help="initial capital")
    parser.add_argument("--json", action="store_true", help="salida en JSON")
    parser.add_argument(
        "--gate",
        action="store_true",
        help="apply the paper gate and get 1 if it still doesn't pass",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 on a hard stop, emergency, stale heartbeat or blocked gate",
    )
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    profile = Path(args.profile) if args.profile else None
    if profile:
        db, capital = _profile_defaults(profile)
    else:
        db, capital = Path(args.db or "data/terminal.db"), 25_000.0
    if args.capital is not None:
        capital = args.capital

    if not db.is_file():
        print(f"there is no basis in{db}: the bot has not operated yet", flush=True)
        return 1

    trades = read_trades(db)
    result = aggregate(trades, capital)
    stored = books(db)
    contract_size = _profile_contract_size(profile)
    risk = _profile_risk(profile) if profile else {}
    leaked = exposure(trades, capital, contract_size)
    broken = impossible(trades, capital)
    promotion = promotion_state(profile) if profile else None
    gate_result = gate(result, capital)
    cost_info = costs(trades, contract_size, _number(risk.get("max_cost_r")))
    open_info = open_exposure(stored.get("position"), contract_size, capital)
    health = (
        health_state(
            profile, capital, float(result["closed"].get("pnl_net") or 0.0), stored
        )
        if profile
        else None
    )
    problems = alarms(health, promotion, stored) if args.strict else []
    if args.json:
        print(
            json.dumps(
                {
                    "db": str(db),
                    "capital": capital,
                    "summary": result,
                    "books": stored,
                    "exposure": leaked,
                    "costs": cost_info,
                    "open_position": open_info,
                    "anomalies": broken,
                    "promotion": promotion,
                    "paper_gate": gate_result,
                    "alarms": problems,
                },
                indent=2,
            )
        )
    else:
        print(
            render(
                result,
                capital,
                str(db),
                stored,
                leaked,
                broken,
                promotion,
                health,
                gate_result,
                cost_info,
                open_info,
            )
        )
    if args.gate and not args.json:
        print()
        print(render_gate(gate_result))
    if args.gate and not gate_result["passed"]:
        return 1
    if problems:
        print("revisar: " + ", ".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
