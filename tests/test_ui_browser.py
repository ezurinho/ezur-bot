"""Walk the dashboard in a real browser: the screens a user clicks, not the DOM.

The test needs Playwright and its Chromium build. It is skipped, with the
reason, on a machine that does not have them.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The server answers `/` from the built dashboard. A clean checkout has no
# `dist/` (it is not committed), so the walk would start a server that 404s
# every page. Skip with that reason instead of failing the whole suite.
DASHBOARD = ROOT / "frontend" / "dist" / "index.html"

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - the skip below is the assertion
    sync_playwright = None


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for(url: str, seconds: float = 30.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise AssertionError(f"the dashboard did not answer on {url}")


def _text(page) -> str:
    return page.evaluate("document.body.innerText")


def _mc_fit(page) -> dict:
    """Measure the Monte Carlo model controls against the card box."""
    return page.evaluate(
        "() => { const card = document.querySelector('[data-monte-carlo]');"
        " if (!card) return { ok: false, parts: 0, bad: ['no card'] };"
        " const box = card.getBoundingClientRect();"
        " const parts = [...card.querySelectorAll('.mc-field, .mc-model-note, .mc-cell')];"
        " const bad = parts.filter((el) => { const r = el.getBoundingClientRect();"
        " return r.left < box.left - 1 || r.right > box.right + 1; })"
        " .map((el) => (el.className || '?') + ' ' + Math.round(el.getBoundingClientRect().left)"
        " + '-' + Math.round(el.getBoundingClientRect().right));"
        " return { ok: parts.length >= 7 && bad.length === 0, parts: parts.length,"
        " box: [Math.round(box.left), Math.round(box.right)], bad }; }"
    )


def _wait_mc_fit(page, message: str, timeout_ms: int = 15000) -> None:
    """Wait for the Monte Carlo card layout to settle, then assert it fits."""
    deadline = time.monotonic() + timeout_ms / 1000.0
    while True:
        fit = _mc_fit(page)
        if fit["ok"]:
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f"{message}: {fit}")
        page.wait_for_timeout(150)


def _set_lot(page, value: str, timeout_ms: int = 30000) -> None:
    """Fill the lot size and wait for the lot rounding cell.

    The field is controlled by React: if a re-render lands between the fill and
    the state update, the value snaps back and no request goes out. Fill again
    when the field lost the value, and report the field and the card on timeout.
    """
    field = page.locator("[data-mc-lot]")
    cell = page.locator("[data-mc-cell='lot']")
    deadline = time.monotonic() + timeout_ms / 1000.0
    filled = False
    while True:
        if cell.count() > 0:
            return
        if time.monotonic() >= deadline:
            card = page.locator("[data-monte-carlo]")
            shown = field.input_value(timeout=1000) if field.count() else None
            text = card.inner_text() if card.count() else ""
            raise AssertionError(
                f"the lot rounding cell did not appear for lot {value!r}: "
                f"field shows {shown!r}, card says {text[:400]!r}"
            )
        if field.count() == 0:
            page.wait_for_timeout(250)
            continue
        if not filled or field.input_value(timeout=1000) != value:
            field.fill(value)
            filled = True
        page.wait_for_timeout(250)


def _seed_journal_trades(profile: Path) -> dict:
    """Return the first trade row; seed four rows on today's date."""
    import sqlite3

    day = time.strftime("%Y-%m-%d")
    conn = sqlite3.connect(profile / "terminal.db")
    try:
        for index, reason in enumerate(("target", "stop", "manual", "target"), start=1):
            conn.execute(
                """INSERT OR IGNORE INTO trades (
                    id, symbol, side, units, entry_price, exit_price, opened_ts, closed_ts,
                    pnl_gross, fees, pnl_net, r_multiple, exit_reason, mode
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    index, "BTC", "long", 1, 100.0, 101.0,
                    f"{day}T10:0{index}:00+00:00", f"{day}T10:0{index}:00+00:00",
                    1.0, 0.0, 1.0 if reason != "stop" else -1.0, 1.0, reason, "paper",
                ),
            )
        conn.commit()
        row = conn.execute(
            "SELECT id, pnl_net, r_multiple FROM trades ORDER BY id LIMIT 1"
        ).fetchone()
        return {"id": row[0], "pnl_net": float(row[1] or 0.0), "r_multiple": row[2]}
    finally:
        conn.close()


def _seed_history_trades(profile: Path) -> None:
    """Deterministic closed history in the past so the stats pages have rows.

    The browser walk used to depend on the live demo engine to fill the
    database. That engine runs on its own clock and its trade ids collided with
    the rows the journal test seeds, so the history is written once here, with
    ids well above the seeded ones.
    """
    import sqlite3
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc).replace(microsecond=0)
    rows = [
        (1.2, 6), (-1.0, 9), (0.8, 4), (-1.5, 11), (1.0, 3), (-1.0, 7),
        (0.6, 13), (1.4, 5), (-1.0, 8), (0.9, 10), (-1.2, 12), (1.1, 2),
    ]
    conn = sqlite3.connect(profile / "terminal.db")
    try:
        for index, (r_multiple, minutes) in enumerate(rows):
            closed = (now - timedelta(days=9 - index)).replace(hour=14, minute=0, second=0)
            opened = closed - timedelta(minutes=minutes)
            gross = round(r_multiple * 5.0, 4)
            fees = 0.7
            conn.execute(
                """INSERT OR IGNORE INTO trades (
                    id, symbol, side, units, entry_price, exit_price, opened_ts, closed_ts,
                    pnl_gross, fees, pnl_net, r_multiple, exit_reason, mode
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    100 + index, "PRIMARY", "long" if index % 2 == 0 else "short", 5,
                    100.0, round(100.0 + r_multiple, 2), opened.isoformat(), closed.isoformat(),
                    gross, fees, round(gross - fees, 4), r_multiple,
                    "target" if r_multiple > 0 else "stop", "paper",
                ),
            )
        conn.commit()
    finally:
        conn.close()


def _day_calendar_row(port: int, month: str, day: str) -> dict:
    with urllib.request.urlopen(
        f"http://127.0.0.1:{port}/api/stats/calendar?month={month}", timeout=10
    ) as response:
        payload = json.loads(response.read().decode("utf-8"))
    for row in payload.get("days", []):
        if row.get("date") == day:
            return row
    return {"trades": 0, "net_pnl": None}


