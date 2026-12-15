"""The update chip reads a short note from the shipped changelog.

The release body is empty on many builds and the check can be offline. The
backend still answers `local_notes` from `CHANGELOG.md`, so the chip always
has one line to show for the running version.
"""

from __future__ import annotations

import pytest

from server import update

CHANGELOG = """# Changelog

## 0.1.73 - 2026-12-14

- Add a flat **loss ladder** under the loss runway; a step at the limit says `blocked`.
- End the Check my setup risk line with the same sentence.

## 0.1.72 - 2026-12-13

- Add a flat loss runway.
"""


@pytest.fixture()
def changelog(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    return tmp_path


def test_first_bullet_is_plain_text(changelog):
    note = update.changelog_note("0.1.73", directory=changelog)
    assert note == "Add a flat loss ladder under the loss runway; a step at the limit says blocked."


def test_note_stops_at_the_next_version(changelog):
    assert update.changelog_note("0.1.72", directory=changelog) == "Add a flat loss runway."


def test_unknown_version_has_no_note(changelog):
    assert update.changelog_note("9.9.9", directory=changelog) is None


def test_missing_file_has_no_note(tmp_path):
    assert update.changelog_note("0.1.73", directory=tmp_path) is None


def test_empty_section_has_no_note(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text("## 0.1.73\n\n## 0.1.72\n- older\n", encoding="utf-8")
    assert update.changelog_note("0.1.73", directory=tmp_path) is None


def test_long_note_is_cut_with_an_ellipsis(tmp_path):
    line = "- " + ("many words " * 40).strip()
    (tmp_path / "CHANGELOG.md").write_text(f"## 0.1.73\n{line}\n", encoding="utf-8")
    note = update.changelog_note("0.1.73", directory=tmp_path, max_len=40)
    assert note is not None
    assert len(note) == 40
    assert note.endswith("…")


def test_offline_status_keeps_the_local_note(monkeypatch, changelog):
    monkeypatch.setattr(update, "_changelog_dir", lambda: changelog)

    def broken(url: str, timeout: float):
        raise OSError("no network")

    status = update.check("https://example.com/manifest.json", "0.1.73", fetch=broken)
    assert status["error"].startswith("OSError")
    assert status["local_notes"] == (
        "Add a flat loss ladder under the loss runway; a step at the limit says blocked."
    )


def test_empty_status_also_carries_the_local_note(monkeypatch, changelog):
    monkeypatch.setattr(update, "_changelog_dir", lambda: changelog)
    status = update.empty_status("0.1.73", "check disabled")
    assert status["local_notes"].startswith("Add a flat loss ladder")


def test_the_shipped_changelog_has_a_note_for_the_running_version():
    from server import __version__

    note = update.changelog_note(__version__)
    assert note, f"CHANGELOG.md has no bullet for {__version__}"
    assert len(note) <= update.NOTE_MAX
