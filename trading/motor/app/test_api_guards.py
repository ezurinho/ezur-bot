"""Client input is validated before it reaches the gates or a spreadsheet.

The registry is local, but a malformed body must still answer with a JSON
error instead of closing the socket, and a CSV cell must not run in a
spreadsheet. The formula rules come from OWASP's CSV-injection page.
"""

from __future__ import annotations

import csv
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

import app.server as server

CYCLE_REF = "runner/validation/CYCLE-2026-11-selection.json"


def rows_of(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def run_body(**metrics) -> dict:
    base = {"n": 300, "pf_net": 1.2, "pf_stress": 1.1,
            "pf_ci95": [1.05, 1.3], "t_stat": 3.5, "mdd": -0.1}
    base.update(metrics)
    return {"strategy_id": "s-1", "label": "trend", "metrics": base,
            "costs": {"funding": False}}


class ProjectFileStatusTest(unittest.TestCase):
    def test_the_page_names_an_unreadable_watched_file(self) -> None:
        page = (Path(server.APP_DIR) / "ui" / "labels.js").read_text(encoding="utf-8")
        self.assertIn("function fileTag(ok, unreadable)", page)
        self.assertIn("Unreadable", page)
        self.assertIn("Missing", page)
        audit = (Path(server.APP_DIR) / "ui" / "views-audit.js").read_text(encoding="utf-8")
        self.assertIn("fileTag(f.exists, f.unreadable)", audit)


class CsvFormulaTest(unittest.TestCase):
    def test_a_text_cell_that_starts_a_formula_is_text(self) -> None:
        payload = {"runs": [{
            "id": "r-1", "label": "=1+1", "notes": "@cmd|' /C calc'!A0",
            "metrics": {"n": 5}, "gates": {},
        }]}
        rows = rows_of(server.runs_csv(payload))

        self.assertEqual(rows[1][5], "'=1+1")
        self.assertEqual(rows[1][14], "'@cmd|' /C calc'!A0")
        # A number is still a number, so a reader can sum the column.
        self.assertEqual(rows[1][7], "5")

    def test_the_event_export_applies_the_same_rule(self) -> None:
        text = server.events_csv({"events": [{
            "id": 1, "ts": "2026-12-01T00:00:00Z", "actor": "human",
            "type": "note", "run_id": None, "message": "+1+1",
        }]})
        rows = rows_of(text)

        self.assertEqual(tuple(rows[0]), server.EVENT_COLUMNS)
        self.assertEqual(rows[1][5], "'+1+1")
        self.assertEqual(rows[1][4], "")


class ApiGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "registry.db"
        con = server.connect(cls.db)
        try:
            con.execute(
                "INSERT INTO strategies VALUES (?,?,?,?,?,?,?,?)",
                ("s-1", "one", "trend", "1d", "", "", "", "2026-01-01"),
            )
            con.execute(
                "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("CYCLE-2026-11", "cycle", "2026-01-01", 0.1, 0.97, 0.95,
                 None, None, 1.0, 3.0, 10, 40, 5, 200, "APPROVED", ""),
            )
            con.commit()
        finally:
            con.close()
        cls.old_db = server.Handler.db
        server.Handler.db = cls.db
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        server.Handler.db = cls.old_db
        cls.temp.cleanup()

    def test_a_missing_ui_file_answers_404(self) -> None:
        handler = object.__new__(server.Handler)
        seen: list[int] = []
        handler.send_error = lambda code: seen.append(code)  # type: ignore[method-assign]
        with tempfile.TemporaryDirectory() as folder:
            handler.send_file(Path(folder) / "missing.js", "text/javascript")
        self.assertEqual(seen, [404])

    def test_a_corrupt_project_row_keeps_the_state_readable(self) -> None:
        con = server.connect(self.db)
        try:
            old = con.execute("SELECT value FROM meta WHERE key='project'").fetchone()
            con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('project', '{')")
            con.commit()
        finally:
            con.close()
        try:
            status, body, _headers = self.get("/api/state")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            self.assertEqual(payload["project"], {})
            self.assertIn("not JSON", payload["project_error"])
        finally:
            con = server.connect(self.db)
            try:
                if old:
                    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('project', ?)",
                                (old["value"],))
                else:
                    con.execute("DELETE FROM meta WHERE key='project'")
                con.commit()
            finally:
                con.close()

    def test_a_corrupt_run_cell_does_not_take_the_dashboard_down(self) -> None:
        # SQLite does not check a cell's type: a hand-edited or half-written
        # metrics value used to raise inside state() and close the connection.
        con = server.connect(self.db)
        try:
            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("r-corrupt", "s-1", "CYCLE-2026-11", "1.0.1",
                 "2026-12-01T10:00:00Z", "label", "{}", "{}", "{",
                 "{}", "APPROVED", "{}", "[]", ""),
            )
            con.commit()
        finally:
            con.close()
        try:
            status, body, _headers = self.get("/api/state")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            row = next(r for r in payload["runs"] if r["id"] == "r-corrupt")
            self.assertEqual(row["metrics"], {})
            self.assertEqual(row["corrupt"], ["metrics"])
            self.assertEqual(payload["corrupt_runs"],
                             [{"id": "r-corrupt", "fields": ["metrics"]}])
            page = (Path(server.APP_DIR) / "ui" / "app.js").read_text(encoding="utf-8")
            self.assertIn("corrupt_runs", page)
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM runs WHERE id='r-corrupt'")
                con.commit()
            finally:
                con.close()

    def test_the_runs_list_survives_a_named_wrong_shape(self) -> None:
        # The API keeps a damaged row and names its cells. The list still has to
        # render: `metrics.pf_ci95[0]` on an empty object threw and blanked it.
        con = server.connect(self.db)
        try:
            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("r-shape", "s-1", "CYCLE-2026-11", "1.0.1",
                 "2026-12-02T10:00:00Z", "label", "[]", "{}", "[]",
                 "{}", "APPROVED", "{}", "[]", ""),
            )
            con.commit()
        finally:
            con.close()
        try:
            status, body, _headers = self.get("/api/state")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            row = next(r for r in payload["runs"] if r["id"] == "r-shape")
            self.assertEqual(row["corrupt"], ["params", "metrics"])
            labels = (Path(server.APP_DIR) / "ui" / "labels.js").read_text(encoding="utf-8")
            runs = (Path(server.APP_DIR) / "ui" / "views-registry.js").read_text(encoding="utf-8")
            self.assertIn("function corruptNote", labels)
            self.assertIn("Unreadable fields: ", labels)
            self.assertIn("m.pf_ci95?.[0]", runs)
            self.assertIn("r.params?.bar", runs)
            self.assertNotIn("r.metrics.pf_ci95[0]", runs)
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM runs WHERE id='r-shape'")
                con.commit()
            finally:
                con.close()

    def post(self, path: str, body: dict) -> tuple[int, dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("POST", path, body=json.dumps(body),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        return response.status, payload

    def get(self, path: str) -> tuple[int, str, dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        headers = dict(response.getheaders())
        conn.close()
        return response.status, body, headers

    def test_a_text_metric_is_a_client_error(self) -> None:
        status, payload = self.post("/api/runs", run_body(pf_net="high"))
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("pf_net", payload["error"])

    def test_a_non_finite_interval_is_a_client_error(self) -> None:
        status, payload = self.post("/api/runs", run_body(pf_ci95=[1.0, "high"]))
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("pf_ci95", payload["error"])

    def test_a_valid_run_is_still_accepted(self) -> None:
        status, payload = self.post("/api/runs", run_body())
        self.assertEqual(status, server.HTTPStatus.CREATED, payload)

    def test_a_non_string_cycle_id_is_a_client_error(self) -> None:
        body = run_body()
        body["cycle_id"] = ["CYCLE-2026-11"]
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("cycle_id", payload["error"])

    def test_non_string_notes_do_not_close_the_connection(self) -> None:
        body = run_body()
        body["notes"] = {"text": "a note"}
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("notes", payload["error"])

    def test_a_non_string_actor_is_a_client_error(self) -> None:
        body = run_body()
        body["actor"] = ["runner"]
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("actor", payload["error"])

    def test_the_dashboard_says_when_the_event_list_is_cut(self) -> None:
        page = (Path(server.APP_DIR) / "ui" / "views-audit.js").read_text(encoding="utf-8")
        self.assertIn("event_total", page)


    def test_a_text_cycle_figure_is_a_client_error(self) -> None:
        body = {"id": "C2", "name": "cycle two", "pbo": "high", "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "validation_ref": CYCLE_REF}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("pbo", payload["error"])

    def test_a_non_string_validation_ref_is_a_client_error(self) -> None:
        body = {"id": "C3", "name": "cycle three", "pbo": 0.1, "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "validation_ref": ["file.json"]}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("validation_ref", payload["error"])

    def test_a_validation_ref_that_is_not_json_is_a_client_error(self) -> None:
        body = {"id": "C4", "name": "cycle four", "pbo": 0.1, "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "validation_ref": "README.md"}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.UNPROCESSABLE_ENTITY)
        self.assertIn("readable JSON", payload["error"])

    def test_a_validation_ref_without_figures_is_refused(self) -> None:
        body = {"id": "C5", "name": "cycle five", "pbo": 0.1, "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "validation_ref": "runner/verification.json"}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.UNPROCESSABLE_ENTITY)
        self.assertIn("pbo section", payload["error"])

    def test_the_real_validation_artifact_still_registers_a_cycle(self) -> None:
        body = {"id": "C-real", "name": "real cycle", "pbo": 0.2381,
                "dsr": 0.7917, "minbtl_years": 14.55, "coverage_years": 3.0,
                "wfa_min_trades": 6, "validation_ref": CYCLE_REF}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.CREATED, payload)
        self.assertEqual(payload["id"], "C-real")

    def test_the_event_export_is_a_download(self) -> None:
        self.post("/api/events", {"message": "=1+1"})
        status, body, headers = self.get("/api/export/events.csv")
        self.assertEqual(status, server.HTTPStatus.OK)
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertIn("registry_events.csv", headers["Content-Disposition"])
        self.assertEqual(tuple(rows_of(body)[0]), server.EVENT_COLUMNS)
        self.assertIn("'=1+1", body)

    def test_the_dashboard_links_to_the_event_export(self) -> None:
        page = (Path(server.APP_DIR) / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/api/export/events.csv"', page)

    def test_the_event_export_is_not_cut_at_the_page_limit(self) -> None:
        # The page shows 500 rows; the export used the same state() call, so an
        # audit trail silently lost its oldest events. It must carry them all.
        con = server.connect(self.db)
        try:
            top = con.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
            before = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            con.executemany(
                "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                [("2026-12-01T00:00:00Z", "test", "note", None, f"bulk {i}")
                 for i in range(505)],
            )
            con.commit()
        finally:
            con.close()
        try:
            status, body, headers = self.get("/api/export/events.csv")
            rows = rows_of(body)
            self.assertEqual(status, 200)
            self.assertIn("text/csv", headers["Content-Type"])
            self.assertEqual(len(rows) - 1, before + 505)
            self.assertEqual(rows[1][2], "test")
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM events WHERE id > ?", (top,))
                con.commit()
            finally:
                con.close()

    def test_since_id_returns_only_events_after_the_cursor(self) -> None:
        con = server.connect(self.db)
        try:
            top = con.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
            for message in ("first", "second"):
                con.execute(
                    "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                    ("2026-12-01T00:00:00Z", "test", "note", None, message),
                )
            con.commit()
            first, second = [r[0] for r in con.execute(
                "SELECT id FROM events WHERE id > ? ORDER BY id", (top,))]
        finally:
            con.close()
        try:
            status, body, _headers = self.get(
                f"/api/export/events.csv?since_id={first}")
            rows = rows_of(body)
            self.assertEqual(status, 200)
            ids = [int(row[0]) for row in rows[1:]]
            self.assertTrue(ids)
            self.assertTrue(all(value > first for value in ids))
            self.assertEqual(ids[0], second)
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM events WHERE id > ?", (top,))
                con.commit()
            finally:
                con.close()

    def test_a_bad_since_id_is_a_client_error(self) -> None:
        for value in ("abc", "-1", "1.5"):
            status, body, _headers = self.get(
                f"/api/export/events.csv?since_id={value}")
            self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
            self.assertIn("since_id", json.loads(body)["error"])

    def test_a_text_runner_figure_is_a_client_error(self) -> None:
        body = run_body()
        body["alpha_annual"] = "high"
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("alpha_annual", payload["error"])

    def test_a_string_plateau_flag_is_a_client_error(self) -> None:
        body = run_body()
        body["plateau_pass"] = "false"
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("plateau_pass", payload["error"])

    def test_a_text_cycle_count_is_a_client_error(self) -> None:
        body = {"id": "C6", "name": "cycle six", "pbo": 0.1, "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "trials": "many", "validation_ref": CYCLE_REF}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("trials", payload["error"])

    def test_a_cycle_count_beyond_sqlite_range_is_a_client_error(self) -> None:
        # 1e308 is finite and whole, so the integer checks passed it and int()
        # raised when the row was inserted. SQLite counts are signed 64-bit.
        body = {"id": "C7", "name": "cycle seven", "pbo": 0.1, "dsr": 0.97,
                "minbtl_years": 1.0, "coverage_years": 3.0,
                "wfa_min_trades": 40, "trials": 1e308, "validation_ref": CYCLE_REF}
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("trials", payload["error"])
        body.pop("trials")
        body["wfa_min_trades"] = 1e308
        status, payload = self.post("/api/cycles", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("wfa_min_trades", payload["error"])

    def test_a_run_with_a_wrong_shaped_optional_field_is_a_client_error(self) -> None:
        # params: null parsed and stored, then `params.bar` raised in the page
        # and the whole runs list failed to render.
        body = run_body()
        body["params"] = None
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("params", payload["error"])

        body = run_body()
        body["equity"] = "oops"
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("equity", payload["error"])

    def test_a_stored_run_with_wrong_shapes_is_named_and_renders_empty(self) -> None:
        # A hand-edited row can predate the write guard. The state read must
        # survive it and name the damaged fields, so the page can say so.
        con = server.connect(self.db)
        try:
            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("r-badshape", "s-1", "CYCLE-2026-11", "1.0.1", "2026-01-02T00:00:00Z",
                 "bad shapes", "null", "{}",
                 json.dumps(run_body()["metrics"]), "{}", "REJECTED", "[]",
                 '"oops"', ""),
            )
            con.commit()
        finally:
            con.close()
        try:
            status, body, _headers = self.get("/api/state")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            row = next(r for r in payload["runs"] if r["id"] == "r-badshape")
            self.assertEqual(row["params"], {})
            self.assertEqual(row["artifacts"], {})
            self.assertEqual(row["equity"], [])
            self.assertEqual(
                {"id": "r-badshape", "fields": ["params", "artifacts", "equity"]},
                next(r for r in payload["corrupt_runs"] if r["id"] == "r-badshape"),
            )
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM runs WHERE id='r-badshape'")
                con.commit()
            finally:
                con.close()

    def test_a_wrong_shaped_figure_is_named_and_the_csv_still_exports(self) -> None:
        # Valid JSON of the wrong shape (a list instead of an object) passed
        # json_field, then `list.get` aborted /api/export.csv and left the
        # dashboard naming no damage.
        con = server.connect(self.db)
        try:
            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("r-shaped", "s-1", "CYCLE-2026-11", "1.0.1", "2026-01-03T00:00:00Z",
                 "wrong shapes", "{}", "[]", '["x"]', "[]", "REJECTED",
                 "{}", "[]", ""),
            )
            con.commit()
        finally:
            con.close()
        try:
            status, body, _headers = self.get("/api/state")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            row = next(r for r in payload["runs"] if r["id"] == "r-shaped")
            self.assertEqual(row["metrics"], {})
            self.assertEqual(row["costs"], {})
            self.assertEqual(row["gates"], {})
            self.assertEqual(
                {"id": "r-shaped", "fields": ["costs", "metrics", "gates"]},
                next(r for r in payload["corrupt_runs"] if r["id"] == "r-shaped"),
            )
            status, text, headers = self.get("/api/export.csv")
            self.assertEqual(status, 200)
            self.assertIn("text/csv", headers.get("Content-Type", ""))
            self.assertIn("r-shaped", text)
            status, health_body, _headers = self.get("/api/health")
            health = json.loads(health_body)
            self.assertEqual(status, 200)
            self.assertEqual(health["corrupt_runs"], 1)
            self.assertIn("r-shaped", health["corrupt_run_ids"])
        finally:
            con = server.connect(self.db)
            try:
                con.execute("DELETE FROM runs WHERE id='r-shaped'")
                con.commit()
            finally:
                con.close()

    def test_the_run_answer_names_the_time_it_stored(self) -> None:
        body = run_body()
        body["label"] = "stamp"
        status, payload = self.post("/api/runs", body)
        self.assertEqual(status, server.HTTPStatus.CREATED, payload)
        self.assertTrue(payload["created_at"].endswith("Z"))
        _status, text, _headers = self.get("/api/state")
        stored = next(r for r in json.loads(text)["runs"] if r["id"] == payload["id"])
        self.assertEqual(stored["created_at"], payload["created_at"])
        self.assertEqual(payload["cycle_id"], stored["cycle_id"])


class HealthFactsTest(unittest.TestCase):
    def test_health_reports_the_newest_run_and_event(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "registry.db"
            con = server.connect(db)
            try:
                con.execute(
                    "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("r-1", "s-1", "C1", "1.0", "2026-12-01T10:00:00Z", "label",
                     "{}", "{}", "{}", "{}", "APPROVED", "{}", "[]", ""),
                )
                con.execute(
                    "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("CYCLE-2026-11", "cycle", "2026-01-01", 0.1, 0.97, 0.95,
                     None, None, 1.0, 3.0, 10, 40, 5, 200, "APPROVED", ""),
                )
                con.execute(
                    "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                    ("2026-12-02T10:00:00Z", "test", "note", None, "still here"),
                )
                con.commit()
            finally:
                con.close()
            handler = object.__new__(server.Handler)
            handler.db = db
            out = handler.health()

        self.assertEqual(out["runs"], 1)
        self.assertEqual(out["cycles"], 1)
        self.assertEqual(out["last_run_at"], "2026-12-01T10:00:00Z")
        self.assertEqual(out["last_event_at"], "2026-12-02T10:00:00Z")
        self.assertGreater(out["db_bytes"], 0)
        self.assertTrue(out["db_writable"])

    def test_a_vanished_file_has_no_stat(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            gone = Path(folder) / "gone.json"
            self.assertIsNone(server.file_stat(gone))
            self.assertEqual(server.file_mtime(gone), 0.0)


class CorruptCycleTest(unittest.TestCase):
    def test_a_text_gate_value_does_not_take_the_state_down(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "registry.db"
            con = server.connect(db)
            try:
                con.execute(
                    "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("CYCLE-TEXT", "cycle", "2026-01-01", "oops", "high", 0.95,
                     None, None, "1.0", "3.0", 10, 40, 5, 200, "APPROVED", ""),
                )
                con.commit()
            finally:
                con.close()
            handler = object.__new__(server.Handler)
            handler.db = db
            state = handler.state()

        cycle = next(row for row in state["cycles"] if row["id"] == "CYCLE-TEXT")
        for gate in ("pbo", "dsr"):
            self.assertFalse(cycle["gates"][gate]["pass"], gate)
        # A numeric string becomes a REAL in SQLite; the gate still reads it.
        self.assertTrue(cycle["gates"]["minbtl"]["pass"])
        self.assertTrue(cycle["gates"]["wfa"]["pass"], "a numeric gate still works")


class StateTotalsTest(unittest.TestCase):
    def test_the_state_reports_the_true_event_total(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "registry.db"
            con = server.connect(db)
            try:
                con.executemany(
                    "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                    [("2026-01-01T00:00:00Z", "test", "note", None, f"e{i}")
                     for i in range(501)],
                )
                con.commit()
            finally:
                con.close()
            handler = object.__new__(server.Handler)
            handler.db = db
            state = handler.state()

        self.assertEqual(len(state["events"]), 500)
        self.assertEqual(state["event_total"], 501)


if __name__ == "__main__":
    unittest.main()
