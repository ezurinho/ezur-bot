"""Regression tests for the packaged registry's database location."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app.server as server


class RegistryFallbackTest(unittest.TestCase):
    def test_fallback_creates_missing_parent_before_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            fallback = Path(temp) / "local" / "MotorIA" / "registry.db"
            blocked = Path("/proc") / "motor-ia-no-such-dir" / "registry.db"
            with mock.patch.object(server, "FROZEN", True), \
                    mock.patch.object(server, "fallback_db_path", return_value=fallback):
                con, opened = server.open_registry(blocked, allow_fallback=True)
            try:
                self.assertEqual(opened, fallback)
                self.assertTrue(fallback.exists())
            finally:
                con.close()

    def test_explicit_database_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as temp:
            blocked = Path("/proc") / "motor-ia-no-such-dir" / "explicit.db"
            with mock.patch.object(server, "FROZEN", True):
                with self.assertRaises((OSError, server.sqlite3.OperationalError)):
                    server.open_registry(blocked, allow_fallback=False)


if __name__ == "__main__":
    unittest.main()
