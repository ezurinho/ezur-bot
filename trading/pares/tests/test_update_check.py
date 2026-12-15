"""The update check compares strict versions and caches the answer for six hours."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path

from pares.api.doctor import build_doctor
from pares.update_check import (
    CACHE_TTL,
    NOTE_WIDTH,
    RELEASE_PAGE,
    changelog_notes,
    check_for_update,
    fetch_latest_release,
    is_newer,
    parse_version,
    release_notes,
)


class _Response:
    def __init__(self, payload: object) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self, _limit: int) -> bytes:
        return self._body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *_exc: object) -> bool:
        return False


def _opener(payload: object):
    def open_url(_request: object, timeout: float) -> _Response:
        assert timeout > 0
        return _Response(payload)

    return open_url


def test_parse_version_accepts_a_release_tag_and_rejects_prose() -> None:
    assert parse_version("v0.2.55") == (0, 2, 55)
    assert parse_version("1.2.3") == (1, 2, 3)
    assert parse_version("v0.2.55-rc1") is None
    assert parse_version("release-0.2.55") is None
    assert parse_version(None) is None


def test_a_newer_tag_is_newer_and_an_equal_tag_is_not() -> None:
    assert is_newer("0.2.55", "0.2.54")
    assert is_newer("v1.0.0", "0.99.99")
    assert not is_newer("0.2.54", "0.2.54")
    assert not is_newer("0.2.53", "0.2.54")
    assert not is_newer("0.2.55-beta", "0.2.54")


def test_the_feed_returns_the_tag_and_the_release_page() -> None:
    release = fetch_latest_release(
        opener=_opener(
            {
                "tag_name": "v0.2.55",
                "html_url": "https://example.test/v0.2.55",
                "body": "- Add the update strip.\n- Keep the paper warning first.\n",
            }
        )
    )
    assert release == {
        "latest": "0.2.55",
        "release_url": "https://example.test/v0.2.55",
        "notes_url": "https://example.test/v0.2.55",
        "notes": ["Add the update strip.", "Keep the paper warning first."],
        "error": None,
    }


def test_a_bad_tag_is_not_shown_as_a_version() -> None:
    release = fetch_latest_release(opener=_opener({"tag_name": "latest"}))
    assert release["latest"] is None
    assert release["error"] == "release tag is not a version"


def test_a_missing_feed_is_a_state_not_an_exception() -> None:
    def missing(_request: object, timeout: float) -> _Response:
        raise urllib.error.HTTPError("https://api.test", 404, "Not Found", {}, None)

    release = fetch_latest_release(opener=missing)
    assert release["latest"] is None
    assert release["error"] == "release feed is not public"
    assert release["release_url"] == RELEASE_PAGE


def test_the_cache_throttles_the_feed_and_force_refreshes_it(tmp_path: Path) -> None:
    calls: list[int] = []

    def fetcher() -> dict:
        calls.append(1)
        return {"latest": "0.2.55", "release_url": RELEASE_PAGE, "error": None}

    cache = tmp_path / "update.json"
    first = check_for_update("0.2.54", cache_file=cache, now=1_000, fetcher=fetcher)
    assert first["update_available"] is True
    assert first["cached"] is False
    assert len(calls) == 1

    cached = check_for_update(
        "0.2.54", cache_file=cache, now=1_000 + CACHE_TTL - 1, fetcher=fetcher
    )
    assert cached["cached"] is True
    assert cached["latest"] == "0.2.55"
    assert len(calls) == 1

    forced = check_for_update(
        "0.2.54",
        cache_file=cache,
        now=1_000 + CACHE_TTL - 1,
        force=True,
        fetcher=fetcher,
    )
    assert forced["cached"] is False
    assert len(calls) == 2

    expired = check_for_update(
        "0.2.54",
        cache_file=cache,
        now=1_000 + 2 * CACHE_TTL,
        fetcher=fetcher,
    )
    assert expired["cached"] is False
    assert len(calls) == 3


def test_same_version_is_current_and_an_invalid_tag_is_unknown(tmp_path: Path) -> None:
    same = check_for_update(
        "0.2.55",
        cache_file=tmp_path / "same.json",
        fetcher=lambda: {
            "latest": "0.2.55",
            "release_url": RELEASE_PAGE,
            "error": None,
        },
    )
    assert same["update"] == "current"
    assert same["update_available"] is False

    unknown = check_for_update(
        "0.2.55",
        cache_file=tmp_path / "unknown.json",
        fetcher=lambda: {
            "latest": None,
            "release_url": RELEASE_PAGE,
            "error": "offline",
        },
    )
    assert unknown["update"] == "unknown"
    assert unknown["latest"] is None
    assert unknown["error"] == "offline"


def test_a_failed_refresh_keeps_the_last_real_tag_as_stale(tmp_path: Path) -> None:
    cache = tmp_path / "update.json"
    check_for_update(
        "0.2.54",
        cache_file=cache,
        now=1_000,
        fetcher=lambda: {
            "latest": "0.2.55",
            "release_url": RELEASE_PAGE,
            "error": None,
        },
    )
    stale = check_for_update(
        "0.2.54",
        cache_file=cache,
        now=1_000 + CACHE_TTL + 1,
        fetcher=lambda: {
            "latest": None,
            "release_url": RELEASE_PAGE,
            "error": "offline",
        },
    )
    assert stale["latest"] == "0.2.55"
    assert stale["stale"] is True
    assert stale["error"] == "offline"


def test_the_doctor_payload_carries_current_latest_and_the_release_page() -> None:
    newer = build_doctor(
        "0.2.54",
        "0.2.55",
        {},
        {},
        release_url="https://example.test/v0.2.55",
        checked_at="2026-12-13T00:00:00Z",
    )
    assert newer["current_version"] == "0.2.54"
    assert newer["latest_version"] == "0.2.55"
    assert newer["update_available"] is True
    assert newer["release_url"] == "https://example.test/v0.2.55"
    assert newer["checked_at"] == "2026-12-13T00:00:00Z"

    current = build_doctor("0.2.55", "0.2.55", {}, {})
    assert current["update_available"] is False
    assert current["update"] == "current"

    invalid = build_doctor("0.2.55", "0.2.56-beta", {}, {})
    assert invalid["update"] == "unknown"
    assert invalid["update_available"] is False


def test_the_release_body_becomes_two_short_bullets() -> None:
    body = (
        "## What changed\n"
        "Some prose that is not a bullet.\n"
        "- Add the [update strip](https://example.com) with a short changelog.\n"
        "* Keep the **paper** warning first.\n"
        "- A third bullet that must not appear.\n"
    )
    notes = release_notes(body)
    assert notes == [
        "Add the update strip with a short changelog.",
        "Keep the paper warning first.",
    ]
    long = release_notes("- " + "x" * 200)
    assert len(long) == 1 and long[0].endswith("\u2026") and len(long[0]) == NOTE_WIDTH


def test_the_local_changelog_is_the_fallback_for_the_running_version(tmp_path: Path) -> None:
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(
        "# Changelog\n\n## 0.2.60 - 2026-12-15\n\n- First change.\n- Second change.\n- Third.\n\n"
        "## 0.2.59 - 2026-12-14\n\n- Old change.\n",
        encoding="utf-8",
    )
    assert changelog_notes("0.2.60", changelog) == ["First change.", "Second change."]
    assert changelog_notes("9.9.9", changelog) == []
    assert changelog_notes("", changelog) == []


def test_the_status_carries_the_notes_and_the_cache_keeps_them(tmp_path: Path) -> None:
    cache = tmp_path / "update.json"
    status = check_for_update(
        "0.2.60",
        cache_file=cache,
        now=1_000,
        fetcher=lambda: {
            "latest": "0.2.61",
            "release_url": RELEASE_PAGE,
            "notes": ["Add the update strip.", "Keep the paper warning first."],
            "error": None,
        },
    )
    assert status["notes"] == ["Add the update strip.", "Keep the paper warning first."]
    cached = check_for_update("0.2.60", cache_file=cache, now=1_100)
    assert cached["cached"] is True
    assert cached["notes"] == status["notes"]


def test_an_empty_release_body_falls_back_to_the_running_changelog(tmp_path: Path) -> None:
    status = check_for_update(
        "0.2.60",
        cache_file=tmp_path / "update.json",
        fetcher=lambda: {
            "latest": "0.2.61",
            "release_url": RELEASE_PAGE,
            "notes": [],
            "error": None,
        },
    )
    assert status["notes"], "the running version has no changelog bullets"
    assert all(isinstance(line, str) and line for line in status["notes"])
