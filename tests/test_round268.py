"""Round 0.2.68: break-even 1R moves into the shipped 4h preset.

Checks:
* the default profile, the preset and the validation config carry break-even 1R
  and keep the rest of the rule unchanged;
* the two new optional strategy fields stay off by default;
* the pre-registration, the OKX report and the Binance re-check exist and the
  report rows carry the adopted numbers;
* the README research status quotes the new report.
"""

from __future__ import annotations

import json
from pathlib import Path

from server.config import load_settings
from server.strategy.channel_trend import ChannelTrendParams

ROOT = Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "docs" / "research"


def test_default_profile_and_preset_use_breakeven_1r() -> None:
    live = load_settings(ROOT / "profiles/okx/config.json")
    shipped = load_settings(ROOT / "config/okx-4h-trend.json")
    valid = load_settings(ROOT / "config/okx-validation.json")
    assert live.risk.breakeven_at_r == 1.0
    assert shipped.risk.breakeven_at_r == 1.0
    assert valid.risk.breakeven_at_r == 1.0
    assert live.risk.trail_after_r == 0.0
    assert live.strategy == shipped.strategy
    assert live.strategy.params["adx_min"] == 25.0
    assert live.strategy.params["channel"] == 30
    assert live.strategy.params["rr"] == 6.0
    assert live.live.live_enabled is False
    side = load_settings(ROOT / "profiles/okx-breakeven/config.json")
    assert side.risk.breakeven_at_r == 1.0
    assert side.live.live_enabled is False


def test_new_optional_filters_stay_off_by_default() -> None:
    params = ChannelTrendParams()
    assert params.filter_slope_bars == 0
    assert params.atr_pct_max == 0.0
    shipped = load_settings(ROOT / "config/okx-4h-trend.json")
    # 0.39.0: the walk-forward accepted the regime filter (BB width, ATR band,
    # slope and SMA separation) and it is now in the shipped preset.
    assert shipped.strategy.params["bbw_mode"] == "above"
    assert shipped.strategy.params["bbw_min"] == 3.0
    assert shipped.strategy.params["atr_pct_min"] == 0.5
    assert shipped.strategy.params["filter_slope_bars"] == 10
    assert shipped.strategy.params["ma_sep_min"] == 0.5
    assert "atr_pct_max" not in shipped.strategy.params


def test_round_268_reports_exist_and_show_the_adopted_lead() -> None:
    prereg = RESEARCH / "round-0.2.68-preregistration.md"
    report = json.loads((RESEARCH / "round-0.2.68-report.json").read_text(encoding="utf-8"))
    bnc = json.loads((RESEARCH / "round-0.2.68-binance-report.json").read_text(encoding="utf-8"))
    assert prereg.is_file()
    assert report["schema"] == "ezur-bot.round268.v1"
    assert len(report["runs"]) == 242
    assert not any(row.get("error") for row in report["runs"])
    base = report["summary"]["baseline|split"]
    be = report["summary"]["breakeven_1r|split"]
    assert be["btc"]["profit_factor"] > base["btc"]["profit_factor"]
    assert be["btc"]["pnl_net"] > base["btc"]["pnl_net"]
    assert be["pooled"]["profit_factor"] > base["pooled"]["profit_factor"]
    base_fee = report["summary"]["baseline|oos_fee2"]
    be_fee = report["summary"]["breakeven_1r|oos_fee2"]
    assert be_fee["btc"]["profit_factor"] > base_fee["btc"]["profit_factor"]
    assert bnc["schema"] == "ezur-bot.round268.binance.v1"
    assert len(bnc["runs"]) == 12
    assert bnc["summary"]["breakeven_1r|split"]["btc"]["profit_factor"] > 2.0


def test_readme_quotes_the_round_268_numbers() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    report = json.loads((RESEARCH / "round-0.2.68-report.json").read_text(encoding="utf-8"))
    btc = report["summary"]["breakeven_1r|split"]["btc"]
    fee2 = report["summary"]["breakeven_1r|oos_fee2"]["btc"]
    assert "docs/research/round-0.2.68.md" in text
    assert f"PF {btc['profit_factor']:.2f} over {btc['trades']} trades" in text
    assert f"{btc['pnl_net']:+,.0f} USDT" in text
    assert f"{btc['pnl_without_top5']:+,.0f} USDT without the 5 best trades" in text
    assert f"At double fees PF {fee2['profit_factor']:.2f}" in text
