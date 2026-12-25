"""The update check reads the release marker, compares semver and caches honestly."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

import app.update_check as update_check


class _Response:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self, limit: int = -1) -> bytes:
        return self.body if limit < 0 else self.body[:limit]


class VersionTest(unittest.TestCase):
    def test_accepts_three_numbers_with_optional_v(self) -> None:
        self.assertEqual(update_check.parse_version("1.0.47"), (1, 0, 47))
        self.assertEqual(update_check.parse_version("v2.3.4"), (2, 3, 4))

    def test_rejects_prose_prereleases_and_partial_versions(self) -> None:
        for bad in (
            "",
            None,
            "latest",
            "1.0",
            "1.0.0.1",
            "v1.0.0-beta",
            "1.0.x",
        ):
            self.assertIsNone(update_check.parse_version(bad), bad)

    def test_comparison_is_numeric_not_lexical(self) -> None:
        self.assertTrue(update_check.is_newer("1.0.10", "1.0.9"))
        self.assertTrue(update_check.is_newer("2.0.0", "1.9.9"))
        self.assertFalse(update_check.is_newer("1.0.9", "1.0.10"))
        self.assertFalse(update_check.is_newer("1.0.47", "1.0.47"))

    def test_malformed_values_are_never_newer(self) -> None:
        self.assertFalse(update_check.is_newer("banana", "1.0.47"))
        self.assertFalse(update_check.is_newer("1.0.48", "dev"))
        self.assertFalse(update_check.is_newer(None, "1.0.47"))


class FetchReleaseTest(unittest.TestCase):
    def test_reads_tag_and_page_with_a_short_timeout(self) -> None:
        seen: dict[str, object] = {}

        def opener(request: object, timeout: float) -> _Response:
            seen["timeout"] = timeout
            seen["url"] = request.full_url
            return _Response(
                json.dumps(
                    {"tag_name": "v1.0.49", "html_url": "https://example.test/release"}
                ).encode("utf-8")
            )

        result = update_check.fetch_latest_release(opener=opener)
        self.assertEqual(result["latest"], "1.0.49")
        self.assertEqual(result["notes_url"], "https://example.test/release")
        self.assertIsNone(result["error"])
        self.assertLessEqual(float(seen["timeout"]), 5.0)
        self.assertEqual(seen["url"], update_check.RELEASES)

    def test_offline_is_a_failure_not_an_exception(self) -> None:
        def opener(request: object, timeout: float) -> _Response:
            raise URLError("offline")

        result = update_check.fetch_latest_release(opener=opener)
        self.assertIsNone(result["latest"])
        self.assertEqual(result["error"], "release feed offline")

    def test_missing_release_is_named_honestly(self) -> None:
        def opener(request: object, timeout: float) -> _Response:
            raise HTTPError(update_check.RELEASES, 404, "Not Found", {}, None)

        result = update_check.fetch_latest_release(opener=opener)
        self.assertIsNone(result["latest"])
        self.assertEqual(result["error"], "no published release")

    def test_malformed_json_and_malformed_tag_are_rejected(self) -> None:
        result = update_check.fetch_latest_release(
            opener=lambda request, timeout: _Response(b"{not json")
        )
        self.assertIsNone(result["latest"])
        self.assertEqual(result["error"], "release feed returned bad data")

        result = update_check.fetch_latest_release(
            opener=lambda request, timeout: _Response(b'{"tag_name": "latest"}')
        )
        self.assertIsNone(result["latest"])
        self.assertEqual(result["error"], "release tag is not a version")


class UpdateStatusTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.cache = Path(self._tmp.name) / "cache" / "update-check.json"

    def _release(
        self, latest: str | None, error: str | None = None
    ) -> dict[str, object]:
        return {
            "latest": latest,
            "release_url": update_check.RELEASE_PAGE,
            "notes_url": update_check.RELEASE_PAGE,
            "error": error,
        }

    def _status(
        self,
        latest: str | None,
        current: str = "1.0.47",
        now: float = 1000.0,
        **kwargs: object,
    ) -> dict:
        fetcher = kwargs.pop("fetcher", lambda: self._release(latest))
        return update_check.update_status(
            current,
            cache_file=self.cache,
            now=now,
            fetcher=fetcher,
            **kwargs,
        )

    def test_newer_version_is_detected(self) -> None:
        status = self._status("1.0.48")
        self.assertEqual(status["update"], "newer")
        self.assertTrue(status["update_available"])
        self.assertEqual(status["current"], "1.0.47")
        self.assertEqual(status["latest"], "1.0.48")
        self.assertIsNone(status["error"])
        self.assertFalse(status["cached"])

    def test_same_version_is_current(self) -> None:
        status = self._status("1.0.47")
        self.assertEqual(status["update"], "current")
        self.assertFalse(status["update_available"])

    def test_older_latest_is_not_an_update(self) -> None:
        status = self._status("1.0.46")
        self.assertEqual(status["update"], "current")
        self.assertFalse(status["update_available"])

    def test_malformed_tag_is_ignored_and_reported_unknown(self) -> None:
        status = self._status("release-2026")
        self.assertEqual(status["update"], "unknown")
        self.assertIsNone(status["latest"])
        self.assertFalse(status["update_available"])
        self.assertEqual(status["error"], "release tag is not a version")
        saved = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertIsNone(saved["latest"])

    def test_malformed_fetcher_payload_is_ignored(self) -> None:
        status = update_check.update_status(
            "1.0.47",
            cache_file=self.cache,
            now=1000.0,
            fetcher=lambda: {"latest": "not-a-version"},  # type: ignore[dict-item]
        )
        self.assertEqual(status["update"], "unknown")
        self.assertIsNone(status["latest"])

    def test_network_failure_is_unknown_without_crashing(self) -> None:
        status = self._status(
            None, fetcher=lambda: self._release(None, "release feed offline")
        )
        self.assertEqual(status["update"], "unknown")
        self.assertIsNone(status["latest"])
        self.assertEqual(status["error"], "release feed offline")

    def test_fetcher_exception_is_unknown_without_crashing(self) -> None:
        def broken() -> dict[str, object]:
            raise RuntimeError("boom")

        status = self._status(None, fetcher=broken)
        self.assertEqual(status["update"], "unknown")
        self.assertIsNone(status["latest"])
        self.assertTrue(status["error"])

    def test_unknown_installed_version_is_not_called_current(self) -> None:
        status = self._status("1.0.48", current="unknown")
        self.assertEqual(status["update"], "unknown")
        self.assertFalse(status["update_available"])
        self.assertEqual(status["error"], "installed version is not a version")

    def test_cache_is_reused_within_six_hours(self) -> None:
        calls = {"count": 0}

        def fetcher() -> dict[str, object]:
            calls["count"] += 1
            return self._release("1.0.48")

        first = self._status("1.0.48", now=1000.0, fetcher=fetcher)
        self.assertFalse(first["cached"])
        self.assertEqual(calls["count"], 1)

        second = self._status(
            "1.0.48", now=1000.0 + update_check.CACHE_TTL - 1, fetcher=fetcher
        )
        self.assertTrue(second["cached"])
        self.assertEqual(second["update"], "newer")
        self.assertEqual(second["latest"], "1.0.48")
        self.assertEqual(calls["count"], 1)
        self.assertTrue(self.cache.is_file())

    def test_cache_expires_after_six_hours(self) -> None:
        calls = {"count": 0}

        def fetcher() -> dict[str, object]:
            calls["count"] += 1
            return self._release("1.0.48" if calls["count"] == 1 else "1.0.49")

        self._status("1.0.48", now=1000.0, fetcher=fetcher)
        later = self._status(
            "1.0.48", now=1000.0 + update_check.CACHE_TTL, fetcher=fetcher
        )
        self.assertFalse(later["cached"])
        self.assertEqual(later["latest"], "1.0.49")
        self.assertEqual(calls["count"], 2)

    def test_force_bypasses_the_cache(self) -> None:
        calls = {"count": 0}

        def fetcher() -> dict[str, object]:
            calls["count"] += 1
            return self._release("1.0.48")

        self._status("1.0.48", now=1000.0, fetcher=fetcher)
        self._status("1.0.48", now=1001.0, fetcher=fetcher, force=True)
        self.assertEqual(calls["count"], 2)

    def test_expired_cache_is_reused_when_the_feed_fails(self) -> None:
        self._status("1.0.48", now=1000.0)
        stale = self._status(
            None,
            now=1000.0 + update_check.CACHE_TTL + 5,
            fetcher=lambda: self._release(None, "release feed offline"),
        )
        self.assertEqual(stale["latest"], "1.0.48")
        self.assertTrue(stale["stale"])
        self.assertEqual(stale["error"], "release feed offline")
        self.assertEqual(stale["update"], "newer")

    def test_corrupt_cache_is_ignored(self) -> None:
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        self.cache.write_text("{broken", encoding="utf-8")
        status = self._status("1.0.48")
        self.assertEqual(status["latest"], "1.0.48")
        self.assertFalse(status["cached"])

    def test_source_checkout_gets_copy_command_not_a_fake_install(self) -> None:
        with mock.patch.object(update_check.sys, "frozen", False, create=True):
            status = self._status("1.0.48")
        self.assertEqual(status["install"]["mode"], "source")
        self.assertEqual(status["install"]["command"], "git pull --ff-only")

    def test_frozen_build_has_no_self_install_command(self) -> None:
        with mock.patch.object(update_check.sys, "frozen", True, create=True):
            status = self._status("1.0.48")
        self.assertEqual(status["install"]["mode"], "frozen")
        self.assertIsNone(status["install"]["command"])


class WiringTest(unittest.TestCase):
    def test_update_endpoint_and_assets_are_wired(self) -> None:
        root = Path(__file__).resolve().parent.parent
        server = (root / "app" / "server.py").read_text(encoding="utf-8")
        html = (root / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        app = (root / "app" / "ui" / "app.js").read_text(encoding="utf-8")
        wiring = (root / "app" / "ui" / "wiring.js").read_text(encoding="utf-8")
        self.assertIn('path == "/api/update"', server)
        self.assertIn("update_check.update_status(force=force)", server)
        self.assertIn("UI_ASSETS.get(path)", server)
        self.assertIn('src="/update.js"', html)
        self.assertIn('id="update-card"', html)
        self.assertIn("loadUpdate(false)", app)
        self.assertIn("loadUpdate(true)", wiring)

    def test_update_card_markup_reports_versions_and_honest_actions(self) -> None:
        import subprocess

        script = r"""
          const view = require(process.argv[1]);
          const newer = view.html({
            current: "1.0.47", latest: "1.0.48", update: "newer", update_available: true,
            release_url: "https://github.com/ezurinho/motor-ia-estrategias-btc/releases/latest",
            notes_url: "https://github.com/ezurinho/motor-ia-estrategias-btc/releases/latest",
            checked_at: "2026-12-14T10:00:00Z", cached: false, stale: false, error: null,
            install: {mode: "source", command: "git pull --ff-only"}
          });
          if (!newer.includes("Installed <b>v1.0.47</b>")) throw new Error("installed version missing");
          if (!newer.includes("Latest <b>v1.0.48</b>")) throw new Error("latest version missing");
          if (!newer.includes('data-update-copy="git pull --ff-only"')) throw new Error("copy command missing");
          if (!newer.includes('href="https://github.com/ezurinho/motor-ia-estrategias-btc/releases/latest"')) throw new Error("release link missing");
          if (!newer.includes("Check now")) throw new Error("check button missing");
          if (/fake|installing|restart automatically/i.test(newer)) throw new Error("dishonest action");
          const same = view.html({
            current: "1.0.47", latest: "1.0.47", update: "current", error: null,
            install: {mode: "frozen", command: null}
          });
          if (!same.includes("latest published release")) throw new Error("current state missing");
          if (same.includes("data-update-copy")) throw new Error("copy shown when current");
          const unknown = view.html({
            current: "1.0.47", latest: null, update: "unknown",
            error: "release feed offline", install: {mode: "source", command: "git pull --ff-only"}
          });
          if (!unknown.includes("Latest release not checked")) throw new Error("unknown state hidden");
          if (!unknown.includes("release feed offline")) throw new Error("error hidden");
          if (!unknown.includes('href="https://github.com/ezurinho/motor-ia-estrategias-btc/releases/latest"')) throw new Error("fallback link missing");
          if (view.newer("1.0.10", "1.0.9") !== true) throw new Error("semver compare broken");
          if (view.newer("1.0.0-beta", "0.9.9") !== false) throw new Error("malformed version accepted");
          process.stdout.write("ok");
        """
        run = subprocess.run(
            [
                "node",
                "-e",
                script,
                str(Path(__file__).resolve().parent / "ui" / "update.js"),
            ],
            capture_output=True,
            text=True,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, "ok")


if __name__ == "__main__":
    unittest.main()
