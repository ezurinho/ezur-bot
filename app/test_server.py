"""Regression tests for the packaged registry's database location."""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import re
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import app.server as server


class ReleaseFeedTest(unittest.TestCase):
    def setUp(self):
        server._RELEASE_CACHE.update({"at": 0.0, "latest": None, "error": None})

    def test_a_valid_tag_becomes_the_latest_version(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"tag_name": "v1.0.44"}'
        with mock.patch.object(server, "urlopen", return_value=response):
            result = server.release_info(now=1000)
        self.assertEqual(result, {"latest": "1.0.44", "error": None})

    def test_offline_is_not_a_made_up_latest_version(self):
        with mock.patch.object(server, "urlopen", side_effect=OSError("offline")):
            result = server.release_info(now=1000)
        self.assertEqual(result, {"latest": None, "error": "release feed offline"})

    def test_a_bad_tag_is_rejected(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"tag_name": "latest"}'
        with mock.patch.object(server, "urlopen", return_value=response):
            result = server.release_info(now=1000)
        self.assertIsNone(result["latest"])
        self.assertEqual(result["error"], "release tag is not a version")

    def test_a_private_feed_names_the_missing_token(self):
        error = server.HTTPError(server.RELEASES_API, 404, "Not Found", {}, None)
        with mock.patch.object(server, "urlopen", side_effect=error):
            result = server.release_info(now=1000)
        self.assertEqual(result, {"latest": None, "error": "private release feed; set GH_TOKEN to check"})


class UIAssetsTest(unittest.TestCase):
    """The page asks for a script; the server must answer it."""

    def test_every_script_and_style_in_the_page_has_a_route(self):
        page = (server.UI / "index.html").read_text(encoding="utf-8")
        names = re.findall(r'(?:src|href)="/([\w.-]+\.(?:js|css))"', page)
        self.assertGreater(len(names), 20)
        for name in names:
            self.assertEqual(server.UI_ASSETS.get(f"/{name}"), name)
            self.assertTrue((server.UI / name).is_file(), name)

    def test_a_missing_module_is_not_in_the_map(self):
        self.assertIsNone(server.UI_ASSETS.get("/module-that-was-never-created.js"))

    def test_the_map_keeps_the_content_type_of_each_kind(self):
        self.assertEqual(server.ui_content_type("style.css"), "text/css; charset=utf-8")
        self.assertEqual(
            server.ui_content_type("app.js"), "text/javascript; charset=utf-8"
        )


class BindGuardTest(unittest.TestCase):
    def test_loopback_hosts_are_accepted(self):
        for host in ("127.0.0.1", "localhost", "::1", "[::1]"):
            self.assertTrue(server.is_loopback_host(host), host)

    def test_wildcard_and_public_hosts_are_not_loopback(self):
        for host in ("0.0.0.0", "192.168.1.10", "example.com", ""):
            self.assertFalse(server.is_loopback_host(host), host)

    def test_remote_host_is_accepted_only_when_configured(self):
        handler = object.__new__(server.Handler)
        handler.headers = {"Host": "192.168.1.10:8787"}
        handler.server = SimpleNamespace(server_port=8787, allowed_host=None)
        self.assertIsNotNone(handler.host_rejection())

        handler.server.allowed_host = "192.168.1.10"
        self.assertIsNone(handler.host_rejection())

        handler.headers = {"Host": "192.168.1.11:8787"}
        self.assertIsNotNone(handler.host_rejection())

        handler.server.allowed_host = "0.0.0.0"
        handler.headers = {"Host": "192.168.1.10:8787"}
        self.assertIsNone(handler.host_rejection())
        handler.headers = {"Host": "[bad"}
        self.assertIsNotNone(handler.host_rejection())

    def test_an_unwritable_db_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "missing" / "registry.db"
            with mock.patch.object(
                sys, "argv",
                ["server", "--port", "65000", "--db", str(database)],
            ), contextlib.redirect_stderr(io.StringIO()) as error, \
                    self.assertRaises(SystemExit) as stopped:
                server.main()
        self.assertEqual(stopped.exception.code, 2)
        message = error.getvalue().lower()
        self.assertIn("cannot open registry database", message)
        self.assertNotIn("traceback", message)

    def test_non_loopback_bind_requires_the_explicit_flag(self):
        with mock.patch.object(sys, "argv", ["server", "--host", "0.0.0.0"]), \
                contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            server.main()

    def test_port_outside_the_tcp_range_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "registry.db"
            with mock.patch.object(
                sys, "argv",
                ["server", "--port", "70000", "--db", str(database)],
            ), contextlib.redirect_stderr(io.StringIO()) as error, \
                    self.assertRaises(SystemExit) as stopped:
                server.main()
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn("port must be between 1 and 65535", error.getvalue())

    def test_a_port_in_use_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "registry.db"
            busy = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                busy.bind(("127.0.0.1", 0))
                busy.listen(1)
                port = busy.getsockname()[1]
                with mock.patch.object(
                    sys, "argv",
                    ["server", "--port", str(port), "--db", str(database)],
                ), contextlib.redirect_stderr(io.StringIO()) as error, \
                        self.assertRaises(SystemExit) as stopped:
                    server.main()
            finally:
                busy.close()
        self.assertEqual(stopped.exception.code, 2)
        message = error.getvalue().lower()
        self.assertIn(f"cannot listen on 127.0.0.1:{port}", message)
        self.assertIn("use --host or --port", message)


