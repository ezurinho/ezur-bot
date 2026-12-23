"""Auto preset: read the closed history and pick the risk preset.

One pure function over the aggregate stats (plus the list of R multiples for
the dispersion check), so the rule is testable without a store and the UI can
show the reasons. The preset is deliberately conservative and starts from the
profile's own base risk (``base_risk``, ``base_trades``, ``base_daily_loss``):

* no closed trades: half size, two trades a day;
* fewer than ten closed trades: the profile's base preset stays;
* a win rate below 40%: half size, two trades, a brake after two losses and a
  60 minute cooldown;
* a win rate of 55% or more with an expectancy of at least 0.15 R: one step up
  (1.25x the base risk, one more trade a day);
* a drawdown of 20% of the initial capital or more: quarter size, one trade a
  day;
* a dispersion of the R multiples above 1.5: half size and one trade less;
* a losing streak of three or more: a brake after two losses and a 45 minute
  cooldown;
* the daily loss limit follows the risk per trade: 3% at 1%, 2.0 points up or
  down per point of risk, clamped to [1, 5] %.
"""

from __future__ import annotations

import math
from typing import Any

BASE_RISK = 1.0
BASE_TRADES = 3
# Below this many closed trades the win-rate and expectancy rules are noise:
# one loss is a 0% win rate, not a bad system. The base preset stays until
# there is a sample.
MIN_SAMPLE = 10


def dispersion(r_values: list[float] | tuple[float, ...] | None) -> float | None:
    """Population standard deviation of the R multiples; None with fewer than 5."""
    if not r_values:
        return None
    values = []
    for value in r_values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            values.append(number)
    if len(values) < 5:
        return None
    mean = sum(values) / len(values)
    variance = sum((number - mean) ** 2 for number in values) / len(values)
    return round(math.sqrt(variance), 4)


def _daily_loss(risk: float) -> float:
    return round(max(1.0, min(5.0, 3.0 + (risk - 1.0) * 2.0)), 1)


def _preset(
    risk: float,
    trades: int,
    brake: int,
    cooldown: int,
    reasons: list[str],
    daily_loss_r: float = 0.0,
    daily_loss: float | None = None,
) -> dict[str, Any]:
    return {
        "risk_per_trade_pct": risk,
        "max_daily_loss_pct": _daily_loss(risk) if daily_loss is None else daily_loss,
        # Daily loss guard in R: only armed when the history shows a weak
        # streak, so a bad day stops at a fixed risk instead of at a percent.
        "max_daily_loss_r": daily_loss_r,
        "max_trades_per_day": trades,
        "no_trade_after_consecutive_losses": brake,
        "loss_streak_cooldown_min": cooldown,
        "cooldown_minutes": cooldown,
        "max_concurrent_positions": 1,
        "reasons": reasons,
    }


def choose_auto_preset(
    summary: dict[str, Any],
    initial_capital: float,
    r_values: list[float] | tuple[float, ...] | None = None,
    *,
    base_risk: float = BASE_RISK,
    base_trades: int = BASE_TRADES,
    base_daily_loss: float | None = None,
) -> dict[str, Any]:
    """Choose the risk preset from the closed-history summary.

    ``base_risk``, ``base_trades`` and ``base_daily_loss`` are the profile's
    own configured numbers: the base preset and every rule start from them,
    so Auto never changes a profile that is already conservative.
    """
    base_risk = float(base_risk)
    base_trades = int(base_trades)
    base_daily = _daily_loss(base_risk) if base_daily_loss is None else float(base_daily_loss)
    trades = int(summary.get("trades") or 0)
    if trades <= 0:
        small = round(base_risk / 2.0, 2)
        return _preset(
            small,
            2,
            0,
            0,
            ["no history yet: small size until there is a sample"],
        )
    if trades < MIN_SAMPLE:
        # A sample of one or two trades says nothing about the edge: cutting
        # the size on a 0% win rate of one trade froze the engine at 0.5%.
        return _preset(
            base_risk,
            base_trades,
            0,
            0,
            [f"sample too small ({trades}/{MIN_SAMPLE} closed): base preset stays until there is a sample"],
            daily_loss=base_daily,
        )

    win_rate = float(summary.get("win_rate") or 0.0)
    expectancy = float(summary.get("expectancy_r") or 0.0)
    drawdown = float(summary.get("max_drawdown") or 0.0)
    streak = int(summary.get("max_loss_streak") or 0)
    dd_pct = (drawdown / initial_capital * 100.0) if initial_capital > 0 else 0.0

    risk = base_risk
    per_day = base_trades
    daily_loss = base_daily
    brake = 0
    cooldown = 0
    reasons: list[str] = []

    daily_loss_r = 0.0
    if win_rate < 0.40:
        risk = round(base_risk / 2.0, 2)
        per_day = 2
        daily_loss = _daily_loss(risk)
        brake = 2
        cooldown = 60
        daily_loss_r = 2.0
        reasons.append("low win rate: half size, two trades, a 2 R daily guard and a cooldown after two losses")
    elif win_rate >= 0.55 and expectancy >= 0.15:
        risk = round(base_risk * 1.25, 2)
        per_day = base_trades + 1
        daily_loss = _daily_loss(risk)
        reasons.append("win rate and expectancy positive: one step up")

    if dd_pct >= 20.0:
        risk = round(base_risk * 0.25, 2)
        per_day = 1
        daily_loss = _daily_loss(risk)
        reasons.append("drawdown above 20% of the capital: quarter size and one trade a day")

    spread = dispersion(r_values)
    if spread is not None and spread > 1.5:
        risk = max(round(base_risk * 0.25, 2), risk / 2.0)
        per_day = max(1, per_day - 1)
        daily_loss = _daily_loss(risk)
        reasons.append("high dispersion of the results: half size until they are steadier")

    if streak >= 3:
        brake = max(brake, 2)
        cooldown = max(cooldown, 45)
        daily_loss_r = daily_loss_r or 2.0
        reasons.append("losing streak of three or more: brake after two losses, a 2 R daily guard and a cooldown")

    if not reasons:
        reasons.append("normal band: base preset")
    return _preset(risk, per_day, brake, cooldown, reasons, daily_loss_r, daily_loss=daily_loss)


