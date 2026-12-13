"""A valid JSON artifact that is not an object must not take down the API.

`json.loads` accepts a list, a string or `null`. The runner view used to index
those values as if they were a run, so one odd file under `runner/` made
`/api/results` and `/api/health` close the connection instead of reporting it.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import app.server as server


class ArtifactShapeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "registry.db"
        server.connect(self.db).close()
        self.saved = (server.RUNNER_OUT, server.RUNNER_SPECS,
                      server.RUNNER_VALIDATION, server.BENCHMARK)
        self.out = self.root / "out"
        self.specs = self.root / "specs"
        self.validation = self.root / "validation"
        for folder in (self.out, self.specs, self.validation):
            folder.mkdir()
        server.RUNNER_OUT = self.out
        server.RUNNER_SPECS = self.specs
        server.RUNNER_VALIDATION = self.validation
        server.BENCHMARK = self.root / "study.json"
        self.handler = object.__new__(server.Handler)
        self.handler.db = self.db

    def tearDown(self):
        (server.RUNNER_OUT, server.RUNNER_SPECS,
         server.RUNNER_VALIDATION, server.BENCHMARK) = self.saved
        self.temp.cleanup()

    def write(self, folder: Path, name: str, value) -> None:
        (folder / name).write_text(json.dumps(value), encoding="utf-8")

    def test_a_list_artifact_is_reported_not_raised(self):
        self.write(self.out, "run.json", [1, 2])

        body = self.handler.runner_results()

        self.assertEqual(body["results"][0]["error"],
                         "run.json: expected a JSON object")

    def test_a_list_validation_becomes_an_error_entry(self):
        self.write(self.validation, "CYCLE-2026-11.json", ["not", "a", "map"])

        body = self.handler.runner_results()

        self.assertEqual(body["validation"]["error"],
                         "CYCLE-2026-11.json: expected a JSON object")

    def test_a_null_gate_counts_as_unknown(self):
        self.write(self.out, "run.json", {"gates": {"pbo": None,
                                                    "dsr": {"pass": True}}})

        body = self.handler.health()

        self.assertTrue(body["ok"])
        self.assertEqual(body["integrity"]["artifacts_unknown_gates"], 1)

    def test_a_gate_list_does_not_raise(self):
        self.write(self.out, "run.json", {"gates": ["pbo", "dsr"]})

        body = self.handler.health()

        self.assertEqual(body["integrity"]["artifacts_unknown_gates"], 0)

    def test_health_names_the_build_and_uptime(self):
        body = self.handler.health()

        self.assertEqual(body["version"], server.APP_VERSION)
        self.assertGreaterEqual(body["uptime_s"], 0)


if __name__ == "__main__":
    unittest.main()
