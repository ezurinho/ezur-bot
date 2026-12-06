"""Regression tests for the packaged registry's database location."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app.server as server


class RegistryFallbackTest(unittest.TestCase):
    def test_synthetic_runs_never_enter_the_log(self):
        """The append-only log is evidence; a fixture's numbers are not."""
        handler = server.Handler.__new__(server.Handler)
        handler.read_body = lambda: {
            "strategy_id": "BTC-MOM-5M", "label": "sample", "metrics": {},
            "costs": {}, "synthetic": True,
        }
        payload, status = handler.create_run()
        self.assertEqual(status, server.HTTPStatus.UNPROCESSABLE_ENTITY)
        self.assertIn("sintética", payload["error"])

    def test_fallback_creates_missing_parent_before_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            fallback = Path(temp) / "local" / "MotorIA" / "registry.db"
            blocked = Path(temp) / "readonly" / "registry.db"
            real_connect = server.connect

            def connect(path):
                if path == blocked:
                    raise server.sqlite3.OperationalError("unable to open database file")
                return real_connect(path)

            with mock.patch.object(server, "FROZEN", True), \
                    mock.patch.object(server, "fallback_db_path", return_value=fallback), \
                    mock.patch.object(server, "connect", side_effect=connect):
                con, opened = server.open_registry(blocked, allow_fallback=True)
            try:
                self.assertEqual(opened, fallback)
                self.assertTrue(fallback.exists())
            finally:
                con.close()

    def test_explicit_database_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as temp:
            blocked = Path(temp) / "readonly" / "explicit.db"
            with mock.patch.object(server, "FROZEN", True), \
                    mock.patch.object(server, "connect",
                                      side_effect=server.sqlite3.OperationalError("read-only")):
                with self.assertRaises(server.sqlite3.OperationalError):
                    server.open_registry(blocked, allow_fallback=False)


if __name__ == "__main__":
    unittest.main()
