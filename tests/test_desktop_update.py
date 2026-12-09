"""The update check must fail the process when it cannot check."""

from __future__ import annotations

import desktop
from server import update


def test_check_update_returns_nonzero_when_no_channel_is_configured(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop, "prepare_frozen_home", lambda: tmp_path)
    monkeypatch.setattr(desktop, "setup_logging", lambda debug: tmp_path / "desktop.log")
    monkeypatch.setattr(
        update,
        "current_status",
        lambda url, current: {"current": current, "error": update.UNCONFIGURED},
    )

    assert desktop.main(["--check-update"]) == 1
