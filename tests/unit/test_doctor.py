from pares.api.doctor import build_doctor


def test_doctor_reports_ready_data_without_an_account():
    report = build_doctor(
        "0.2.46",
        "0.2.46",
        {
            "symbols": ["BTC", "ETH"],
            "reports": [{"name": "walkforward"}],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {"available": True, "source": "walkforward.json"},
    )
    assert report["version"] == "0.2.46"
    assert report["update"] == "current"
    assert report["browser"] == "connected"
    age = report["data"].pop("latest_bar_age")
    assert age.endswith("old")
    assert report["data"] == {
        "symbols": 2,
        "walkforward": True,
        "walkforward_windows": 0,
        "latest_oos": None,
        "reports": 1,
        "screen_reports": 0,
        "latest_screen": None,
        "source": "walkforward.json",
        "latest_bar": "2026-01-01",
        "quality": "passed",
        "quality_checks": 1,
        "quality_failed": 0,
    }
    assert report["missing"] == ["Everything needed for a paper run is present."]
    assert report["next_step"] == (
        "Open the walk-forward timeline, then check the cost hurdle and drawdown."
    )
    assert report["last_error"] == {"message": "No error recorded.", "cause": "None."}
    assert report["setup"]["score"] == 3
    assert report["setup"]["total"] == 5
    assert report["setup"]["first_gap"] == "fresh candle"
    assert report["setup"]["text"] == "First gap: fresh candle."


def test_doctor_scores_a_fresh_setup_and_names_all_five_facts():
    import time

    report = build_doctor(
        "0.2.57",
        "0.2.57",
        {
            "symbols": ["BTC"],
            "reports": [{"kind": "screen"}],
            "last_bar_ts": int(time.time() * 1000),
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {"available": True, "windows": []},
    )
    assert report["data"]["latest_bar_age"].endswith("old")
    assert report["setup"] == {
        "score": 5,
        "total": 5,
        "first_gap": None,
        "text": "All five saved facts pass.",
    }


def test_doctor_names_a_newer_release_and_missing_data():
    report = build_doctor(
        "0.2.45",
        "0.2.46",
        {"summary": {"symbols": [1, 2, 3]}, "reports": []},
        {"available": False},
        error="Walk-forward report: file is empty",
    )
    assert report["update"] == "newer"
    assert report["update_text"] == "Release 0.2.46 is newer."
    assert report["data"]["symbols"] == 3
    assert report["missing"] == [
        "No recent candle is visible. Run `pares backfill`.",
        "No saved walk-forward report. Run `pares walkforward --save`.",
        "No saved report manifest.",
    ]
    assert report["next_step"] == "Fix the first missing item above."
    assert report["last_error"]["message"] == "Walk-forward report: file is empty"
    assert report["last_error"]["cause"] == "Fix the first missing item above."


def test_a_failed_quality_report_is_named_with_a_command():
    report = build_doctor(
        "0.2.51",
        "0.2.51",
        {
            "symbols": ["BTC"],
            "reports": [{"name": "walkforward"}],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": False, "checks": [{"passed": False}, {"passed": True}]},
        },
        {"available": True},
    )
    assert report["data"]["quality"] == "failed"
    assert report["data"]["quality_failed"] == 1
    assert report["missing"] == [
        "The data quality report has failed checks. Run `pares verify-data`.",
    ]
    assert report["next_step"] == "Fix the first missing item above."


def test_doctor_reads_the_live_overview_shape_and_report_list():
    report = build_doctor(
        "0.2.51",
        "0.2.50",
        {
            "series": [
                {"symbol": "BTC", "market": "spot"},
                {"symbol": "BTC", "market": "perp"},
                {"symbol": "ETH", "market": "spot"},
            ],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": 73, "failed": 0},
        },
        {"available": True, "source": "walkforward.json"},
        reports_payload={"reports": [{"report": "a.json"}, {"report": "b.json"}]},
    )
    assert report["data"]["symbols"] == 2
    assert report["data"]["reports"] == 2
    assert report["data"]["quality"] == "passed"
    assert report["data"]["quality_checks"] == 73
    assert report["data"]["quality_failed"] == 0
    assert report["missing"] == ["Everything needed for a paper run is present."]


def test_doctor_names_the_window_count_and_latest_out_of_sample_day():
    report = build_doctor(
        "0.2.52",
        "0.2.52",
        {
            "symbols": ["BTC"],
            "reports": [{"name": "walkforward"}],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {
            "available": True,
            "windows": [
                {"index": 0, "oos_end": "2026-01-30"},
                {"index": 1, "oos_end": "2026-03-01"},
            ],
        },
    )
    assert report["data"]["walkforward_windows"] == 2
    assert report["data"]["latest_oos"] == "2026-03-01"
    assert report["missing"] == ["Everything needed for a paper run is present."]


def test_doctor_ignores_windows_without_an_out_of_sample_day():
    report = build_doctor(
        "0.2.52",
        "0.2.52",
        {
            "symbols": ["BTC"],
            "reports": [{"name": "walkforward"}],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {"available": True, "windows": [{"index": 0}, {"index": 1, "oos_end": ""}]},
    )
    assert report["data"]["walkforward_windows"] == 2
    assert report["data"]["latest_oos"] is None


def test_doctor_survives_a_failed_release_check():
    report = build_doctor("0.2.46", None, {}, {})
    assert report["update"] == "unknown"
    assert report["update_text"] == "Could not read the latest release."
    assert report["missing"][0].startswith("No market data.")


def test_doctor_reports_paper_mode_first():
    report = build_doctor(
        "0.2.53",
        "0.2.53",
        {
            "symbols": ["BTC"],
            "reports": [{"name": "walkforward"}],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {"available": True},
        mode="paper",
        live_enabled=False,
    )
    assert report["paper"] == {"mode": "paper", "live_enabled": False, "ok": True}
    assert report["missing"] == ["Everything needed for a paper run is present."]


def test_doctor_puts_a_live_flag_before_every_other_problem():
    report = build_doctor(
        "0.2.53",
        "0.2.53",
        {"symbols": [], "reports": []},
        {"available": False},
        mode="live",
        live_enabled=True,
    )
    assert report["paper"] == {"mode": "live", "live_enabled": True, "ok": False}
    assert report["missing"][0] == "Live mode is on. Stop and set live_enabled to false."
    assert report["next_step"] == "Fix the first missing item above."


def test_doctor_names_the_saved_screen_report():
    report = build_doctor(
        "0.2.55",
        "0.2.55",
        {
            "symbols": ["BTC"],
            "last_bar_ts": 1_767_225_600_000,
            "quality": {"passed": True, "checks": [{"passed": True}]},
        },
        {"available": True},
        reports_payload={
            "reports": [
                {"report": "walkforward_abc", "kind": "walkforward"},
                {"report": "screen_okx_perp_abc", "kind": "screen"},
            ],
        },
    )
    assert report["data"]["screen_reports"] == 1
    assert report["data"]["latest_screen"] == "screen_okx_perp_abc"


def test_doctor_states_the_saved_evidence_with_a_plain_majority():
    def doctor(windows):
        return build_doctor(
            "0.2.56",
            "0.2.56",
            {
                "symbols": ["BTC"],
                "last_bar_ts": 1_767_225_600_000,
                "quality": {"passed": True, "checks": [{"passed": True}]},
            },
            {"available": True, "windows": windows},
        )

    holds = doctor([{"net_usd": 10, "net_5x_usd": 5}] * 6)
    assert holds["evidence"]["state"] == "holds"
    assert holds["evidence"]["text"].startswith("6 of 6 positive, 6 of 6 clear 5x cost.")

    fragile = doctor([{"net_usd": 10, "net_5x_usd": -1}] * 6)
    assert fragile["evidence"]["state"] == "fragile"
    assert "6 of 6 fail at 5x cost" in fragile["evidence"]["text"]

    no_edge = doctor([{"net_usd": 10, "net_5x_usd": 5}] * 2
                     + [{"net_usd": -10, "net_5x_usd": -5}] * 4)
    assert no_edge["evidence"]["state"] == "no-edge"
    assert "4 of 6 windows end at or below zero" in no_edge["evidence"]["text"]

    thin = doctor([{"net_usd": 10, "net_5x_usd": 5}] * 2)
    assert thin["evidence"]["state"] == "thin"
    assert "Only 2 saved windows." in thin["evidence"]["text"]

    unknown = doctor([{"net_usd": 10}] * 6)
    assert unknown["evidence"]["state"] == "unknown"
    assert "No saved window carries a 5x cost bill" in unknown["evidence"]["text"]

    nothing = doctor([])
    assert nothing["evidence"]["state"] == "none"
