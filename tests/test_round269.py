"""Round 0.2.69: forward paper quarter and real OKX contract sizes for the alts.

Checks:
* the pre-registration, forward report, corrected-pool report and contract
  specs file exist and agree with each other;
* the forward quarter compares break-even 1R against the profile without it on
  BTC, ETH and the pool, at 5 bps and 10 bps, and the holdout is not opened;
* the six new alts have real OKX contract specs and the pre-registered pool
  rule keeps ADA and DOT and drops DOGE, AVAX, LINK and LTC;
* the README research status quotes the round 0.2.69 report.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "docs" / "research"


def test_round_269_files_and_preregistration_hash_exist() -> None:
    prereg = RESEARCH / "round-0.2.69-preregistration.md"
    report = json.loads((RESEARCH / "round-0.2.69-report.json").read_text(encoding="utf-8"))
    pool = json.loads((RESEARCH / "round-0.2.69-corrected-pool.json").read_text(encoding="utf-8"))
    assert prereg.is_file()
    digest = hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["pre_registration_sha256"] == digest
    assert report["schema"] == "ezur-bot.round269.v1"
    assert report["forward"]["live_forward_trades"] == 0
    assert "2026-09-01..2026-12-01" in report["forward"]["quarter_window"]
    assert "2026-12-01..2027-05-31" in report["forward"]["sealed_holdout"]
    assert pool["schema"] == "ezur-bot.round269.correctedpool.v1"
    assert pool["kept_alts"] == ["ADA", "DOT"]


def test_forward_quarter_break_even_versus_baseline() -> None:
    report = json.loads((RESEARCH / "round-0.2.69-report.json").read_text(encoding="utf-8"))
    a = report["part_a"]
    base_btc = a["baseline|split"]["btc"]
    be_btc = a["break_even_1r|split"]["btc"]
    assert be_btc["trades"] == 7
    assert be_btc["profit_factor"] > 2.0
    assert be_btc["pnl_net"] > base_btc["pnl_net"]
    assert round(be_btc["pnl_without_top5"]) == -870
    be_fee = a["break_even_1r|fee2"]["btc"]
    assert be_fee["trades"] == 7
    assert be_fee["profit_factor"] > 1.0
    base_pool = a["baseline|split"]["pool11"]["pooled"]
    be_pool = a["break_even_1r|split"]["pool11"]["pooled"]
    assert be_pool["trades"] == 58
    assert be_pool["profit_factor"] > 2.0
    assert be_pool["pnl_net"] > base_pool["pnl_net"]
    eth = a["break_even_1r|split"]["eth"]
    assert eth["trades"] == 6
    assert eth["pnl_net"] > 0
    pool = json.loads((RESEARCH / "round-0.2.69-corrected-pool.json").read_text(encoding="utf-8"))
    assert round(pool["candidates"]["break_even_1r|split"]["pooled"]["pnl_net"]) == 924
    assert round(pool["candidates"]["break_even_1r|fee2"]["pooled"]["pnl_net"]) == -119


def test_okx_contract_specs_for_six_new_alts() -> None:
    specs = json.loads((ROOT / "data" / "okx" / "contract_specs.json").read_text(encoding="utf-8"))
    items = specs["instruments"]
    expected = {
        "DOGE": (1000.0, 1e-05, 0.01),
        "AVAX": (1.0, 0.001, 0.1),
        "LINK": (1.0, 0.001, 0.1),
        "LTC": (1.0, 0.01, 0.1),
        "ADA": (100.0, 0.0001, 0.1),
        "DOT": (1.0, 0.0001, 1.0),
    }
    for symbol, (ct_val, tick, lot) in expected.items():
        row = items[symbol]
        assert row["inst_id"] == f"{symbol}-USDT-SWAP"
        assert row["ct_val"] == ct_val
        assert row["tick_sz"] == tick
        assert row["lot_sz"] == lot
        assert row["ct_val_ccy"] == symbol
        assert row["state"] == "live"
    assert specs["fetched_utc"].startswith("2026-12-23")


def test_alt_pool_rule_keeps_ada_and_dot() -> None:
    report = json.loads((RESEARCH / "round-0.2.69-report.json").read_text(encoding="utf-8"))
    assert report["kept_alts"] == ["ADA", "DOT"]
    assert sorted(report["dropped_alts"]) == ["AVAX", "DOGE", "LINK", "LTC"]
    oos = report["part_b"]["break_even_1r|oos_split"]["per_symbol"]
    fee = report["part_b"]["break_even_1r|oos_fee2"]["per_symbol"]
    for symbol in report["kept_alts"]:
        assert oos[symbol]["trades"] >= 20
        assert oos[symbol]["profit_factor"] > 1.10
        assert oos[symbol]["pnl_net"] > 0
        assert fee[symbol]["profit_factor"] > 1.00
        assert fee[symbol]["pnl_net"] > 0
    for symbol in report["dropped_alts"]:
        assert not (oos[symbol]["trades"] >= 20 and oos[symbol]["profit_factor"] > 1.10
                    and oos[symbol]["pnl_net"] > 0 and fee[symbol]["profit_factor"] > 1.00
                    and fee[symbol]["pnl_net"] > 0)


def test_readme_quotes_the_round_269_numbers() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    report = json.loads((RESEARCH / "round-0.2.69-report.json").read_text(encoding="utf-8"))
    btc = report["part_a"]["break_even_1r|split"]["btc"]
    fee = report["part_a"]["break_even_1r|fee2"]["btc"]
    pool = json.loads((RESEARCH / "round-0.2.69-corrected-pool.json").read_text(encoding="utf-8"))
    corrected = pool["candidates"]["break_even_1r|split"]["pooled"]
    assert "docs/research/round-0.2.69.md" in text
    assert "docs/research/round-0.2.69-preregistration.md" in text
    assert f"PF {btc['profit_factor']:.2f} over {btc['trades']} trades" in text
    assert f"{btc['pnl_net']:+,.0f} USDT" in text
    assert f"PF {fee['profit_factor']:.2f} over {fee['trades']} trades" in text
    assert f"PF {corrected['profit_factor']:.2f} over {corrected['trades']} trades" in text
    assert f"{corrected['pnl_net']:+,.0f} USDT" in text
    assert "ADA" in text and "DOT" in text and "LTC" in text
