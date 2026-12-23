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
REPORT_269 = ROOT / "docs" / "research" / "round-0.2.69-report.json"
POOL_269 = ROOT / "docs" / "research" / "round-0.2.69-corrected-pool.json"
REPORT_275 = ROOT / "docs" / "research" / "round-0.2.75-report.json"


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
    assert "docs/research/round-0.2.69.md" in text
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


def test_readme_quotes_the_forward_quarter_and_corrected_pool() -> None:
    text = _readme()
    report = json.loads(REPORT_269.read_text(encoding="utf-8"))
    btc = report["part_a"]["break_even_1r|split"]["btc"]
    fee = report["part_a"]["break_even_1r|fee2"]["btc"]
    eth = report["part_a"]["break_even_1r|split"]["eth"]
    pool = json.loads(POOL_269.read_text(encoding="utf-8"))["candidates"]

    assert f"PF {btc['profit_factor']:.2f} over {btc['trades']} trades" in text
    assert f"{btc['pnl_net']:+,.0f} USDT" in text
    assert f"{btc['pnl_without_top5']:+,.0f} USDT without the 5 best trades" in text
    assert f"PF {fee['profit_factor']:.2f} over {fee['trades']} trades" in text
    assert f"PF {eth['profit_factor']:.2f} over {eth['trades']} trades" in text
    assert f"PF {pool['break_even_1r|split']['pooled']['profit_factor']:.2f} over " \
           f"{pool['break_even_1r|split']['pooled']['trades']} trades" in text
    assert f"{pool['break_even_1r|fee2']['pooled']['pnl_net']:+,.0f} USDT" in text


def test_readme_quotes_the_round_275_report_and_presets() -> None:
    from server.presets import PRESETS

    text = _readme()
    report = json.loads(REPORT_275.read_text(encoding="utf-8"))
    runs = {(row["section"], row["candidate"], row["symbol"]): row for row in report["runs"]}

    assert "docs/research/round-0.2.75.md" in text
    assert REPORT_275.exists()
    base = runs[("risk", "base_r05", "BTC")]
    assert f"PF {base['profit_factor']:.2f}" in text
    assert f"{base['pnl_net']:+,.0f} USDT" in text
    balanced = runs[("risk", "trail4_pyr_r1", "BTC")]
    assert f"PF {balanced['profit_factor']:.2f}" in text
    assert f"{balanced['pnl_net']:+,.0f} USDT" in text
    eth = runs[("coins", "trail4_pyr_r1", "ETH")]
    assert f"{eth['pnl_net']:+,.0f} USDT" in text
    mc = report["monte_carlo"]
    assert f"median +{mc['return_pct']['median']:.2f}%" in text
    assert f"p5 {mc['return_pct']['p5']:.2f}%" in text
    for preset in PRESETS:
        assert f"{preset['measured']['pnl_net']:+,.0f}" in text


REPORT_276 = ROOT / "docs" / "research" / "round-0.2.76-report.json"


def test_readme_quotes_the_round_276_report_and_presets() -> None:
    from server.presets import PRESETS

    text = _readme()
    report = json.loads(REPORT_276.read_text(encoding="utf-8"))
    runs = {(row["section"], row["candidate"], row["symbol"]): row for row in report["runs"]}

    assert "docs/research/round-0.2.76.md" in text
    assert "docs/research/round-0.2.76-report.json" in text
    vol = runs[("vol_target", "vol_30", "BTC")]
    assert f"PF {vol['profit_factor']:.2f}" in text
    assert f"{vol['pnl_net']:+,.0f} USDT" in text
    portfolio = report["portfolio"]["portfolio_pass_5"]["summary"]
    assert f"{portfolio['pnl_net']:+,.0f} USDT" in text
    vol20 = report["portfolio"]["portfolio_pass_vol20"]["summary"]
    assert f"{vol20['pnl_net']:+,.0f} USDT" in text
    mc = report["monte_carlo"]["btc_balanced"]
    assert f"median +{mc['return_pct']['median']:.2f}%" in text
    assert f"p5 {mc['return_pct']['p5']:.2f}%" in text
    for preset in PRESETS:
        assert f"{preset['measured']['pnl_net']:+,.0f}" in text
