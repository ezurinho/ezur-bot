"""The registry HTTP edge: a JSON array is a bad request, not a 500."""
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from research_engine.app.server import Handler, connect, seed_db


class RegistryBodyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Handler.db = Path(cls.tmp.name) / "registry.db"
        con = connect(Handler.db)
        seed_db(con)
        con.close()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)
        cls.tmp.cleanup()

    def post(self, path, payload):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_an_array_is_a_clear_bad_request(self):
        status, body = self.post("/api/events", [])
        self.assertEqual(status, 400)
        self.assertIn("JSON object", body["error"])

    def test_an_event_message_must_be_a_string(self):
        status, body = self.post("/api/events", {"message": 17})
        self.assertEqual(status, 400)
        self.assertIn("message", body["error"])

    def test_run_metrics_must_be_an_object(self):
        status, body = self.post("/api/runs", {
            "strategy_id": "x", "label": "bad", "metrics": [], "costs": {},
        })
        self.assertEqual(status, 400)
        self.assertIn("metrics", body["error"])

    def test_run_costs_must_be_an_object(self):
        metrics = {"n": 10, "pf_net": 1.2, "pf_stress": 1.1,
                   "pf_ci95": [1.0, 1.3], "t_stat": 2.0, "mdd": 0.1}
        status, body = self.post("/api/runs", {
            "strategy_id": "x", "label": "bad", "metrics": metrics,
            "costs": [],
        })
        self.assertEqual(status, 400)
        self.assertIn("costs", body["error"])

    def test_a_cycle_with_a_text_number_is_a_bad_request(self):
        status, _body = self.post("/api/cycles", {
            "id": "C-1", "name": "bad", "pbo": "many", "dsr": 0.99,
            "minbtl_years": 1, "coverage_years": 2,
            "wfa_min_trades": 40, "validation_ref": "x",
        })
        self.assertEqual(status, 400)
        self.assertIn("numbers", _body["error"])


if __name__ == "__main__":
    unittest.main()
