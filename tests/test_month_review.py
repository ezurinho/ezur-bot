"""Month in review: the summary figures, the markdown and the API routes."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.month_review import (
    build_month_review,
    month_review_markdown,
    previous_month,
)


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "month.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(
    store,
    pnl: float,
    exit_reason: str = "target",
    closed_ts: str = "2026-12-15T10:01:00Z",
    r_multiple: float | None = 1.0,
) -> int:
    opened = closed_ts[:10] + "T09:50:00Z"
    return store.insert_trade(
        TradeRecord(
            symbol="BTC",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=100.0 + pnl,
            opened_ts=opened,
            closed_ts=closed_ts,
            pnl_gross=pnl,
            pnl_net=pnl,
            fees=0.0,
            exit_reason=exit_reason,
            mode="paper",
            r_multiple=r_multiple,
        )
    )


def _row(pnl, closed_ts, exit_reason="target", r_multiple=1.0, trade_id=1):
    return {
        "id": trade_id,
        "pnl_net": pnl,
        "closed_ts": closed_ts,
        "exit_reason": exit_reason,
        "r_multiple": r_multiple,
    }


def test_previous_month_wraps_the_year():
    assert previous_month("2026-12") == "2026-11"
    assert previous_month("2026-01") == "2025-12"
    assert previous_month("2026-03") == "2026-02"


def test_empty_month_invents_nothing():
    review = build_month_review([], {}, "2026-12")
    assert review["month"] == "2026-12"
    assert review["trades"] == 0
    assert review["measured"] == 0
    assert review["net_pnl"] is None
    assert review["win_rate"] is None
    assert review["profit_factor"] is None
    assert review["avg_r"] is None
    assert review["best_day"] is None
    assert review["worst_day"] is None
    assert review["top_exit_reason"] is None
    assert review["best_tag"] is None
    assert review["worst_tag"] is None
    assert review["previous"]["month"] == "2026-11"
    assert review["previous"]["trades"] == 0
    text = month_review_markdown(review)
    assert "Trades: 0 (0 measured)" in text
    assert "net —" in text
    assert "Paper trading only. made by ezur" in text
    assert text.endswith("\n")


def test_summary_counts_wins_losses_and_flats():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", r_multiple=2.0, trade_id=1),
        _row(-4.0, "2026-12-01T11:00:00Z", "stop", -1.0, 2),
        _row(0.0, "2026-12-02T10:00:00Z", "session", 0.0, 3),
        _row(20.0, "2026-12-02T11:00:00Z", r_multiple=1.0, trade_id=4),
    ]
    review = build_month_review(rows, {}, "2026-12")
    assert review["trades"] == 4
    assert review["measured"] == 4
    assert review["wins"] == 2
    assert review["losses"] == 1
    assert review["flats"] == 1
    assert review["win_rate"] == pytest.approx(0.5)
    assert review["net_pnl"] == pytest.approx(26.0)
    assert review["profit_factor"] == pytest.approx(30.0 / 4.0, abs=0.0001)
    assert review["avg_r"] == pytest.approx(0.5)
    assert review["expectancy"] == pytest.approx(6.5)
    # Only the closes of the requested month are counted, whatever else arrives.
    assert build_month_review(rows + [_row(99.0, "2026-11-30T10:00:00Z", trade_id=9)], {}, "2026-12")[
        "net_pnl"
    ] == pytest.approx(26.0)


def test_previous_month_is_the_comparison():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", trade_id=1),
        _row(-5.0, "2026-11-10T10:00:00Z", "stop", -1.0, 2),
        _row(-3.0, "2026-11-11T10:00:00Z", "stop", -1.0, 3),
    ]
    review = build_month_review(rows, {}, "2026-12")
    assert review["trades"] == 1
    previous = review["previous"]
    assert previous["month"] == "2026-11"
    assert previous["trades"] == 2
    assert previous["net_pnl"] == pytest.approx(-8.0)
    assert previous["win_rate"] == pytest.approx(0.0)
    assert previous["expectancy"] == pytest.approx(-4.0)


def test_best_and_worst_day_ignore_unmeasured_days():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", trade_id=1),
        _row(-4.0, "2026-12-02T10:00:00Z", "stop", -1.0, 2),
        _row(5.0, "2026-12-02T11:00:00Z", trade_id=3),
        _row(None, "2026-12-03T10:00:00Z", "session", None, 4),
    ]
    review = build_month_review(rows, {}, "2026-12")
    assert review["best_day"] == {"date": "2026-12-01", "net_pnl": 10.0, "trades": 1}
    assert review["worst_day"] == {"date": "2026-12-02", "net_pnl": 1.0, "trades": 2}


def test_top_exit_reason_counts_and_breaks_ties_by_name():
    rows = [
        _row(1.0, "2026-12-01T10:00:00Z", "target", 1.0, 1),
        _row(1.0, "2026-12-01T11:00:00Z", "stop", 1.0, 2),
        _row(1.0, "2026-12-01T12:00:00Z", "session", 1.0, 3),
        _row(1.0, "2026-12-02T10:00:00Z", "", 1.0, 4),
    ]
    review = build_month_review(rows, {}, "2026-12")
    assert review["top_exit_reason"] == {"reason": "session", "trades": 1}
    more = rows + [_row(1.0, "2026-12-02T11:00:00Z", "stop", 1.0, 5)]
    assert build_month_review(more, {}, "2026-12")["top_exit_reason"] == {
        "reason": "stop",
        "trades": 2,
    }


def test_best_and_worst_tag_only_name_matching_signs():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", trade_id=1),
        _row(-6.0, "2026-12-02T10:00:00Z", "stop", -1.0, 2),
        _row(2.0, "2026-12-03T10:00:00Z", trade_id=3),
    ]
    journal = {
        "1": {"note": "", "tags": ["fomo"]},
        "2": {"note": "", "tags": ["fomo", "late"]},
        "3": {"note": "", "tags": ["plan"]},
    }
    review = build_month_review(rows, journal, "2026-12")
    assert review["best_tag"] == {"tag": "fomo", "net_pnl": 4.0, "trades": 2}
    assert review["worst_tag"] == {"tag": "late", "net_pnl": -6.0, "trades": 1}
    assert "Best tag: fomo (+4.0 on 2 trades)" in month_review_markdown(review)
    assert "Worst tag: late (-6.0 on 1 trades)" in month_review_markdown(review)


def test_markdown_prints_the_infinite_ratio_when_no_losses():
    rows = [_row(10.0, "2026-12-01T10:00:00Z", trade_id=1)]
    review = build_month_review(rows, {}, "2026-12")
    assert review["profit_factor"] is None
    assert "PF ∞" in month_review_markdown(review)


def test_markdown_carries_days_and_exit_reason():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", "target", 1.0, 1),
        _row(-4.0, "2026-12-02T10:00:00Z", "stop", -1.0, 2),
    ]
    review = build_month_review(rows, {}, "2026-12")
    text = month_review_markdown(review)
    assert "Month: 2026-12." in text
    assert "Best day: 2026-12-01 (+10.0 on 1 trades)" in text
    assert "Worst day: 2026-12-02 (-4.0 on 1 trades)" in text
    assert "Top exit reason: stop (1)" in text or "Top exit reason: target (1)" in text


def test_month_review_endpoint_summarises_the_month(pair):
    client, engine = pair
    win = _trade(engine.store, 10.0, "target", "2026-12-15T10:01:00Z", 2.0)
    loss = _trade(engine.store, -4.0, "stop", "2026-12-16T10:01:00Z", -1.0)
    _trade(engine.store, -8.0, "stop", "2026-11-20T10:01:00Z", -1.0)
    client.put(f"/api/journal/{win}", json={"note": "breakout", "tags": ["plan"]})
    client.put(f"/api/journal/{loss}", json={"note": "late", "tags": ["fomo"]})

    body = client.get("/api/stats/month-review?month=2026-12").json()
    assert body["month"] == "2026-12"
    assert body["start"].startswith("2026-12-01")
    assert body["end"].startswith("2027-01-01")
    assert body["trades"] == 2
    assert body["net_pnl"] == pytest.approx(6.0)
    assert body["best_tag"] == {"tag": "plan", "net_pnl": 10.0, "trades": 1}
    assert body["worst_tag"] == {"tag": "fomo", "net_pnl": -4.0, "trades": 1}
    assert body["previous"]["month"] == "2026-11"
    assert body["previous"]["trades"] == 1
    assert body["previous"]["net_pnl"] == pytest.approx(-8.0)


def test_month_review_markdown_endpoint(pair):
    client, engine = pair
    _trade(engine.store, 10.0, "target", "2026-12-15T10:01:00Z", 2.0)
    response = client.get("/api/stats/month-review.md?month=2026-12")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "# ezur bot month review" in response.text
    assert "net +10.0" in response.text
    assert "Paper trading only. made by ezur" in response.text


def test_month_review_rejects_a_bad_month(pair):
    client, _ = pair
    assert client.get("/api/stats/month-review?month=2026-13").status_code == 422
    assert client.get("/api/stats/month-review.md?month=nope").status_code == 422


def test_change_block_subtracts_the_previous_month():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", r_multiple=2.0, trade_id=1),
        _row(-5.0, "2026-11-10T10:00:00Z", "stop", -1.0, 2),
        _row(-3.0, "2026-11-11T10:00:00Z", "stop", -1.0, 3),
    ]
    review = build_month_review(rows, {}, "2026-12")
    change = review["change"]
    assert change["trades"] == -1
    assert change["measured"] == -1
    assert change["net_pnl"] == pytest.approx(10.0 - (-8.0))
    assert change["win_rate"] == pytest.approx(1.0)
    assert change["avg_r"] == pytest.approx(2.0 - (-1.0))
    assert change["expectancy"] == pytest.approx(10.0 - (-4.0))


def test_change_is_none_when_either_month_has_no_money():
    empty = build_month_review([], {}, "2026-12")
    assert empty["change"]["trades"] == 0
    assert empty["change"]["measured"] == 0
    assert empty["change"]["net_pnl"] is None
    assert empty["change"]["win_rate"] is None
    assert empty["change"]["avg_r"] is None
    assert empty["change"]["expectancy"] is None

    # Current month measured, previous empty: the trade count still compares,
    # the money does not invent a baseline of zero.
    first = build_month_review([_row(10.0, "2026-12-01T10:00:00Z")], {}, "2026-12")
    assert first["change"]["trades"] == 1
    assert first["change"]["net_pnl"] is None
    assert first["change"]["win_rate"] is None
    assert "net —" in month_review_markdown(first)


def test_markdown_prints_the_change_line():
    rows = [
        _row(10.0, "2026-12-01T10:00:00Z", r_multiple=2.0, trade_id=1),
        _row(-4.0, "2026-11-10T10:00:00Z", "stop", -1.0, 2),
    ]
    text = month_review_markdown(build_month_review(rows, {}, "2026-12"))
    assert (
        "Change vs previous: trades 0 · net +14.0 · win rate +100.0 pts · "
        "avg R +3.0 · expectancy +14.0"
    ) in text
    # The change line sits above the previous-month section, not inside it.
    assert text.index("Change vs previous:") < text.index("## previous month")


def test_month_review_endpoint_carries_the_change(pair):
    client, engine = pair
    _trade(engine.store, 10.0, "target", "2026-12-15T10:01:00Z", 2.0)
    _trade(engine.store, -8.0, "stop", "2026-11-20T10:01:00Z", -1.0)
    body = client.get("/api/stats/month-review?month=2026-12").json()
    change = body["change"]
    assert change["trades"] == 0
    assert change["net_pnl"] == pytest.approx(18.0)
    assert change["win_rate"] == pytest.approx(1.0)
    assert change["expectancy"] == pytest.approx(18.0)
    markdown = client.get("/api/stats/month-review.md?month=2026-12").text
    assert "Change vs previous: trades 0 · net +18.0" in markdown
