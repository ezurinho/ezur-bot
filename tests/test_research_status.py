"""The README says what the research says, with the same numbers.

The README is the first thing a user reads. If it claims an edge, the numbers
must match the research report JSON next to the note. This test reads both.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
REPORT = ROOT / "docs" / "research" / "round-0.2.65-report.json"


def _readme() -> str:
    return README.read_text(encoding="utf-8")


def _row(source: str, symbol: str, timeframe: str, mode: str, candidate: str) -> dict:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    for row in report["runs"]:
        if (
            row["source"] == source
            and row["symbol"] == symbol
            and row["timeframe"] == timeframe
            and row["mode"] == mode
            and row["candidate"] == candidate
        ):
            return row
    raise AssertionError(f"missing row: {source} {symbol} {timeframe} {mode} {candidate}")


def _metrics(row: dict) -> dict:
    return row.get("out_of_sample") or row.get("metrics") or {}


def test_readme_has_a_research_status_section() -> None:
    text = _readme()

    assert "## Research status" in text
    assert "research lab, not a proven bot" in text
    assert "docs/research/round-0.2.65.md" in text
    assert "docs/ESTRATEGIA_REFERENCIA.md" in text


def test_readme_default_profile_numbers_match_the_report() -> None:
    text = _readme()
    oos = _metrics(_row("okx", "BTC", "4h", "split", "baseline"))
    fee2 = _metrics(_row("okx", "BTC", "4h", "oos_fee2", "baseline"))

    assert f"PF {oos['profit_factor']:.2f} over {oos['trades']} trades" in text
    assert f"{oos['pnl_without_top5']:,.0f} USDT" in text
    assert f"At double fees PF {fee2['profit_factor']:.2f}" in text


def test_readme_breakeven_profile_numbers_match_the_report() -> None:
    text = _readme()
    oos = _metrics(_row("okx", "BTC", "4h", "split", "breakeven_1r"))
    fee2 = _metrics(_row("okx", "BTC", "4h", "oos_fee2", "breakeven_1r"))

    assert f"PF {oos['profit_factor']:.2f} over {oos['trades']} trades" in text
    assert f"{oos['pnl_net']:+,.0f} USDT" in text
    assert f"{oos['pnl_without_top5']:+,.0f} USDT without the 5 best trades" in text
    assert f"At double fees PF {fee2['profit_factor']:.2f}" in text
    assert f"{fee2['pnl_without_top5']:,.0f} USDT" in text
