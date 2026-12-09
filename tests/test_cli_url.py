"""The browser URL must work for every loopback address the CLI accepts."""

from __future__ import annotations

import unittest
from unittest import mock

import run


class DashboardUrlTest(unittest.TestCase):
    def test_an_ipv6_loopback_opens_a_bracketed_url(self) -> None:
        with mock.patch.object(run.webbrowser, "open") as opened, \
                mock.patch.object(run.uvicorn, "run"):
            run.main(["--host", "::1", "--open"])

        self.assertEqual(opened.call_args.args[0], "http://[::1]:8765")

    def test_an_ipv4_loopback_keeps_the_plain_url(self) -> None:
        with mock.patch.object(run.webbrowser, "open") as opened, \
                mock.patch.object(run.uvicorn, "run"):
            run.main(["--host", "127.0.0.1", "--port", "9000", "--open"])

        self.assertEqual(opened.call_args.args[0], "http://127.0.0.1:9000")


if __name__ == "__main__":
    unittest.main()