class VersionAndUpgradeTest(unittest.TestCase):
    def test_runtime_version_matches_the_release_marker(self):
        marker = Path(".github/version").read_text(encoding="utf-8").strip()
        self.assertEqual(server.APP_VERSION, marker)

    def test_reopening_a_registry_keeps_existing_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "registry.db"
            first = server.connect(database)
            first.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?)",
                ("last_cycle", "CYCLE-2026-11"),
            )
            first.commit()
            first.close()

            # An upgrade runs the same CREATE IF NOT EXISTS schema again; it
            # must not reset the registry the user already has.
            second = server.connect(database)
            row = second.execute(
                "SELECT value FROM meta WHERE key = ?", ("last_cycle",)
            ).fetchone()
            second.close()
            self.assertIsNotNone(row)
            self.assertEqual(row["value"], "CYCLE-2026-11")


class PostGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "registry.db"
        con = server.connect(cls.db)
        con.close()
        cls.old_db = server.Handler.db
        server.Handler.db = cls.db
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        server.Handler.db = cls.old_db
        cls.temp.cleanup()

    def post(self, body: bytes, headers: dict[str, str]) -> tuple[int, dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("POST", "/api/events", body=body, headers=headers)
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        return response.status, payload

    def test_same_origin_json_event_is_accepted(self):
        status, payload = self.post(
            json.dumps({"message": "security test"}).encode(),
            {"Content-Type": "application/json; charset=utf-8",
             "Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(status, server.HTTPStatus.CREATED)
        self.assertEqual(payload["type"], "note")

    def test_the_event_response_time_is_the_stored_time(self):
        status, payload = self.post(
            json.dumps({"message": "stamp test"}).encode(),
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.CREATED)
        con = server.connect(self.db)
        try:
            row = con.execute("SELECT ts FROM events WHERE id = ?",
                              (payload["id"],)).fetchone()
        finally:
            con.close()
        self.assertEqual(payload["ts"], row["ts"])

    def test_an_unknown_event_field_is_reported_in_english(self):
        status, payload = self.post(
            json.dumps({"message": "security test", "kind": "note"}).encode(),
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("unknown fields", payload["error"])
        self.assertIn("not 'kind'", payload["error"])
        self.assertNotIn("campos", payload["error"])

    def test_a_json_array_is_rejected_as_a_bad_object(self):
        status, payload = self.post(
            b"[]",
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("JSON object", payload["error"])

    def test_a_non_string_event_type_is_rejected(self):
        status, payload = self.post(
            b'{"type": ["run"], "message": "security test"}',
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertEqual(payload["error"], "type must be a string")

    def test_a_non_string_message_is_rejected(self):
        status, payload = self.post(
            b'{"message": 42}',
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("non-empty string", payload["error"])

    def test_a_non_string_run_id_is_a_client_error(self):
        status, payload = self.post(
            json.dumps({"type": "run", "run_id": ["R-1"],
                        "message": "security test"}).encode(),
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertEqual(payload["error"], "run_id must be a string")

    def test_a_non_string_actor_is_a_client_error(self):
        status, payload = self.post(
            json.dumps({"actor": ["system"], "message": "security test"}).encode(),
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertEqual(payload["error"], "actor must be a non-empty string")

    def test_text_plain_is_rejected(self):
        status, payload = self.post(
            b'{"message": "security test"}',
            {"Content-Type": "text/plain"},
        )
        self.assertEqual(status, server.HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        self.assertIn("application/json", payload["error"])

    def test_foreign_origin_is_rejected(self):
        status, payload = self.post(
            b'{"message": "security test"}',
            {"Content-Type": "application/json", "Origin": "http://evil.example"},
        )
        self.assertEqual(status, server.HTTPStatus.FORBIDDEN)
        self.assertIn("cross-origin", payload["error"])

    def test_foreign_host_is_rejected(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest("POST", "/api/events", skip_host=True)
        conn.putheader("Host", "evil.example")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", "2")
        conn.putheader("Connection", "close")
        conn.endheaders()
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, server.HTTPStatus.FORBIDDEN)
        self.assertIn("host not allowed", payload["error"])

    def get_export(self, host: str) -> tuple[int, bytes, dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest("GET", "/api/export", skip_host=True)
        conn.putheader("Host", host)
        conn.putheader("Connection", "close")
        conn.endheaders()
        response = conn.getresponse()
        body = response.read()
        headers = dict(response.getheaders())
        conn.close()
        return response.status, body, headers

    def test_a_port_80_host_may_omit_the_port(self):
        handler = server.Handler.__new__(server.Handler)
        handler.headers = {"Host": "127.0.0.1"}
        handler.server = SimpleNamespace(server_port=80)
        self.assertEqual(handler.request_host(), ("127.0.0.1", 80, True))

    def test_a_malformed_host_port_is_not_treated_as_absent(self):
        handler = server.Handler.__new__(server.Handler)
        handler.headers = {"Host": "127.0.0.1:not-a-port"}
        handler.server = SimpleNamespace(server_port=80)
        self.assertEqual(handler.request_host(), ("", None, False))
        _payload, status = handler.host_rejection()
        self.assertEqual(status, server.HTTPStatus.FORBIDDEN)

    def test_a_port_80_origin_may_omit_the_port(self):
        handler = server.Handler.__new__(server.Handler)
        handler.headers = {
            "Host": "127.0.0.1",
            "Content-Type": "application/json",
            "Content-Length": "2",
            "Origin": "http://127.0.0.1",
        }
        handler.server = SimpleNamespace(server_port=80)
        self.assertIsNone(handler.post_rejection())

    def test_foreign_host_cannot_read_the_export(self):
        status, body, _headers = self.get_export("evil.example")
        self.assertEqual(status, server.HTTPStatus.FORBIDDEN)
        self.assertIn("host not allowed", json.loads(body)["error"])

    def test_the_loopback_host_can_read_the_export(self):
        status, _body, headers = self.get_export(f"127.0.0.1:{self.port}")
        self.assertEqual(status, server.HTTPStatus.OK)
        self.assertIn("registry_export.json", headers["Content-Disposition"])

    def test_health_reports_a_writable_registry_folder(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/api/health")
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertTrue(payload["writable"])
        self.assertEqual(payload["runs"], 0)

    def test_sparkline_script_is_served(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/sparkline.js")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("text/javascript", response.getheader("Content-Type", ""))
        self.assertIn(b"Sparkline", body)

    def test_coverage_script_is_served(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/coverage.js")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("text/javascript", response.getheader("Content-Type", ""))
        self.assertIn(b"Coverage", body)

    def test_walkforward_script_is_served(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/walkforward.js")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("text/javascript", response.getheader("Content-Type", ""))
        self.assertIn(b"walkforwardChart", body)

    def test_oversized_body_is_rejected_before_reading(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest("POST", "/api/events")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(server.MAX_BODY_BYTES + 1))
        conn.putheader("Connection", "close")
        conn.endheaders()
        response = conn.getresponse()
        payload = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, server.HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        self.assertIn("exceeds", payload["error"])


class StorageCheckTest(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Windows does not apply POSIX folder bits")
    def test_a_read_only_folder_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            blocked = Path(folder) / "locked"
            blocked.mkdir()
            try:
                blocked.chmod(0o500)
                self.assertFalse(server.registry_writable(blocked / "registry.db"))
            finally:
                blocked.chmod(0o700)

    def test_a_writable_folder_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(server.registry_writable(Path(folder) / "registry.db"))

    def test_a_missing_folder_is_not_writable(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing" / "registry.db"
            self.assertFalse(server.registry_writable(missing))


class CorruptStateTest(unittest.TestCase):
    def test_corrupt_database_is_moved_aside_and_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "registry.db"
            database.write_bytes(b"this is not sqlite")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                con, opened = server.open_registry(database)
            try:
                self.assertEqual(opened, database)
                self.assertEqual(
                    con.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0
                )
            finally:
                con.close()
            backups = list(Path(folder).glob("registry.db.corrupt-*"))
            self.assertEqual(len(backups), 1)
            self.assertIn("was unreadable", stderr.getvalue())
            self.assertIn("started a new registry", stderr.getvalue())

    def test_unreadable_seed_starts_empty_with_one_sentence(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "registry.db"
            seed = Path(folder) / "registry_seed.json"
            seed.write_text("{not json", encoding="utf-8")
            con = server.connect(database)
            stderr = io.StringIO()
            try:
                with mock.patch.object(server, "SEED", seed), \
                        contextlib.redirect_stderr(stderr):
                    server.seed_db(con)
                self.assertEqual(
                    con.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0
                )
            finally:
                con.close()
            self.assertIn("is unreadable", stderr.getvalue())
            self.assertIn("starting empty", stderr.getvalue())


class FileHashCacheTest(unittest.TestCase):
    def test_hash_is_reused_until_the_file_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            watched = root / "watched.txt"
            watched.write_text("first", encoding="utf-8")
            server._FILE_HASHES.clear()
            with mock.patch.object(server, "ROOT", root), \
                    mock.patch.object(server, "WATCH", ["watched.txt"]):
                first = server.project_files()[0]["sha256"]
                second = server.project_files()[0]["sha256"]
                watched.write_text("second", encoding="utf-8")
                third = server.project_files()[0]["sha256"]
            self.assertEqual(first, second)
            self.assertNotEqual(first, third)

    def test_a_file_removed_before_the_read_is_missing_not_a_crash(self):
        # exists() then read_bytes() has a window: an editor replacing a watched
        # file used to raise inside /api/state and close the connection.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "watched.txt").write_text("first", encoding="utf-8")
            server._FILE_HASHES.clear()
            with mock.patch.object(server, "ROOT", root), \
                    mock.patch.object(server, "WATCH", ["watched.txt"]), \
                    mock.patch.object(Path, "read_bytes", side_effect=FileNotFoundError):
                rows = server.project_files()
            self.assertEqual(rows, [{"path": "watched.txt", "exists": False}])

    def test_a_locked_file_is_named_unreadable_not_verified(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "watched.txt").write_text("first", encoding="utf-8")
            server._FILE_HASHES.clear()
            with mock.patch.object(server, "ROOT", root), \
                    mock.patch.object(server, "WATCH", ["watched.txt"]), \
                    mock.patch.object(Path, "read_bytes", side_effect=PermissionError):
                rows = server.project_files()
            self.assertTrue(rows[0]["exists"])
            self.assertTrue(rows[0]["unreadable"])
            self.assertNotIn("sha256", rows[0])
            self.assertEqual(rows[0]["bytes"], 5)


class RunCycleGuardTest(unittest.TestCase):
    """A run cannot quote a PBO/DSR the cycle it cites does not have."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "registry.db"
        self.old_db = server.Handler.db
        server.Handler.db = self.db
        con = server.connect(self.db)
        try:
            con.execute("INSERT INTO strategies VALUES (?,?,?,?,?,?,?,?)",
                        ("BTC-MOM-5M", "btc momentum", "momentum", "5m",
                         "hypothesis", "rules", "risks", server.now()))
            con.execute("INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        ("CYCLE-T", "test cycle", server.now(), 0.2381, 0.7917,
                         0.95, 0.2, 0.1, 2.0, 5.0, 7, 12, 5, 60, "REJECTED", ""))
            con.commit()
        finally:
            con.close()

    def tearDown(self):
        server.Handler.db = self.old_db
        self.temp.cleanup()

    def body(self, **over) -> dict:
        payload = {
            "strategy_id": "BTC-MOM-5M", "label": "cycle guard",
            "version": "1.0.0", "cycle_id": "CYCLE-T",
            "metrics": {"n": 400, "pf_net": 1.2, "pf_stress": 1.1,
                        "pf_ci95": [1.05, 1.35], "t_stat": 3.4, "mdd": -0.12},
            "costs": {"funding": True},
            "pbo": 0.2381, "dsr": 0.7917, "wfa_min_trades": 12,
        }
        payload.update(over)
        return payload

    def create(self, payload: dict) -> tuple[dict, int]:
        handler = server.Handler.__new__(server.Handler)
        handler.read_body = lambda: payload
        return handler.create_run()

    def test_a_run_cannot_claim_a_pbo_its_cycle_does_not_have(self):
        payload, status = self.create(self.body(pbo=0.05))
        self.assertEqual(status, server.HTTPStatus.CONFLICT)
        self.assertIn("pbo", payload["error"])
        self.assertIn("cited cycle", payload["error"])

    def test_the_stored_gates_keep_the_cycle_figures(self):
        payload, status = self.create(self.body())
        self.assertEqual(status, server.HTTPStatus.CREATED, payload)
        self.assertEqual(payload["gates"]["pbo"]["value"], 0.2381)
        self.assertFalse(payload["gates"]["pbo"]["pass"])
        con = server.connect(self.db)
        try:
            row = con.execute("SELECT gates FROM runs WHERE id=?",
                              (payload["id"],)).fetchone()
        finally:
            con.close()
        gates = json.loads(row["gates"])
        self.assertEqual(gates["pbo"]["value"], 0.2381)


class StrictJsonTest(unittest.TestCase):
    """A body the JSON spec rejects is a 400, not a broken registry."""

    def post_run(self, body: bytes):
        handler = server.Handler.__new__(server.Handler)
        handler.headers = {"Content-Length": str(len(body))}
        handler.rfile = io.BytesIO(body)
        return handler.create_run()

    def test_nan_is_rejected_before_the_gates(self):
        body = (b'{"strategy_id": "BTC-MOM-5M", "label": "nan", "metrics": '
                b'{"n": 400, "pf_net": NaN, "pf_stress": 1.1, '
                b'"pf_ci95": [1.0, 1.2], "t_stat": 3.4, "mdd": -0.1}, "costs": {}}')
        payload, status = self.post_run(body)
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertIn("NaN is not a JSON number", payload["error"])

    def test_infinity_is_rejected(self):
        with self.assertRaises(ValueError):
            server.parse_json_body(b'{"metrics": {"pf_net": Infinity}}')

    def test_a_finite_body_still_parses(self):
        payload = server.parse_json_body(b'{"n": 400, "pf": 1.25}')
        self.assertEqual(payload["pf"], 1.25)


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
        self.assertIn("synthetic", payload["error"])

    def test_run_metrics_must_be_an_object(self):
        handler = server.Handler.__new__(server.Handler)
        handler.read_body = lambda: {
            "strategy_id": "BTC-MOM-5M", "label": "bad metrics",
            "metrics": [], "costs": {},
        }
        payload, status = handler.create_run()
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertEqual(payload["error"], "metrics must be a JSON object")

    def test_run_costs_must_be_an_object(self):
        handler = server.Handler.__new__(server.Handler)
        handler.read_body = lambda: {
            "strategy_id": "BTC-MOM-5M", "label": "bad costs",
            "metrics": {"n": 400, "pf_net": 1.2, "pf_stress": 1.1,
                        "pf_ci95": [1.05, 1.35], "t_stat": 3.4, "mdd": -0.12},
            "costs": [],
        }
        payload, status = handler.create_run()
        self.assertEqual(status, server.HTTPStatus.BAD_REQUEST)
        self.assertEqual(payload["error"], "costs must be a JSON object")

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


class StaticUiTest(unittest.TestCase):
    """Every script the page loads must have a route on this server.

    The browser tests serve app/ui with SimpleHTTPRequestHandler. A module that
    was missing here still passed them and left the packaged page on its
    loading skeleton, so this class reads index.html and asks the real handler.
    """

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "registry.db"
        server.connect(cls.db).close()
        cls.old_db = server.Handler.db
        server.Handler.db = cls.db
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        server.Handler.db = cls.old_db
        cls.temp.cleanup()

    def page_assets(self) -> list[str]:
        page = (server.UI / "index.html").read_text(encoding="utf-8")
        return re.findall(r'(?:src|href)="/([\w.-]+\.(?:js|css))"', page)

    def get(self, path: str) -> tuple[int, str, bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read()
        ctype = response.getheader("Content-Type") or ""
        conn.close()
        return response.status, ctype, body

    def test_every_asset_in_the_page_has_a_route(self):
        names = self.page_assets()
        self.assertIn("app.js", names)
        self.assertIn("style.css", names)
        self.assertEqual(len(names), len(set(names)), "a script is loaded twice")
        for name in names:
            self.assertIn(f"/{name}", server.UI_ASSETS, name)
            self.assertTrue((server.UI / name).is_file(), name)

    def test_the_server_serves_every_asset_in_the_page(self):
        for name in self.page_assets():
            status, ctype, body = self.get(f"/{name}")
            self.assertEqual(status, 200, name)
            self.assertTrue(body, name)
            self.assertIn("css" if name.endswith(".css") else "javascript", ctype)

    def test_a_script_that_is_not_in_the_page_is_still_missing(self):
        status, _, _ = self.get("/missing.js")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
