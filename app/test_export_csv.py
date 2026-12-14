"""The run registry exports as CSV without losing quotes or gate results."""

from __future__ import annotations

import csv
import http.client
import io
import threading
import unittest
from pathlib import Path

import app.server as server


def sample_payload() -> dict:
    return {
        "runs": [
            {
                "id": "btc-trend-1d-donchian-40-v1.0.0-a",
                "strategy_id": "btc-trend-1d-donchian-40",
                "cycle_id": "CYCLE-2026-11",
                "version": "1.0.0",
                "created_at": "2026-12-01T00:00:00Z",
                "label": "trend, breakout",
                "verdict": "REJECTED",
                "metrics": {"n": 42, "pf_net": 1.12, "t_stat": 1.4, "mdd": 0.21},
                "gates": {
                    "pf_net": {"pass": True},
                    "t_stat": {"pass": False},
                    "pbo": {"pass": None},
                    "dsr": {},
                },
                "notes": 'held "quotes", comma',
            },
            {
                "id": "btc-reversion-5m-zscore-v1.0.0-b",
                "strategy_id": "btc-reversion-5m-zscore",
                "cycle_id": "CYCLE-2026-11",
                "version": "1.0.0",
                "label": "reversion",
                "verdict": "INCONCLUSIVE",
                "metrics": None,
                "gates": None,
            },
        ]
    }


def rows_of(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


class RunsCsvTest(unittest.TestCase):
    def test_header_and_values_survive_commas_and_quotes(self) -> None:
        rows = rows_of(server.runs_csv(sample_payload()))
        self.assertEqual(tuple(rows[0]), server.CSV_COLUMNS)
        self.assertEqual(rows[1][5], "trend, breakout")
        self.assertEqual(rows[1][14], 'held "quotes", comma')
        self.assertEqual(len(rows), 3)

    def test_gate_counts_separate_pass_fail_and_unknown(self) -> None:
        rows = rows_of(server.runs_csv(sample_payload()))
        self.assertEqual(rows[1][11:14], ["1", "1", "2"])
        self.assertEqual(rows[2][11:14], ["0", "0", "0"])

    def test_missing_metrics_stay_empty_not_zero(self) -> None:
        rows = rows_of(server.runs_csv(sample_payload()))
        self.assertEqual(rows[2][7:11], ["", "", "", ""])


class ExportEndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.old_state = server.Handler.state
        cls.old_db = server.Handler.db
        server.Handler.state = lambda self: sample_payload()
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        server.Handler.state = cls.old_state
        server.Handler.db = cls.old_db

    def test_csv_is_a_download_with_the_run_rows(self) -> None:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/api/export.csv")
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        headers = dict(response.getheaders())
        conn.close()
        self.assertEqual(response.status, server.HTTPStatus.OK)
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertIn("registry_runs.csv", headers["Content-Disposition"])
        self.assertEqual(len(rows_of(body)), 3)

    def test_the_dashboard_links_to_the_csv(self) -> None:
        page = (Path(server.APP_DIR) / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/api/export.csv"', page)
        self.assertIn("export csv", page)

    def test_ui_copy_has_no_space_after_the_scheme(self) -> None:
        # A copy-pasted contract with `http:// 127.0.0.1` cannot be run.
        ui = Path(server.APP_DIR) / "ui"
        for path in (ui / "index.html", ui / "app.js", ui / "walkforward.js"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("http:// ", text, f"{path.name} has a broken URL")
            self.assertNotIn("https:// ", text, f"{path.name} has a broken URL")


if __name__ == "__main__":
    unittest.main()