@unittest.skipUnless(sync_playwright is not None, "Playwright is not installed")
@unittest.skipUnless(DASHBOARD.is_file(), "the dashboard is not built")
class BrowserWalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="ezur-ui-")
        profile = Path(cls.tmp.name) / "demo"
        shutil.copytree(ROOT / "profiles" / "demo", profile)
        for leftover in profile.glob("terminal.lock*"):
            leftover.unlink()
        # The walk drives the dashboard with fake snapshots and reads its own
        # seeded rows. A live engine running in the same server would write its
        # own trades into that database and take the ids the seed uses, so it
        # is turned off for this profile only.
        demo_config = profile / "config.json"
        if demo_config.is_file():
            config = json.loads(demo_config.read_text(encoding="utf-8"))
            config["auto_start"] = False
            demo_config.write_text(json.dumps(config), encoding="utf-8")
        cls.port = _free_port()
        # No update check during the walk: the background updater would call
        # GitHub while the tests run and add noise to the server log.
        env = dict(os.environ, EZUR_OPEN="0", EZUR_UPDATE_CHECK="0", PYTHONUNBUFFERED="1")
        env.pop("EZUR_HOST", None)
        # Server output goes to a file, not a PIPE: nobody reads a PIPE while
        # the walks run, and once its buffer fills uvicorn blocks on the next
        # log line and every later navigation hangs.
        cls.server_log = Path(cls.tmp.name) / "server.log"
        cls.server_log_handle = open(cls.server_log, "wb")
        cls.server = subprocess.Popen(
            [sys.executable, "run.py", "--profile", str(profile), "--port", str(cls.port)],
            cwd=ROOT,
            env=env,
            stdout=cls.server_log_handle,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            _wait_for(f"http://127.0.0.1:{cls.port}/")
        except AssertionError:
            cls.server.kill()
            cls.server_log_handle.flush()
            output = cls.server_log.read_text(encoding="utf-8", errors="replace")[-2000:]
            raise AssertionError(f"the dashboard did not start:\n{output}") from None
        cls.shots = Path(cls.tmp.name) / "shots"
        cls.shots.mkdir()
        cls.profile = profile
        _seed_history_trades(profile)

    def tearDown(self) -> None:
        # The journal walk seeds four real rows so the journal endpoints have a
        # trade to attach to. Leaving them in the profile changes the engine
        # state of the next walk in this class (a start with today's trades
        # answers 409), so they go away right after each test.
        import sqlite3

        conn = sqlite3.connect(self.profile / "terminal.db")
        try:
            conn.execute("DELETE FROM trade_journal")
            day = time.strftime("%Y-%m-%d")
            conn.execute(
                "DELETE FROM trades WHERE symbol = 'BTC' AND entry_price = 100.0 "
                "AND exit_price = 101.0 AND r_multiple = 1.0 AND closed_ts LIKE ?",
                (f"{day}T10:0%+00:00",),
            )
            conn.commit()
        finally:
            conn.close()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.terminate()
        try:
            cls.server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            cls.server.kill()
        cls.server_log_handle.close()
        cls.tmp.cleanup()

    def test_daily_report_downloads_a_file_from_the_button(self) -> None:
        """The button must produce a real download, not only a DOM node."""
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        today = time.strftime("%Y-%m-%d")
        snapshot = {
            "type": "snapshot",
            "v": 1,
            "ts": now,
            "data": {
                "status": "running",
                "mode": "paper",
                "session": {
                    "id": f"{today}:CRYPTO24",
                    "label": "CRYPTO24",
                    "is_open": True,
                    "open_ts": f"{today}T00:00:00",
                    "close_ts": f"{today}T23:59:59",
                    "phase": "open",
                },
                "data": {
                    "provider": "okx", "quality": "ok",
                    "last_bar_ts": now, "staleness_ms": 0, "bars_available": 8,
                },
                "instruments": [{
                    "symbol": "BTC", "role": "primary", "enabled": True,
                    "tick_size": 0.01, "tick_value": 0.00001, "point_value": None,
                    "currency": "USDT", "decimals": 2,
                }],
                "quotes": {"BTC": {
                    "last": 59417.2, "bid": 59417.1, "ask": 59417.2,
                    "change": 40.9, "change_pct": 0.07, "ts": now,
                }},
                "chart": {
                    "primary": "BTC", "timeframe": "15m", "timeframes": ["15m"],
                    "candles": [], "series": [], "zones": [], "markers": [],
                },
                "strategy": {
                    "id": "reference", "name": "Reference (unvalidated)",
                    "version": "0.1.0", "state": "idle", "state_label": "Engine stopped",
                    "phases": [], "metrics": {}, "signal": None,
                    "rejection": None, "rejections": {},
                },
                "position": None,
                "orders": [],
                "risk": {
                    "equity": 25008, "open_risk": 0, "daily_pnl": 8, "daily_trades": 3,
                    "blocked": False, "block_reason": None, "block_count": 0,
                    "limits": {
                        "initial_capital": 25000, "risk_per_trade_pct": 1.06,
                        "max_daily_loss_pct": 2, "daily_loss_limit": 500,
                        "max_trades_per_day": 8, "loss_streak_cooldown_min": 240,
                    },
                },
                "promotion": None,
                "stats": {"closed": {"trades": 3}, "equity": []},
                "day_stats": {"trades": 3},
                "rejections": {},
                "settings": {},
                "ui": {"panels": [], "theme": "dark", "locale": "en"},
            },
        }
        trades = [
            {"id": 1, "symbol": "BTC", "closed_ts": now, "pnl_net": 12, "fees": 1, "exit_reason": "target"},
            {"id": 2, "symbol": "BTC", "closed_ts": now, "pnl_net": -4, "fees": 1, "exit_reason": "stop"},
            {"id": 3, "symbol": "ETH", "closed_ts": now, "pnl_net": 0, "fees": 1, "exit_reason": "manual"},
            {"id": 4, "symbol": "SOL", "closed_ts": "2020-01-01T12:00:00", "pnl_net": 6, "fees": 1, "exit_reason": "target"},
        ]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            # The live socket would replace the seeded snapshot. Stop it so the
            # test names the data it checks.
            page.add_init_script(
                "window.WebSocket = class { constructor() { this.readyState = 0; } close() {} }")
            page.route(
                "**/api/status",
                lambda route: route.fulfill(
                    status=200, content_type="application/json", body=json.dumps(snapshot)))
            page.route(
                "**/api/trades*",
                lambda route: route.fulfill(
                    status=200, content_type="application/json", body=json.dumps(trades)))
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            page.locator("[data-simple-hero]").wait_for(state="visible", timeout=20000)
            page.wait_for_timeout(400)
            page.screenshot(path=str(self.shots / "start-1440.png"), full_page=True)
            # Since 0.2.27 the detailed cards live under "More details".
            page.locator("[data-simple-more] > summary").click()
            budget = page.locator("[data-risk-budget]")
            budget.wait_for(state="visible", timeout=15000)
            budget_text = budget.inner_text()
            self.assertIn("500 left to lose today", budget_text)
            self.assertIn("5 trades left", budget_text)
            self.assertIn("0 of 500 loss budget used", budget_text)
            self.assertEqual(budget.get_by_role("progressbar").count(), 2)
            clock = page.locator("[data-session-clock]")
            clock.wait_for(state="visible", timeout=15000)
            clock_text = clock.inner_text()
            self.assertIn("Risk day resets in", clock_text)
            self.assertIn("00:00 UTC", clock_text)
            self.assertIn("No open position", clock_text)
            self.assertEqual(clock.get_attribute("role"), "timer")
            page.screenshot(path=str(self.shots / "start-more-1440.png"), full_page=True)
            button = page.locator("[data-daily-report]")
            button.wait_for(state="visible", timeout=15000)
            with page.expect_download(timeout=15000) as info:
                button.click()
            download = info.value
            self.assertEqual(download.suggested_filename, f"ezur-daily-{today}.txt")
            body = Path(download.path()).read_text(encoding="utf-8")
            self.assertIn(f"Day: {today}", body)
            self.assertIn("Operations: 3", body)
            self.assertIn("Net: 8", body)
            self.assertIn("made by ezur", body)

            # The full session report adds risk limits, position and the close list.
            full = page.locator("[data-session-report]")
            full.wait_for(state="visible", timeout=15000)
            with page.expect_download(timeout=15000) as full_info:
                full.click()
            full_download = full_info.value
            self.assertEqual(full_download.suggested_filename, f"ezur-session-{today}.txt")
            full_body = Path(full_download.path()).read_text(encoding="utf-8")
            self.assertIn("ezur bot session report", full_body)
            self.assertIn(f"Day: {today}", full_body)
            self.assertIn("Equity: 25008", full_body)
            self.assertIn("Daily P&L: +8", full_body)
            self.assertIn("Risk per trade: 1.06%", full_body)
            self.assertIn("Daily loss limit: 2%", full_body)
            self.assertIn("No open position", full_body)
            self.assertIn("Operations: 3", full_body)
            self.assertIn("recent closes", full_body)
            self.assertIn("· target · +12", full_body)
            self.assertIn("· stop · -4", full_body)
            self.assertIn("made by ezur", full_body)

            # The daily card groups the closes the user just saw in the report.
            daily = page.locator(".daily-panel")
            daily.wait_for(state="visible", timeout=15000)
            self.assertIn("daily net result", daily.inner_text().lower())
            self.assertEqual(daily.locator(".daily-bar").count(), 1)
            self.assertEqual(daily.locator(".daily-total").inner_text(), "+8")

            # The pair chart must respond to the range the user picks.
            panel = page.locator("[data-pair-performance]")
            self.assertEqual(panel.locator("[data-pair-row]").count(), 3)
            leaders = panel.locator("[data-pair-leaders]")
            leaders.wait_for(state="visible", timeout=15000)
            leaders_text = leaders.inner_text()
            self.assertIn("Best net", leaders_text)
            self.assertIn("BTC +8", leaders_text)
            self.assertIn("Most resilient", leaders_text)
            self.assertIn("BTC 2.00×", leaders_text)
            weekdays = panel.locator("[data-pair-weekdays]")
            weekdays.wait_for(state="visible", timeout=15000)
            self.assertEqual(weekdays.locator("[data-pair-weekday]").count(), 7)
            self.assertIn("Net result by weekday", weekdays.inner_text())
            page.screenshot(path="/tmp/ezur-pair-leaders.png", full_page=True)
            panel.get_by_label("From").fill(today)
            panel.get_by_label("From").press("Tab")
            panel.get_by_label("To").fill(today)
            panel.get_by_label("To").press("Tab")
            page.wait_for_timeout(200)
            self.assertEqual(panel.locator("[data-pair-row]").count(), 2)
            self.assertEqual(
                panel.locator("[data-pair-row]").first.get_attribute("data-pair-row"), "BTC")
            panel.get_by_label("To").fill("")
            panel.get_by_label("To").press("Tab")
            panel.get_by_label("From").fill("2030-01-01")
            panel.get_by_label("From").press("Tab")
            page.wait_for_timeout(200)
            self.assertIn("No measured closes in this range.", panel.inner_text())
            panel.get_by_role("button", name="Show all").click()
            self.assertEqual(panel.locator("[data-pair-row]").count(), 3)

            # Record: outcome filter and CSV export are visible in basic mode.
            page.get_by_role("button", name="Record").first.click()
            page.wait_for_selector("[data-outcome='wins']", timeout=15000)
            self.assertTrue(page.locator("[data-history-csv]").is_visible())
            self.assertEqual(page.locator("[data-history-csv]").inner_text().strip(), "export csv")
            table_rows = page.locator(".dynamic-table tbody tr")
            self.assertEqual(table_rows.count(), 4)
            page.locator("[data-outcome='wins']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 2)
            self.assertIn("showing 2 of 4 trades", page.locator("[data-outcome-note]").inner_text())
            page.locator("[data-outcome='losses']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 1)
            self.assertIn("showing 1 of 4 trades", page.locator("[data-outcome-note]").inner_text())
            page.locator("[data-outcome='all']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 4)
            self.assertEqual(page.locator("[data-outcome-note]").count(), 0)

            # Journal: a note and tags saved on the server, shown in the table.
            first_trade = _seed_journal_trades(self.profile)
            first_id = first_trade["id"]
            page.locator(f"[data-journal-open='{first_id}']").click()
            editor = page.locator("[data-journal-editor]")
            editor.wait_for(state="visible", timeout=10000)
            page.locator("[data-journal-note]").fill("late entry after the break")
            page.locator("[data-journal-tags]").fill("fomo, Late, fomo")
            page.locator("[data-journal-save]").click()
            page.wait_for_selector(".journal-cell-note", timeout=10000)
            self.assertIn("late entry after the break", page.locator(".journal-cell-note").inner_text())
            self.assertEqual(page.locator("[data-journal-editor]").count(), 0)
            self.assertEqual(page.locator(".journal-tag").all_inner_texts(), ["fomo", "late"])
            self.assertEqual(page.locator("[data-journal-tag='fomo']").count(), 1)
            self.assertEqual(page.locator("[data-journal-tag='late']").count(), 1)

            # Saved in SQLite: the note and tags survive a full page reload.
            page.reload(wait_until="load")
            page.get_by_role("button", name="Record").first.click()
            page.wait_for_selector(".journal-cell-note", timeout=15000)
            self.assertIn("late entry after the break", page.locator(".journal-cell-note").inner_text())

            # Journal insights: per-tag table; clicking a tag filters the table.
            page.wait_for_selector("[data-journal-insights]", timeout=10000)
            insight_row = page.locator("[data-insight-row='fomo']")
            insight_row.wait_for(state="visible", timeout=10000)
            insight_text = insight_row.inner_text()
            pnl = first_trade["pnl_net"]
            self.assertIn("fomo", insight_text)
            self.assertIn("100%" if pnl > 0 else "0%", insight_text)
            self.assertIn(f"{pnl:+.2f}" if pnl > 0 else f"{pnl:.2f}", insight_text)
            self.assertIn(str(int(round(first_trade["r_multiple"] or 0))), insight_text)
            page.locator("[data-insight-tag='fomo']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 1)
            self.assertEqual(page.locator("[data-insight-tag='fomo']").get_attribute("aria-pressed"), "true")
            page.locator("[data-insight-tag='fomo']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 4)

            # Journal tag rename: the insight row renames a tag on the server,
            # and the insights table, the tag chips and the export follow it.
            page.locator("[data-insight-rename='late']").click()
            rename_input = page.locator("[data-tag-rename-input]")
            rename_input.wait_for(state="visible", timeout=10000)
            rename_input.fill("delayed")
            page.locator("[data-tag-rename-save]").click()
            page.wait_for_selector("[data-tag-rename-note]", timeout=10000)
            self.assertIn(
                "renamed late to delayed on 1 trade",
                page.locator("[data-tag-rename-note]").inner_text(),
            )
            page.wait_for_selector("[data-insight-row='delayed']", timeout=10000)
            self.assertEqual(page.locator("[data-insight-row='late']").count(), 0)
            self.assertEqual(page.locator("[data-tag-rename]").count(), 0)
            self.assertEqual(page.locator("[data-journal-tag='delayed']").count(), 1)
            self.assertEqual(page.locator("[data-journal-tag='late']").count(), 0)

            # Monthly calendar: today's seeded closes show on the grid and filter
            # the table. The date is taken from the clock, not hardcoded.
            cell = page.locator(f"[data-calendar-day='{today}']")
            cell.wait_for(state="visible", timeout=10000)
            self.assertIn("has-trades", cell.get_attribute("class") or "")
            cell_text = cell.inner_text()
            day_row = _day_calendar_row(self.port, today[:7], today)
            day_net = round(day_row["net_pnl"] or 0)
            self.assertIn(str(int(today[8:10])), cell_text)
            self.assertIn(f"+{day_net}" if day_net > 0 else str(day_net), cell_text)
            cell.click()
            page.wait_for_timeout(150)
            day_note = page.locator("[data-day-note]")
            self.assertIn(f"day {today}", day_note.inner_text())
            self.assertIn("showing 3 of 4 trades", day_note.inner_text())
            self.assertEqual(table_rows.count(), 3)
            page.locator("[data-calendar-clear]").click()
            page.wait_for_timeout(150)
            self.assertEqual(page.locator("[data-day-note]").count(), 0)
            # A month without trades is honest and the arrows move the grid title.
            month_before = page.locator("[data-month-calendar] h3").inner_text()
            page.locator("[data-calendar-next]").click()
            page.wait_for_timeout(200)
            month_after = page.locator("[data-month-calendar] h3").inner_text()
            self.assertNotEqual(month_before, month_after)
            page.locator("[data-calendar-today]").click()
            page.wait_for_timeout(200)
            self.assertEqual(page.locator("[data-month-calendar] h3").inner_text(), month_before)

            # Week in review: numbers from this week, copy line and markdown download.
            week_card = page.locator("[data-week-review]")
            week_card.wait_for(state="visible", timeout=10000)
            week_text = week_card.inner_text()
            self.assertIn("3 trades", week_text)
            self.assertIn("+8.00", week_text)
            self.assertIn("win rate 33%", week_text)
            page.locator("[data-week-copy]").click()
            page.wait_for_selector("[data-week-copy-note]", timeout=10000)
            with page.expect_download(timeout=10000) as week_info:
                page.locator("[data-week-download]").click()
            self.assertTrue(week_info.value.suggested_filename.endswith(".md"))
            week_body = Path(week_info.value.path()).read_text(encoding="utf-8")
            self.assertIn("ezur bot week in review", week_body)
            self.assertIn("This week", week_body)
            self.assertIn("3 trades · net +8 · win rate 33%", week_body)

            # Journal export: markdown with the tag summary and the saved note.
            with page.expect_download(timeout=10000) as journal_info:
                page.locator("[data-journal-export]").first.click()
            self.assertEqual(journal_info.value.suggested_filename, "ezur-journal.md")
            journal_body = Path(journal_info.value.path()).read_text(encoding="utf-8")
            self.assertIn("# ezur bot journal", journal_body)
            self.assertIn("note: late entry after the break", journal_body)
            self.assertIn("| fomo |", journal_body)

            page.locator("[data-journal-tag='fomo']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 1)
            self.assertIn("showing 1 of 4 trades", page.locator("[data-tag-note]").inner_text())
            page.locator("[data-journal-tag='all']").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 4)

            # Text search covers symbol, reason, result and the journal note or tag.
            search = page.locator("[data-history-search]")
            search.fill("late entry")
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 1)
            self.assertIn("showing 1 of 4 trades", page.locator("[data-search-note]").inner_text())
            search.fill("eth")
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 1)
            self.assertIn("manual", table_rows.first.inner_text())
            search.fill("nope-nothing")
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 0)
            self.assertIn("No trades match the search", page.locator(".empty").inner_text())
            page.locator("[data-search-clear]").click()
            page.wait_for_timeout(150)
            self.assertEqual(table_rows.count(), 4)
            self.assertEqual(page.locator("[data-search-note]").count(), 0)

            # The full report carries the note and tags of the day's closes.
            page.get_by_role("button", name="Start").first.click()
            full_note = page.locator("[data-session-report]")
            full_note.wait_for(state="visible", timeout=15000)
            with page.expect_download(timeout=15000) as note_info:
                full_note.click()
            note_body = Path(note_info.value.path()).read_text(encoding="utf-8")
            self.assertIn("note: late entry after the break", note_body)
            self.assertIn("tags: fomo, delayed", note_body)

            # Editing pre-fills the form; clearing a note removes the tag chips.
            page.get_by_role("button", name="Record").first.click()
            page.wait_for_selector(".journal-cell-note", timeout=15000)
            page.locator(f"[data-journal-open='{first_id}']").click()
            self.assertEqual(page.locator("[data-journal-note]").input_value(), "late entry after the break")
            self.assertEqual(page.locator("[data-journal-tags]").input_value(), "fomo, delayed")
            page.locator("[data-journal-note]").fill("edited after review")
            page.locator("[data-journal-save]").click()
            page.wait_for_function(
                "document.querySelector('.journal-cell-note')?.textContent === 'edited after review'",
                timeout=10000,
            )
            page.locator(f"[data-journal-open='{first_id}']").click()
            page.locator("[data-journal-clear]").click()
            page.wait_for_function(
                "document.querySelectorAll('.journal-cell-note').length === 0",
                timeout=10000,
            )
            self.assertEqual(page.locator("[data-journal-tag='fomo']").count(), 0)
            page.wait_for_function(
                "document.querySelectorAll('[data-journal-insights]').length === 0",
                timeout=10000,
            )
            browser.close()

    def test_system_alerts_and_strategy_comparison_cards(self) -> None:
        """The two dashboard panels load, export, refresh and fit on a phone."""
        comparison = {
            "dataset": {
                "name": "BTC_1m.csv",
                "label": "data/BTC_1m.csv",
                "id": "seed-abc123",
                "rows": 420,
                "note": "seed dataset · same engine, fees and risk as paper · not a live result or a recommendation",
            },
            "active": "reference",
            "generated_at": "2026-12-16T06:00:00+00:00",
            "rows": [
                {
                    "strategy_id": "reference",
                    "strategy_version": "0.1.0",
                    "active": True,
                    "trades": 12,
                    "metrics": {
                        "trades": 12,
                        "win_rate": 0.5833,
                        "profit_factor": 1.75,
                        "expectancy_r": 0.31,
                        "max_drawdown": 42.5,
                        "pnl_net": 310.25,
                        "pnl_gross": 340.0,
                        "fees": 29.75,
                        "top5_share": 0.4,
                    },
                    "gates": {"verdict": "fail", "failed": ["G5_profit_factor"], "not_measured": []},
                    "equity": [0, 10, 5, 22, 31],
                },
                {
                    "strategy_id": "donchian",
                    "strategy_version": "0.1.0",
                    "active": False,
                    "trades": 0,
                    "metrics": {
                        "trades": 0,
                        "win_rate": None,
                        "profit_factor": None,
                        "expectancy_r": 0.0,
                        "max_drawdown": 0.0,
                        "pnl_net": 0.0,
                        "pnl_gross": 0.0,
                        "fees": 0.0,
                        "top5_share": None,
                    },
                    "gates": {"verdict": "fail", "failed": ["G1_min_trades"], "not_measured": ["G8_stress"]},
                    "equity": [],
                },
            ],
        }
        critical = {
            "status": "critical",
            "summary": "2 active alerts",
            "thresholds": {"drawdown_alert_pct": 5.0, "drawdown_critical_pct": 10.0},
            "checked_at": "2026-12-16T06:00:00+00:00",
            "alerts": [
                {"id": "feed_stale", "severity": "critical", "title": "market feed stale", "detail": "no new candle for 1900 s", "value": 1900},
                {"id": "drawdown", "severity": "warning", "title": "drawdown above limit", "detail": "equity is 6.20% below its peak", "value": 6.2},
            ],
            "history": [
                {
                    "id": "feed_stale", "severity": "critical", "title": "market feed stale",
                    "detail": "no new candle for 1900 s", "first_seen": "2026-12-16T05:30:00+00:00",
                    "last_seen": "2026-12-16T05:59:00+00:00", "resolved_at": "2026-12-16T05:59:30+00:00",
                    "acked_at": None, "count": 1,
                },
            ],
            "checks": {
                "engine_status": "running", "engine_mode": "paper", "ready": False,
                "ready_reasons": ["feed_stale"], "last_bar_age_s": 1900,
                "feed_status": "ok", "feed_record_age_s": 10, "recent_errors": 0,
                "recent_error_window_min": 15, "drawdown_pct": 6.2,
                "drawdown_alert_pct": 5.0, "notifier_failed": 0, "notifier_dropped": 0,
            },
        }
        critical_acked = {
            **critical,
            "alerts": [dict(alert, acked=(alert["id"] == "drawdown")) for alert in critical["alerts"]],
            "history": [dict(item, acked_at="2026-12-16T06:01:00+00:00") if item["id"] == "drawdown" else item for item in critical["history"]],
        }
        healthy = {
            **critical,
            "status": "ok",
            "summary": "all systems normal",
            "alerts": [],
            "history": [],
            "checks": {**critical["checks"], "ready": True, "ready_reasons": [], "drawdown_pct": 1.1},
        }
        risk_panel = {
            "status": "attention",
            "generated_at": "2026-12-16T10:00:00+00:00",
            "mode": "paper",
            "engine_status": "running",
            "blocked": False,
            "points": 3,
            "equity": 95000,
            "peak_equity": 100000,
            "current_drawdown_pct": -5.0,
            "max_drawdown_pct": 9.0,
            "max_drawdown_usd": 9000,
            "recovery_pct": 5.26,
            "underwater": True,
            "worst_periods": [
                {
                    "depth_pct": 9.0, "peak_equity": 100000, "trough_equity": 91000,
                    "peak_ts": "2026-12-16T10:00:00+00:00", "trough_ts": "2026-12-16T10:05:00+00:00",
                    "recovered": False, "duration_s": 300, "recovery_s": None,
                },
            ],
            "drawdown_alert_pct": 5.0,
            "drawdown_critical_pct": 10.0,
            "window": "all",
            "windows": ["24h", "7d", "all"],
            "range_start": None,
            "thresholds": {"drawdown_alert_pct": 5.0, "drawdown_critical_pct": 10.0},
            "curve": [
                {"ts": "2026-12-16T10:00:00+00:00", "equity": 100000, "peak": 100000, "drawdown_pct": 0},
                {"ts": "2026-12-16T10:05:00+00:00", "equity": 91000, "peak": 100000, "drawdown_pct": -9.0},
                {"ts": "2026-12-16T10:10:00+00:00", "equity": 95000, "peak": 100000, "drawdown_pct": -5.0},
            ],
            "risk": {
                "equity": 95000, "open_risk": 250, "open_risk_pct": 0.26, "daily_pnl": -100,
                "daily_trades": 1, "daily_loss_limit": 250, "daily_loss_used": 100,
                "daily_loss_pct_used": 40.0, "trades_pct_used": 25.0, "risk_per_trade_pct": 0.25,
                "max_daily_loss_pct": 1.0, "max_trades_per_day": 4, "max_drawdown_limit_pct": 2.5,
                "initial_capital": 25000, "consecutive_losses": 1, "no_trade_after_consecutive_losses": 3,
            },
            "auto_preset": {
                "risk_per_trade_pct": 0.5, "max_daily_loss_pct": 2.0, "max_trades_per_day": 2,
                "no_trade_after_consecutive_losses": 0, "cooldown_minutes": 0,
                "max_concurrent_positions": 1, "reasons": ["no history yet: small size until there is a sample"],
            },
            "note": "paper/realized equity curve · read-only · not a live order or a recommendation",
        }
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            alert_calls = {"count": 0}
            compare_calls = {"count": 0}
            risk_calls = {"count": 0, "windows": []}
            ack_calls = {"bodies": [], "after": 0}
            threshold_calls = {"bodies": []}
            risk_export_calls: list[str] = []

            def alerts_route(route):
                alert_calls["count"] += 1
                if ack_calls["bodies"] and alert_calls["count"] == ack_calls["after"] + 1:
                    body = critical_acked
                elif ack_calls["bodies"] and alert_calls["count"] == ack_calls["after"] + 2:
                    body = healthy
                else:
                    body = critical
                route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

            def ack_route(route):
                ack_calls["after"] = alert_calls["count"]
                ack_calls["bodies"].append(json.loads(route.request.post_data or "{}"))
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"acked": 1, "id": "drawdown", "acked_at": "2026-12-16T06:01:00+00:00"}),
                )

            def compare_route(route):
                compare_calls["count"] += 1
                route.fulfill(status=200, content_type="application/json", body=json.dumps(comparison))

            def risk_route(route):
                risk_calls["count"] += 1
                window = "all"
                if "window=" in route.request.url:
                    window = route.request.url.split("window=")[1].split("&")[0]
                risk_calls["windows"].append(window)
                panel = dict(risk_panel)
                panel["window"] = window if window in {"24h", "7d"} else "all"
                route.fulfill(status=200, content_type="application/json", body=json.dumps(panel))

            def risk_export_route(route):
                risk_export_calls.append(route.request.url)
                window = "all"
                if "window=" in route.request.url:
                    window = route.request.url.split("window=")[1].split("&")[0]
                payload = {"format": "ezur-bot.risk-drawdown.v1", **risk_panel, "window": window}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))

            def thresholds_route(route):
                body = json.loads(route.request.post_data or "{}")
                threshold_calls["bodies"].append(body)
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"saved": True, "thresholds": body}),
                )

            page.route("**/api/dashboard/alerts", alerts_route)
            page.route("**/api/dashboard/alerts/ack", ack_route)
            page.route("**/api/dashboard/alerts/thresholds", thresholds_route)
            page.route("**/api/dashboard/risk*", risk_route)
            page.route("**/api/dashboard/risk/export*", risk_export_route)
            page.route("**/api/strategies/comparison", compare_route)
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            page.locator("[data-simple-hero]").wait_for(state="visible", timeout=20000)
            page.locator("[data-simple-more] > summary").click()

            alerts = page.locator("[data-system-alerts]")
            alerts.wait_for(state="visible", timeout=20000)
            page.wait_for_selector("[data-alert-id='feed_stale']", timeout=15000)
            self.assertEqual(alerts.get_attribute("data-status"), "critical")
            self.assertIn("2 active alerts", alerts.inner_text())
            self.assertIn("no new candle for 1900 s", alerts.inner_text())
            self.assertEqual(alerts.locator("[data-alert-id]").count(), 2)
            self.assertEqual(alerts.locator("[data-alerts-history] [data-history-id]").count(), 1)
            self.assertIn("resolved", alerts.locator("[data-alerts-history]").inner_text())
            page.locator("[data-alert-ack='drawdown']").click()
            page.wait_for_selector("[data-alert-acked]", timeout=15000)
            self.assertEqual(ack_calls["bodies"], [{"id": "drawdown"}])
            self.assertEqual(alerts.locator("[data-alert-id]").count(), 2)
            with page.expect_download(timeout=15000) as history_download:
                page.locator("[data-alerts-history-csv]").click()
            history_csv = Path(history_download.value.path()).read_text(encoding="utf-8")
            self.assertIn("id,severity,title,state,count,first_seen,last_seen,resolved_at,acked_at,detail", history_csv)
            self.assertIn("feed_stale,critical,market feed stale,resolved,1,", history_csv)
            page.locator("[data-alerts-refresh]").click()
            page.wait_for_selector("[data-alerts-ok]", timeout=15000)
            self.assertEqual(alerts.get_attribute("data-status"), "ok")
            self.assertIn("all systems normal", alerts.inner_text())
            self.assertGreaterEqual(alert_calls["count"], 2)
            self.assertIn("at 1.10% drawdown: below alert (not saved)", alerts.locator("[data-alert-threshold-preview]").inner_text())
            alerts.locator("[data-alert-threshold-alert]").fill("7.5")
            alerts.locator("[data-alert-threshold-critical]").fill("14")
            alerts.locator("[data-alert-thresholds-save]").click()
            alerts.locator("[data-alert-thresholds-msg]").wait_for(state="visible", timeout=10000)
            self.assertEqual(threshold_calls["bodies"], [{"drawdown_alert_pct": 7.5, "drawdown_critical_pct": 14}])
            self.assertIn("saved 7.5% / 14%", alerts.locator("[data-alert-thresholds-msg]").inner_text())
            self.assertIn("at 6.20% drawdown: below alert", alerts.locator("[data-alert-threshold-preview]").inner_text())

            compare = page.locator("[data-strategy-compare]")
            compare.wait_for(state="visible", timeout=20000)
            reference = page.locator("[data-compare-row='reference']")
            reference.wait_for(state="visible", timeout=15000)
            self.assertEqual(compare.locator("[data-compare-row]").count(), 2)
            ref_text = reference.inner_text()
            self.assertIn("active", ref_text)
            self.assertIn("58.3%", ref_text)
            self.assertIn("0.31 R", ref_text)
            self.assertIn("G5_profit_factor", ref_text)
            self.assertIn("not a live result", compare.inner_text())
            self.assertTrue(reference.locator("svg.compare-spark").count() == 1)
            self.assertEqual(page.locator("[data-compare-row='donchian'] svg.compare-spark").count(), 0)
            page.locator("[data-compare-sort]").select_option("name")
            page.wait_for_timeout(150)
            self.assertEqual(
                [item.get_attribute("data-compare-row") for item in compare.locator("[data-compare-row]").all()],
                ["donchian", "reference"],
            )
            self.assertIn("sorted by name", compare.locator("[data-compare-foot]").inner_text())
            page.locator("[data-compare-sort]").select_option("server")
            page.wait_for_timeout(150)
            self.assertEqual(
                [item.get_attribute("data-compare-row") for item in compare.locator("[data-compare-row]").all()],
                ["reference", "donchian"],
            )

            with page.expect_download(timeout=15000) as download_info:
                page.locator("[data-compare-csv]").click()
            download = download_info.value
            self.assertTrue(download.suggested_filename.endswith(".csv"))
            csv_text = Path(download.path()).read_text(encoding="utf-8")
            self.assertIn("strategy_id,active,trades,win_rate_pct,expectancy_r,max_drawdown,pnl_net,verdict,failed_gates", csv_text)
            self.assertIn("reference,yes,12,58.33,0.31,42.5,310.25,fail,G5_profit_factor", csv_text)
            self.assertIn("donchian,no,0", csv_text)

            with page.expect_download(timeout=15000) as json_download_info:
                page.locator("[data-compare-json]").click()
            json_download = json_download_info.value
            self.assertTrue(json_download.suggested_filename.endswith(".json"))
            exported = json.loads(Path(json_download.path()).read_text(encoding="utf-8"))
            self.assertEqual(exported["format"], "ezur-bot.strategy-comparison.v1")
            self.assertEqual(exported["active"], "reference")
            self.assertEqual([row["strategy_id"] for row in exported["rows"]], ["reference", "donchian"])

            page.locator("[data-compare-refresh]").click()
            page.wait_for_timeout(300)
            self.assertGreaterEqual(compare_calls["count"], 2)

            risk = page.locator("[data-risk-drawdown]")
            risk.wait_for(state="visible", timeout=20000)
            self.assertEqual(risk.get_attribute("data-status"), "attention")
            risk_text = risk.inner_text()
            self.assertIn("risk & drawdown", risk_text)
            self.assertIn("-5.0%", risk_text)
            self.assertIn("9.0%", risk_text)
            self.assertIn("9,000 USD", risk_text)
            self.assertIn("auto preset: no history yet", risk_text)
            self.assertIn("configured drawdown cap 2.5%", risk_text)
            self.assertIn("needs +5.26% to recover peak 100,000", risk_text)
            self.assertIn("worst periods", risk_text)
            self.assertIn("-9.0%", risk_text)
            self.assertIn("open 5m", risk_text.lower())
            self.assertEqual(risk.locator("svg").count(), 1)
            page.locator("[data-risk-refresh]").click()
            page.wait_for_timeout(300)
            self.assertGreaterEqual(risk_calls["count"], 2)
            page.locator("[data-risk-window='24h']").click()
            page.wait_for_timeout(300)
            self.assertIn("24h", risk_calls["windows"])
            self.assertIn("24h ·", risk.inner_text())
            self.assertEqual(page.locator("[data-risk-window='24h']").get_attribute("aria-pressed"), "true")
            with page.expect_download(timeout=15000) as risk_download_info:
                page.locator("[data-risk-csv]").click()
            risk_download = risk_download_info.value
            self.assertTrue(risk_download.suggested_filename.endswith(".csv"))
            risk_csv = Path(risk_download.path()).read_text(encoding="utf-8")
            self.assertTrue(risk_csv.startswith("ts,equity,peak,drawdown_pct"))
            self.assertIn("95000,100000,-5", risk_csv.replace(".0", ""))
            with page.expect_download(timeout=15000) as risk_json_info:
                page.locator("[data-risk-json]").click()
            risk_json_download = risk_json_info.value
            self.assertTrue(risk_json_download.suggested_filename.endswith(".json"))
            risk_json = json.loads(Path(risk_json_download.path()).read_text(encoding="utf-8"))
            self.assertEqual(risk_json["format"], "ezur-bot.risk-drawdown.v1")
            self.assertEqual(risk_json["current_drawdown_pct"], -5)
            self.assertEqual(risk_json["window"], "24h")
            self.assertEqual(len(risk_export_calls), 1)
            self.assertIn("format=json", risk_export_calls[0])
            self.assertIn("window=24h", risk_export_calls[0])

            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(overflow, 1, "the Start page overflows at 1440 px")
            page.screenshot(path=str(self.shots / "features-1440.png"), full_page=True)

            page.set_viewport_size({"width": 360, "height": 800})
            page.wait_for_timeout(300)
            small = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(small, 1, "the Start page overflows at 360 px")
            page.screenshot(path=str(self.shots / "features-360.png"), full_page=True)
            browser.close()

    def test_start_page_fits_360(self) -> None:
        """The new budget card must not push the page sideways at 360 px."""
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 800})
            # The live socket keeps the network busy; wait for load and let the
            # explicit locator waits below say when the snapshot arrived.
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            page.get_by_role("button", name="Start").first.click()
            page.locator("[data-simple-hero]").wait_for(state="visible", timeout=20000)
            page.locator("[data-simple-more] > summary").click()
            page.locator("[data-risk-budget]").wait_for(state="visible", timeout=20000)
            clock = page.locator("[data-session-clock]")
            clock.wait_for(state="visible", timeout=20000)
            self.assertIn("Risk day resets in", clock.inner_text())
            guard = page.locator("[data-risk-guard]")
            guard.wait_for(state="visible", timeout=20000)
            self.assertIn("open risk", guard.inner_text().lower())
            # The guard must sit inside its card and inside the viewport.
            inside = guard.evaluate(
                "el => { const card = el.closest('.simple-card');"
                " const a = el.getBoundingClientRect(); const b = card.getBoundingClientRect();"
                " return a.left >= b.left - 1 && a.right <= b.right + 1 && b.right <= window.innerWidth + 1; }")
            self.assertTrue(inside, "the risk guard escapes the card at 360 px")
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(overflow, 1, "the Start page overflows at 360 px")
            shot_dir = Path(os.environ.get("EZUR_SHOT_DIR", str(self.shots)))
            shot_dir.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(shot_dir / "ezur-bot-360x800.png"), full_page=True)
            browser.close()

    def test_every_tab_is_english_and_whole(self) -> None:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.route(
                "**/api/stats/walk-forward?*",
                lambda route: route.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps({"windows": [], "combinations": [], "ranking": [], "strategy": "reference", "note": "stubbed"}),
                ),
            )
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            for label in ("Start", "Record", "Settings"):
                page.get_by_role("button", name=label).first.click()
                page.wait_for_timeout(300)
                page.screenshot(path=str(self.shots / f"{label.lower()}.png"), full_page=True)
                text = _text(page)
                self.assertNotIn("Bloqueado", text)
                self.assertNotIn("Operativa habilitada", text)
                self.assertNotRegex(text, r"(?<![\d-])0 %")
                self.assertNotIn("order(s)", text)
                self.assertNotIn("Duration of braking", text)
            page.get_by_role("button", name="ADVANCED").first.click()
            page.wait_for_timeout(500)
            page.screenshot(path=str(self.shots / "advanced.png"), full_page=True)
            page.get_by_role("button", name="Statistics").first.click()
            page.wait_for_timeout(400)
            page.get_by_role("button", name="Time in trade").first.click()
            page.wait_for_selector("[data-hold-time]", timeout=20000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(self.shots / "time-in-trade.png"), full_page=True)
            stats_text = _text(page)
            self.assertIn("Time in trade", stats_text)
            self.assertIn("Under 15m", stats_text)
            self.assertIn("Most trades", stats_text)
            self.assertIn("Paper data only. made by ezur.", stats_text)
            table = page.locator("table caption", has_text="Time in trade")
            self.assertEqual(table.count(), 1, "the screen-reader table is missing")
            text = _text(page)
            self.assertNotIn("Bloqueado", text)
            self.assertNotIn("determinista", text)
            self.assertNotIn("order(s)", text)
            self.assertNotIn("·1", text)
            self.assertNotIn("would be-", text)
            # The gauge must round its money, not print cents.
            self.assertNotRegex(text, r"\d+\.\d\d / \d+ USD")
            # Statistics · Performance: the streak card and the summary export.
            page.get_by_role("button", name="Performance").first.click()
            page.wait_for_selector("[data-streaks]", timeout=20000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(self.shots / "performance-streaks.png"), full_page=True)
            perf_text = _text(page)
            self.assertIn("Streaks and behaviour", perf_text)
            self.assertIn("Current run", perf_text)
            export = page.locator("[data-stats-summary-csv]")
            self.assertEqual(export.count(), 1, "the summary export link is missing")
            self.assertIn("/api/stats/summary.csv", export.get_attribute("href") or "")
            geometry = page.evaluate(
                "() => { const card = document.querySelector('[data-streaks]');"
                " const cells = [...card.querySelectorAll('.streak-cell')];"
                " const box = card.getBoundingClientRect();"
                " return {cells: cells.length,"
                " inside: cells.every((el) => { const r = el.getBoundingClientRect();"
                " return r.left >= box.left - 1 && r.right <= box.right + 1; })}; }")
            self.assertEqual(geometry["cells"], 3, "the streak card lost a cell")
            self.assertTrue(geometry["inside"], "a streak cell left the card")
            # The header cut the P&L at 1440 px before this pass.
            overflow = page.evaluate(
                "() => { const el = document.querySelector('.top-bar');"
                " return el ? el.scrollWidth - el.clientWidth : 0; }")
            self.assertLessEqual(overflow, 1, "the top bar overflows")
            # 1280 is a common laptop width; the stale chip used to cut the
            # version and the P&L here.
            narrow = browser.new_page(viewport={"width": 1280, "height": 800})
            narrow.route(
                "**/api/stats/walk-forward?*",
                lambda route: route.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps({"windows": [], "combinations": [], "ranking": [], "strategy": "reference", "note": "stubbed"}),
                ),
            )
            narrow.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            narrow.get_by_role("button", name="ADVANCED").first.click()
            narrow.wait_for_timeout(400)
            small = narrow.evaluate(
                "() => { const el = document.querySelector('.top-bar');"
                " return el ? el.scrollWidth - el.clientWidth : 0; }")
            self.assertLessEqual(small, 1, "the top bar overflows at 1280")
            narrow.close()
            # The stall notice was a permanent toast over the risk card; the
            # hero already carries that warning. A transient toast is fine.
            self.assertEqual(
                page.locator(".toast", has_text="market stopped coming").count(), 0)
            for label in ("Start", "Pause", "Stop engine"):
                page.get_by_role("button", name=label).first.click()
                page.wait_for_timeout(200)
            page.get_by_role("button", name="SIMPLE").first.click()
            page.wait_for_timeout(300)
            page.get_by_role("button", name="Settings").first.click()
            page.wait_for_timeout(300)
            page.get_by_role("button", name="Save settings").first.click()
            page.wait_for_timeout(500)
            self.assertNotIn("Bloqueado", _text(page))
            browser.close()
        self.assertTrue(any(self.shots.iterdir()))


    def test_position_sizer_and_monte_carlo_cards(self) -> None:
        update_body = {
            "current": "0.1.80",
            "latest": "0.1.81",
            "available": True,
            "url": "https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.81",
            "notes": "- one short line\n- another short line",
            "local_notes": None,
            "checked_at": None,
            "error": None,
        }
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.route(
                "**/api/update",
                lambda route: route.fulfill(
                    status=200, content_type="application/json", body=json.dumps(update_body)
                ),
            )
            # The walk-forward grid is a CPU job this walk never checks; stub it so
            # it does not compete with the next tests on a slow machine.
            walk_forward_stub = json.dumps({
                "windows": [], "combinations": [], "ranking": [], "strategy": "reference",
                "note": "stubbed in the browser walk",
            })
            page.route(
                "**/api/stats/walk-forward?*",
                lambda route: route.fulfill(
                    status=200, content_type="application/json", body=walk_forward_stub
                ),
            )
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            page.locator("[data-simple-hero]").wait_for(state="visible", timeout=20000)
            page.locator("[data-simple-more] > summary").click()
            sizer = page.locator("[data-position-sizer]")
            sizer.wait_for(state="visible", timeout=15000)
            self.assertIn("Enter a stop price", sizer.inner_text())
            page.locator("[data-sizer-entry]").fill("100")
            page.locator("[data-sizer-stop]").fill("95")
            page.wait_for_selector("[data-sizer-cell='units']", timeout=10000)
            units = page.locator("[data-sizer-cell='units']").inner_text()
            self.assertIn(" u", units)
            page.locator("[data-sizer-target]").fill("110")
            page.wait_for_selector("[data-sizer-cell='reward']", timeout=10000)
            self.assertIn("R", page.locator("[data-sizer-cell='reward']").inner_text())
            sizer_geometry = page.evaluate(
                "() => { const card = document.querySelector('[data-position-sizer]');"
                " const box = card.getBoundingClientRect();"
                " const cells = [...card.querySelectorAll('.sizer-cell')];"
                " return cells.length > 0 && cells.every((el) => { const r = el.getBoundingClientRect();"
                " return r.left >= box.left - 1 && r.right <= box.right + 1; }); }")
            self.assertTrue(sizer_geometry, "a sizer cell left the card")
            # The update chip with "current -> next" must not push the top bar.
            overflow = page.evaluate(
                "() => { const el = document.querySelector('.top-bar');"
                " return el ? el.scrollWidth - el.clientWidth : 0; }")
            self.assertLessEqual(overflow, 1, "the top bar overflows with an update available")
            page.get_by_role("button", name="ADVANCED").first.click()
            page.wait_for_timeout(400)
            page.get_by_role("button", name="Statistics").first.click()
            page.wait_for_timeout(400)
            page.get_by_role("button", name="Performance").first.click()
            page.wait_for_selector("[data-monte-carlo]", timeout=20000)
            page.wait_for_selector("[data-mc-cell='median']", timeout=20000)
            page.wait_for_timeout(300)
            card = page.locator("[data-monte-carlo]")
            card_text = card.inner_text()
            self.assertIn("monte carlo", card_text.lower())
            self.assertIn("not a forecast", card_text)
            self.assertEqual(card.locator(".mc-cell").count(), 5)
            mc_geometry = page.evaluate(
                "() => { const card = document.querySelector('[data-monte-carlo]');"
                " const box = card.getBoundingClientRect();"
                " const cells = [...card.querySelectorAll('.mc-cell')];"
                " return cells.every((el) => { const r = el.getBoundingClientRect();"
                " return r.left >= box.left - 1 && r.right <= box.right + 1; }); }")
            self.assertTrue(mc_geometry, "a Monte Carlo cell left the card")
            page.locator("[data-monte-carlo-resample]").click()
            page.wait_for_function(
                "() => (document.querySelector('[data-monte-carlo]')?.innerText || '').includes('seed 2')",
                timeout=10000,
            )
            # A lot coarser than every recorded size skips the trades and puts
            # the rounded expectation next to the unrounded one.
            _set_lot(page, "10")
            lot_text = page.locator("[data-mc-cell='lot']").inner_text()
            self.assertIn("lot rounding", lot_text.lower())
            self.assertIn("lot 10", lot_text)
            self.assertIn("\u2192", lot_text)
            self.assertIn("skipped", lot_text)
            # A mean block length replays runs of consecutive closes.
            page.locator("[data-mc-block]").select_option("5")
            page.wait_for_function(
                "() => (document.querySelector('[data-monte-carlo]')?.innerText || '')"
                ".includes('block 5 trades')",
                timeout=15000,
            )
            self.assertIn(
                "consecutive closes", page.locator("[data-mc-model-note]").inner_text()
            )
            _wait_mc_fit(page, "a Monte Carlo model control left the card")
            page.screenshot(path=str(self.shots / "monte-carlo-1440.png"), full_page=True)
            narrow = browser.new_page(viewport={"width": 390, "height": 844})
            narrow.route(
                "**/api/stats/walk-forward?*",
                lambda route: route.fulfill(
                    status=200, content_type="application/json", body=walk_forward_stub
                ),
            )
            narrow.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            narrow.locator("[data-simple-hero]").wait_for(state="visible", timeout=20000)
            narrow.locator("[data-simple-more] > summary").click()
            narrow.locator("[data-position-sizer]").wait_for(state="visible", timeout=15000)
            narrow.locator("[data-sizer-entry]").fill("100")
            narrow.locator("[data-sizer-stop]").fill("95")
            narrow.wait_for_selector("[data-sizer-cell='units']", timeout=10000)
            sideways = narrow.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(sideways, 1, "the start page overflows sideways at 390")
            narrow.screenshot(path=str(self.shots / "sizer-390.png"), full_page=True)
            # The Monte Carlo model controls and the sixth cell fit at 390.
            narrow.get_by_role("button", name="ADVANCED").first.click()
            narrow.wait_for_timeout(400)
            narrow.get_by_role("button", name="Statistics").first.click()
            narrow.wait_for_timeout(400)
            narrow.get_by_role("button", name="Performance").first.click()
            narrow.wait_for_selector("[data-mc-cell='median']", timeout=20000)
            _set_lot(narrow, "10")
            narrow.locator("[data-mc-block]").select_option("5")
            narrow.wait_for_function(
                "() => (document.querySelector('[data-monte-carlo]')?.innerText || '')"
                ".includes('block 5 trades')",
                timeout=15000,
            )
            narrow_sideways = narrow.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(narrow_sideways, 1, "the statistics page overflows sideways at 390")
            _wait_mc_fit(narrow, "a Monte Carlo model control left the card at 390")
            narrow.screenshot(path=str(self.shots / "monte-carlo-390.png"), full_page=True)
            browser.close()

    def test_walk_forward_lab_fits_1440_and_390(self) -> None:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            page.get_by_role("button", name="ADVANCED").first.click()
            page.wait_for_timeout(400)
            page.get_by_role("button", name="Statistics").first.click()
            page.wait_for_timeout(300)
            page.get_by_role("button", name="Performance").first.click()
            page.locator("[data-wf-row]").first.wait_for(state="visible", timeout=30000)
            card = page.locator("[data-walk-forward]")
            self.assertEqual(card.locator("[data-wf-cell]").count(), 5)
            self.assertEqual(card.locator("[data-wf-row]").count(), 2)
            self.assertEqual(card.locator("[data-wf-window]").count(), 3)
            self.assertIn("does not choose a winner", card.locator("[data-wf-note]").inner_text())
            page.locator("[data-wf-windows]").select_option("2")
            page.locator("[data-wf-days]").select_option("3")
            page.locator("[data-wf-run]").click()
            page.wait_for_function(
                "() => (document.querySelector('[data-wf-badge]')?.innerText || '').toLowerCase().startsWith('2 windows')",
                timeout=30000,
            )
            self.assertEqual(card.locator("[data-wf-window]").count(), 2)
            page.screenshot(path=str(self.shots / "walk-forward-1440.png"), full_page=True)
            narrow = browser.new_page(viewport={"width": 390, "height": 844})
            narrow.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
            narrow.get_by_role("button", name="ADVANCED").first.click()
            narrow.wait_for_timeout(400)
            narrow.get_by_role("button", name="Statistics").first.click()
            narrow.wait_for_timeout(300)
            narrow.get_by_role("button", name="Performance").first.click()
            narrow.locator("[data-wf-row]").first.wait_for(state="visible", timeout=30000)
            sideways = narrow.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(sideways, 1, "the statistics page overflows sideways at 390")
            fit = narrow.evaluate(
                "() => { const card = document.querySelector('[data-walk-forward]');"
                " const box = card.getBoundingClientRect();"
                " const parts = [...card.querySelectorAll('.mc-cell, .wf-controls .btn, .wf-controls .mc-field, .wf-window-list li')];"
                " return parts.length >= 10 && parts.every((el) => { const r = el.getBoundingClientRect();"
                " return r.left >= box.left - 1 && r.right <= box.right + 1; }); }")
            self.assertTrue(fit, "a walk-forward control or cell left the card at 390")
            narrow.screenshot(path=str(self.shots / "walk-forward-390.png"), full_page=True)
            browser.close()


if __name__ == "__main__":
    unittest.main()
