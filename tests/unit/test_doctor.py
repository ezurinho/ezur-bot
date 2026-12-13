from pares.api.doctor import build_doctor


def test_doctor_reports_ready_data_without_an_account():
    report = build_doctor(
        "0.2.46",
        "0.2.46",
        {"symbols": ["BTC", "ETH"], "reports": [{"name": "walkforward"}]},
        {"available": True, "source": "walkforward.json"},
    )
    assert report["version"] == "0.2.46"
    assert report["update"] == "current"
    assert report["browser"] == "connected"
    assert report["data"] == {
        "symbols": 2,
        "walkforward": True,
        "reports": 1,
        "source": "walkforward.json",
    }
    assert report["missing"] == ["Everything needed for a paper run is present."]
    assert report["last_error"] == {"message": "No error recorded.", "cause": "None."}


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
        "No saved walk-forward report. Run `pares walkforward --save`.",
        "No saved report manifest.",
    ]
    assert report["last_error"]["message"] == "Walk-forward report: file is empty"
    assert report["last_error"]["cause"] == "Fix the first missing item above."


def test_doctor_survives_a_failed_release_check():
    report = build_doctor("0.2.46", None, {}, {})
    assert report["update"] == "unknown"
    assert report["update_text"] == "Could not read the latest release."
    assert report["missing"][0].startswith("No market data.")
