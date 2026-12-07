"""One release version, checked everywhere a user can read it."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from server import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_python_and_frontend_manifests_agree() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))

    assert pyproject["project"]["version"] == __version__
    assert package["version"] == __version__
    assert lock["version"] == __version__
    assert lock["packages"][""]["version"] == __version__


def test_inno_setup_uses_the_same_version() -> None:
    installer = (ROOT / "installer" / "ezur.iss").read_text(encoding="utf-8")
    declared = re.search(r'^#define AppVersion "([^"]+)"$', installer, re.MULTILINE)
    assert declared is not None
    assert declared.group(1) == __version__


def test_readme_names_the_current_release_assets() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    # The update-manifest example uses its own version; only prose asset names
    # describe what this release actually ships.
    readme = re.sub(r"```.*?```", "", readme, flags=re.DOTALL)
    installers = set(re.findall(r"ezur-setup-(\d+\.\d+\.\d+)\.exe", readme))

    assert "`ezur.exe`" in readme, "README must name the single-file download"
    assert "windows-x64.zip" not in readme, "the zip is no longer a release asset"
    assert installers == {__version__}, f"README installer names: {sorted(installers)}"