def explain_preset(
    summary: dict[str, Any],
    initial_capital: float,
    r_values: list[float] | tuple[float, ...] | None,
    *,
    bucket: str = "midday",
    base_risk: float = BASE_RISK,
    base_trades: int = BASE_TRADES,
) -> list[dict[str, str]]:
    """Plain-English evidence behind the preset, with the real numbers.

    One row per input the rules read: the sample size, the edge (win rate,
    expectancy, profit factor), the risk history (drawdown, losing streak,
    R dispersion) and the session hour. Every number is the one the preset
    was computed from; nothing is rounded for show.
    """
    trades = int(summary.get("trades") or 0)
    win_rate = float(summary.get("win_rate") or 0.0) * 100.0
    expectancy = float(summary.get("expectancy_r") or 0.0)
    profit_factor = float(summary.get("profit_factor") or 0.0)
    drawdown = float(summary.get("max_drawdown") or 0.0)
    streak = int(summary.get("max_loss_streak") or 0)
    dd_pct = (drawdown / initial_capital * 100.0) if initial_capital > 0 else 0.0
    spread = dispersion(r_values)
    rows: list[dict[str, str]] = []
    if trades <= 0:
        rows.append(
            {
                "label": "sample",
                "tone": "plain",
                "text": (
                    "no closed trades yet: small size until there is a sample "
                    f"({round(float(base_risk) / 2.0, 2):g}% risk, 2 trades a day)"
                ),
            }
        )
    elif trades < MIN_SAMPLE:
        rows.append(
            {
                "label": "sample",
                "tone": "plain",
                "text": (
                    f"{trades} of {MIN_SAMPLE} closed trades: sample too small, "
                    f"base preset stays ({float(base_risk):g}% risk, {int(base_trades)} trades a day)"
                ),
            }
        )
    else:
        if win_rate >= 55.0 and expectancy >= 0.15:
            edge_tone = "good"
        elif win_rate < 40.0:
            edge_tone = "bad"
        else:
            edge_tone = "plain"
        rows.append(
            {
                "label": "edge",
                "tone": edge_tone,
                "text": (
                    f"win rate {win_rate:.1f}% · expectancy {expectancy:+.2f}R · profit factor {profit_factor:.2f} "
                    f"over {trades} closed trades (step up from 55% and 0.15R, cut below 40%)"
                ),
            }
        )
        heavy = dd_pct >= 20.0 or streak >= 3 or (spread is not None and spread > 1.5)
        spread_text = f"{spread:.2f}R" if spread is not None else "n/a (<5 trades)"
        rows.append(
            {
                "label": "risk history",
                "tone": "bad" if heavy else "plain",
                "text": (
                    f"drawdown {dd_pct:.1f}% of {initial_capital:,.0f} · worst losing streak {streak} · "
                    f"R dispersion {spread_text} (limits 20%, 3 losses, 1.5R)"
                ),
            }
        )
    if bucket == "close":
        rows.append({"label": "session", "tone": "plain", "text": "close hour: size cut in half for the last hour"})
    else:
        rows.append({"label": "session", "tone": "plain", "text": f"{bucket} hour: no time trim"})
    return rows


def preset_patch(preset: dict[str, Any]) -> dict[str, Any]:
    """The risk patch that applies a preset, and nothing else."""
    return {
        "risk": {
            "risk_per_trade_pct": preset["risk_per_trade_pct"],
            "max_daily_loss_pct": preset["max_daily_loss_pct"],
            "max_daily_loss_r": preset["max_daily_loss_r"],
            "max_trades_per_day": preset["max_trades_per_day"],
            "no_trade_after_consecutive_losses": preset["no_trade_after_consecutive_losses"],
            "cooldown_minutes": preset["cooldown_minutes"],
            "max_concurrent_positions": preset["max_concurrent_positions"],
        }
    }
