"""Walk the dashboard in a real browser: the screens a user clicks, not the DOM.

The test needs Playwright and its Chromium build. It is skipped, with the
reason, on a machine that does not have them.
"""

from __future__ import annotations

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


@unittest.skipUnless(sync_playwright is not None, "Playwright is not installed")
class BrowserWalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="ezur-ui-")
        profile = Path(cls.tmp.name) / "demo"
        shutil.copytree(ROOT / "profiles" / "demo", profile)
        for leftover in profile.glob("terminal.lock*"):
            leftover.unlink()
        cls.port = _free_port()
        env = dict(os.environ, EZUR_OPEN="0", PYTHONUNBUFFERED="1")
        env.pop("EZUR_HOST", None)
        cls.server = subprocess.Popen(
            [sys.executable, "run.py", "--profile", str(profile), "--port", str(cls.port)],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        try:
            _wait_for(f"http://127.0.0.1:{cls.port}/")
        except AssertionError:
            cls.server.kill()
            output = cls.server.stdout.read().decode("utf-8", "replace")[-2000:]
            raise AssertionError(f"the dashboard did not start:\n{output}") from None
        cls.shots = Path(cls.tmp.name) / "shots"
        cls.shots.mkdir()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.terminate()
        try:
            cls.server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            cls.server.kill()
        cls.tmp.cleanup()

    def test_every_tab_is_english_and_whole(self) -> None:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(f"http://127.0.0.1:{self.port}/", wait_until="networkidle")
            for label in ("Start", "Chart", "Record", "Settings"):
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
            text = _text(page)
            self.assertNotIn("Bloqueado", text)
            self.assertNotIn("determinista", text)
            self.assertNotIn("order(s)", text)
            self.assertNotIn("·1", text)
            self.assertNotIn("would be-", text)
            # The gauge must round its money, not print cents.
            self.assertNotRegex(text, r"\d+\.\d\d / \d+ USD")
            # The header cut the P&L at 1440 px before this pass.
            overflow = page.evaluate(
                "() => { const el = document.querySelector('.top-bar');"
                " return el ? el.scrollWidth - el.clientWidth : 0; }")
            self.assertLessEqual(overflow, 1, "the top bar overflows")
            # 1280 is a common laptop width; the stale chip used to cut the
            # version and the P&L here.
            narrow = browser.new_page(viewport={"width": 1280, "height": 800})
            narrow.goto(f"http://127.0.0.1:{self.port}/", wait_until="networkidle")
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
            page.get_by_role("button", name="ESSENTIAL").first.click()
            page.wait_for_timeout(300)
            page.get_by_role("button", name="Settings").first.click()
            page.wait_for_timeout(300)
            page.get_by_role("button", name="Save settings").first.click()
            page.wait_for_timeout(500)
            self.assertNotIn("Bloqueado", _text(page))
            browser.close()
        self.assertTrue(any(self.shots.iterdir()))


if __name__ == "__main__":
    unittest.main()
