"""The validation config preserves the strategy and separates the brakes."""

from pathlib import Path
from types import SimpleNamespace

from server.backtest import profile_fingerprint, research_fingerprint
from server.config import load_settings
from server.promotion import cost_metrics, daily_cap_rejections

ROOT = Path(__file__).resolve().parents[1]

EXECUTION = {"commission_per_unit_side": 0.049, "tick_size": 0.01, "tick_value": 0.01}


def _trade(units: int) -> SimpleNamespace:
    return SimpleNamespace(entry_price=100.0, stop_price=99.0, units=units, fees=0.049)


def test_la_config_de_validacion_quita_el_freno_y_conserva_lo_demas():
    settings = load_settings(ROOT / "config/okx-validation.json")

    # Since 0.2.61 the shipped paper profile runs the 4h channel trend preset.
    assert settings.strategy.id == "channel_trend"
    assert settings.strategy.timeframe == "4h"
    assert settings.strategy.params["channel"] == 30
    assert settings.strategy.params["adx_min"] == 25.0
    assert settings.execution.commission_per_unit_side == 0.0
    assert settings.execution.fee_taker_bps == 5.0
    assert settings.risk.soft_brakes is False
    assert settings.risk.max_drawdown_pct >= 100


def test_apretar_el_tope_de_operaciones_no_cambia_lo_que_se_mide():
    """The limit is a brake, not an investigation. Its value is not set here.

    If tomorrow it is lowered to 1-2 ops/day, the OOS sample would be silently trimmed:
    that the stop lives in the profile and not in the research footprint is the
    notice. The specific value is sent by the profile and can change without re-measurement."""
    valid = load_settings(ROOT / "config/okx-validation.json")
    apretado = valid.model_copy(deep=True)
    apretado.risk.max_trades_per_day = 1

    assert research_fingerprint(apretado) == research_fingerprint(valid)
    assert profile_fingerprint(apretado) != profile_fingerprint(valid)


def test_el_tope_de_unidades_se_cuenta_con_trades_sinteticos():
    """`trades_at_cap` is the size cap (`max_units_per_trade`), not the journal.

    It is always checked, without depending on artifacts in `data/`: two trades and
    one of them with the units at their maximum."""
    metrics = cost_metrics(
        [_trade(300), _trade(150)], EXECUTION, budget=300.0, max_units=300
    )

    assert metrics["trades"] == 2
    assert metrics["trades_at_cap"] == 1
    assert metrics["trades_at_units_cap"] == 1
    assert metrics["cap_rate"] == 0.5

    holgado = cost_metrics(
        [_trade(300), _trade(150)], EXECUTION, budget=300.0, max_units=1000
    )
    assert holgado["trades_at_units_cap"] == 0
    assert holgado["cap_rate"] == 0.0


def test_el_tope_diario_sale_de_los_rechazos_no_del_tamano():
    assert daily_cap_rejections(None) == 0
    assert daily_cap_rejections({"position_open": 12}) == 0
    assert daily_cap_rejections({"max_trades_reached": 7}) == 7


def test_la_config_de_validacion_solo_cambia_el_freno():
    """If the live profile changes, the validation must be updated with it."""
    live = load_settings(ROOT / "profiles/okx/config.json")
    valid = load_settings(ROOT / "config/okx-validation.json")

    assert valid.strategy == live.strategy
    assert valid.execution == live.execution
    assert valid.risk.initial_capital == live.risk.initial_capital

    live_risk = live.risk.model_dump()
    valid_risk = valid.risk.model_dump()
    changed = {key for key, value in live_risk.items() if valid_risk.get(key) != value}
    assert changed == {"max_drawdown_pct", "soft_brakes"}


def test_la_config_de_validacion_usa_la_promocion_del_perfil_vivo():
    """The old block pointed to the reference strategy and blocked the validated profile."""
    live = load_settings(ROOT / "profiles/okx/config.json")
    valid = load_settings(ROOT / "config/okx-validation.json")

    assert valid.promotion == live.promotion
    assert valid.promotion.required is False
    assert valid.promotion.mode == "reduce"
    assert valid.promotion.size_factor == 0.25
    assert valid.promotion.evidence == "data/research/promotion/profile-15m-2026-11-24.json"
    assert valid.promotion.cycle == "data/research/cycles/CYCLE-BOT-15M.json"


def test_el_perfil_vivo_declara_el_contrato_real_de_okx():
    from server.paper import _profile_contract_size

    live = load_settings(ROOT / "profiles/okx/config.json")
    instrument = live.instruments.by_symbol(live.instruments.primary)
    assert instrument.lot_size == 1
    assert instrument.min_notional is None
    # The real BTC-USDT-SWAP contract: 0.01 BTC per contract, tick 0.1, tick value 0.001.
    assert instrument.contract_size == 0.01
    assert instrument.tick_size == 0.1
    assert instrument.tick_value == 0.001
    assert instrument.venue_symbol == "BTC-USDT-SWAP"
    assert _profile_contract_size(ROOT / "profiles" / "okx") == 0.01


def test_un_contract_size_nulo_explicito_no_se_infiere(tmp_path):
    from server.paper import _profile_contract_size

    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "config.json").write_text(
        '{"instruments": {"primary": "BTC", "items": [{"symbol": "BTC", "contract_size": null, "tick_size": 0.1, "tick_value": 0.001}]}}',
        encoding="utf-8",
    )
    assert _profile_contract_size(profile) is None
