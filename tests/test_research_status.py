"""The README says what the research says, with the same numbers.

The README is the first thing a user reads. If it claims an edge, the numbers
must match the research report JSON next to the note. This test reads both.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
REPORT = ROOT / "docs" / "research" / "round-0.2.68-report.json"
BINANCE = ROOT / "docs" / "research" / "round-0.2.68-binance-report.json"


def _readme() -> str:
    return README.read_text(encoding="utf-8")


def _summary(path: Path, candidate: str, mode: str) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    key = f"{candidate}|{mode}"
    return report["summary"][key]


def test_readme_has_a_research_status_section() -> None:
    text = _readme()

    assert "## Research status" in text
    assert "research lab, not a proven bot" in text
    assert "docs/research/round-0.2.68.md" in text
    assert "docs/ESTRATEGIA_REFERENCIA.md" in text


def test_readme_default_profile_numbers_match_the_report() -> None:
    text = _readme()
    oos = _summary(REPORT, "breakeven_1r", "split")["btc"]
    fee2 = _summary(REPORT, "breakeven_1r", "oos_fee2")["btc"]

    assert f"PF {oos['profit_factor']:.2f} over {oos['trades']} trades" in text
    assert f"{oos['pnl_net']:+,.0f} USDT" in text
    assert f"{oos['pnl_without_top5']:+,.0f} USDT without the 5 best trades" in text
    assert f"At double fees PF {fee2['profit_factor']:.2f}" in text
    assert f"{fee2['pnl_without_top5']:,.0f} USDT" in text


def test_readme_quotes_the_old_baseline_and_the_binance_check() -> None:
    text = _readme()
    baseline = _summary(REPORT, "baseline", "split")["btc"]
    binance = _summary(BINANCE, "breakeven_1r", "split")["btc"]
    pooled_old = _summary(REPORT, "baseline", "split")["pooled"]
    pooled_new = _summary(REPORT, "breakeven_1r", "split")["pooled"]

    assert f"PF {baseline['profit_factor']:.2f} over {baseline['trades']} trades" in text
    assert f"PF {binance['profit_factor']:.2f} over {binance['trades']} trades" in text
    assert f"{binance['pnl_net']:+,.0f} USDT" in text
    assert f"{binance['pnl_without_top5']:+,.0f} USDT without the 5 best trades" in text
    assert f"PF {pooled_old['profit_factor']:.2f} over {pooled_old['trades']} trades" in text
    assert f"PF {pooled_new['profit_factor']:.2f} over {pooled_new['trades']} trades" in text
