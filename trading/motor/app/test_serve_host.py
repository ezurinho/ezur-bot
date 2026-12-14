"""The registry CLI must name the actual problem with --host.

The README shows `http://127.0.0.1:8787` as the address to open. A person who
copies that into `--host` used to be told to pass `--allow-remote`; doing that
then failed on a doubled port with a DNS error. The value is a bare bind
address, not a URL, and the port belongs to `--port`.
"""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from unittest import mock

from app import server


def run_main(argv: list[str]) -> tuple[int, str]:
    error = io.StringIO()
    with mock.patch.object(sys, "argv", ["server.py", *argv]):
        with contextlib.redirect_stderr(error):
            with contextlib.redirect_stdout(io.StringIO()):
                with unittest.TestCase().assertRaises(SystemExit) as raised:
                    server.main()
    return raised.exception.code, error.getvalue()


class HostValueTest(unittest.TestCase):
    def test_a_url_host_is_rejected_with_the_port_hint(self) -> None:
        code, error = run_main(["--host", "http://127.0.0.1:8787"])
        self.assertEqual(code, 2)
        self.assertIn("bare address", error)
        self.assertIn("--port", error)
        self.assertNotIn("must be loopback", error)

    def test_a_host_with_a_port_is_rejected_with_the_port_hint(self) -> None:
        code, error = run_main(["--host", "127.0.0.1:8787"])
        self.assertEqual(code, 2)
        self.assertIn("bare address", error)
        self.assertIn("--port", error)
        self.assertNotIn("must be loopback", error)


if __name__ == "__main__":
    unittest.main()
