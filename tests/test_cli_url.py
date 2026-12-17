"""The browser URL must work for every loopback address the CLI accepts."""

from __future__ import annotations

import unittest
from unittest import mock

import run


class DashboardUrlTest(unittest.TestCase):
    # run.main hands the host and port to server.main.serve (the restart
    # supervisor loop) unless EZUR_RESTART_SUPERVISOR=0. These tests force the
    # single-shot branch where uvicorn.run is what gets asserted, and they
    # patch webbrowser.open so no real browser is launched.

    def test_an_ipv6_loopback_opens_a_bracketed_url(self) -> None:
        with mock.patch.object(run.webbrowser, "open") as opened, \
                mock.patch.dict("os.environ", {"EZUR_RESTART_SUPERVISOR": "0"}), \
                mock.patch.object(run.uvicorn, "run"):
            run.main(["--host", "::1", "--open"])

        self.assertEqual(opened.call_args.args[0], "http://[::1]:8765")

    def test_an_ipv4_loopback_keeps_the_plain_url(self) -> None:
        with mock.patch.object(run.webbrowser, "open") as opened, \
                mock.patch.dict("os.environ", {"EZUR_RESTART_SUPERVISOR": "0"}), \
                mock.patch.object(run.uvicorn, "run"):
            run.main(["--host", "127.0.0.1", "--port", "9000", "--open"])

        self.assertEqual(opened.call_args.args[0], "http://127.0.0.1:9000")

    def test_the_default_start_goes_through_the_restart_supervisor(self) -> None:
        calls = {}

        def fake_serve(**kwargs):
            calls.update(kwargs)

        with mock.patch.dict("os.environ", {"EZUR_RESTART_SUPERVISOR": ""}), \
                mock.patch("server.main.serve", side_effect=fake_serve) as served, \
                mock.patch.object(run.webbrowser, "open") as opened:
            run.main(["--host", "127.0.0.1", "--port", "9100"])

        served.assert_called_once()
        self.assertEqual(calls, {"host": "127.0.0.1", "port": 9100})
        opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
