"""The Windows installer, the PyInstaller spec and the release workflow agree.

The release workflow is the only place that builds the exe and the setup
file. A typo there does not fail the test suite: it fails on the tag, after
the merge. These tests read the three files together and check the parts
that must match: the install folder, the app id, the assets, the checksums
and the signature.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "installer" / "ezur.iss"
SPEC = ROOT / "installer" / "ezur.spec"
ICON = ROOT / "installer" / "ezur.ico"
WORKFLOW = ROOT / ".github" / "workflows" / "windows-release.yml"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _section(text: str, name: str) -> str:
    body = text.split(f"[{name}]", 1)[1]
    return body.split("\n[", 1)[0]


def test_inno_setup_installs_per_user_and_keeps_user_data() -> None:
    script = _text(INSTALLER)

    assert '#define AppName "ezur"' in script
    assert '#define AppExe "ezur.exe"' in script
    assert '#define AppUrl "https://github.com/ezurinho/ezur-bot"' in script
    assert "PrivilegesRequired=lowest" in script
    assert "DefaultDirName={localappdata}\\Programs\\{#AppName}" in script
    assert "ArchitecturesAllowed=x64compatible" in script
    assert "ArchitecturesInstallIn64BitMode=x64compatible" in script
    assert "OutputBaseFilename=ezur-setup-{#AppVersion}" in script
    assert "OutputDir=..\\dist_installer" in script
    assert "SetupIconFile=ezur.ico" in script
    assert "UninstallDisplayIcon={app}\\{#AppExe}" in script
    assert "UninstallDisplayName={#AppName} {#AppVersion}" in script
    assert "VersionInfoVersion={#AppVersion}" in script
    assert "CloseApplications=yes" in script
    assert "RestartApplications=no" in script
    assert "WizardStyle=modern" in script
    assert re.search(r"^\[UninstallDelete\]", script, re.MULTILINE) is None, (
        "uninstall must keep the paper history"
    )
    assert 'Source: "..\\dist_exe\\ezur.exe"; DestDir: "{app}"' in _section(script, "Files")


def test_inno_setup_has_a_stable_app_id_with_a_consistent_bracket() -> None:
    script = _text(INSTALLER)
    match = re.search(r"^AppId=\{\{([0-9A-F-]{36})\}$", script, re.MULTILINE)
    assert match is not None, "AppId must be a quoted double-brace Windows GUID"
    guid = match.group(1)
    assert re.fullmatch(r"[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}", guid)


def test_inno_setup_shortcuts_are_english_and_optional_desktop() -> None:
    script = _text(INSTALLER)

    tasks = _section(script, "Tasks")
    assert 'Name: "desktopicon"' in tasks
    assert "Create a desktop shortcut" in tasks

    icons = _section(script, "Icons")
    assert 'Name: "{group}\\{#AppName}"; Filename: "{app}\\{#AppExe}"' in icons
    assert 'Name: "{group}\\Uninstall {#AppName}"; Filename: "{uninstallexe}"' in icons
    assert 'Tasks: desktopicon' in icons

    run = _section(script, "Run")
    assert 'Filename: "{app}\\{#AppExe}"' in run
    assert "Flags: nowait postinstall skipifsilent" in run

    languages = _section(script, "Languages")
    assert 'Name: "english"; MessagesFile: "compiler:Default.isl"' in languages
    for word in ("Spanish", "spanish", "Desinstalar", "Instalar", "acceso directo"):
        assert word not in script


def test_installer_icon_is_a_real_windows_icon() -> None:
    data = ICON.read_bytes()

    assert data[:4] == b"\x00\x00\x01\x00"
    count = int.from_bytes(data[4:6], "little")
    assert count >= 1
    # Each directory entry is 16 bytes and names real image bytes.
    end = 6 + 16 * count
    assert len(data) > end
    first = data[6:end]
    size = int.from_bytes(first[8:12], "little")
    offset = int.from_bytes(first[12:16], "little")
    assert size > 0
    assert offset + size <= len(data)


def test_pyinstaller_spec_bundles_the_files_the_exe_unpacks() -> None:
    spec = _text(SPEC)

    assert 'name="ezur"' in spec
    assert "console=False" in spec
    assert 'icon=str(ROOT / "installer" / "ezur.ico")' in spec
    assert "desktop.py" in spec
    assert "frontend" in spec and "dist" in spec
    assert '"CHANGELOG.md"' in spec
    assert '"config"' in spec and '"gates.json"' in spec
    assert '"walk-forward.json"' in spec and '"walk-forward-holdout.json"' in spec
    assert '"walk-forward-nested.json"' in spec
    for coin in ("ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR"):
        assert f'"{coin}USDT_funding_binance.csv"' in spec
    assert '"data"' in spec and '"BTC_1m.csv"' in spec
    assert '"profiles"' in spec and '"demo"' in spec and '"okx"' in spec
    for module in ("server.main", "uvicorn.logging", "uvicorn.lifespan.on", "webview.platforms.edgechromium"):
        assert f'"{module}"' in spec, module
    for module in ("pytest", "httpx", "tkinter", "PyQt6"):
        assert f'"{module}"' in spec, module


def test_every_path_the_pyinstaller_spec_bundles_exists() -> None:
    spec = _text(SPEC)
    paths: list[str] = []
    for match in re.finditer(r'str\(ROOT / ("[^"]+"(?: / "[^"]+")*)\)', spec):
        parts = re.findall(r'"([^"]+)"', match.group(1))
        paths.append("/".join(parts))
    assert paths, "no bundled path found in the spec"
    # frontend/dist is a build output: the release workflow runs npm run build first.
    missing = [
        path
        for path in paths
        if path != "frontend/dist" and not (ROOT / path).exists()
    ]
    assert not missing, f"the spec bundles files that do not exist: {missing}"
    assert (ROOT / "frontend" / "package.json").exists()


def test_release_workflow_builds_checks_and_signs_the_release() -> None:
    workflow = _text(WORKFLOW)

    assert "pyinstaller installer/ezur.spec" in workflow
    assert "if (Test-Path \"dist_exe/ezur\") { throw \"the build is still onedir\" }" in workflow
    assert "& $iscc \"installer\\ezur.iss\"" in workflow
    assert "if (-not (Test-Path $setup)) { throw \"Missing $setup\" }" in workflow
    assert "python tools/sign_update.py dist/SHA256SUMS.txt dist/SHA256SUMS.txt.sig" in workflow
    assert "python tools/sign_update.py --verify dist/SHA256SUMS.txt dist/SHA256SUMS.txt.sig" in workflow
    assert "EZUR_UPDATE_SIGNING_KEY secret is missing" in workflow


def test_release_workflow_verifies_the_installer_and_keeps_user_data() -> None:
    workflow = _text(WORKFLOW)

    assert '"/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"' in workflow
    for field in ("DisplayName", "DisplayVersion", "Publisher", "UninstallString", "InstallLocation", "DisplayIcon"):
        assert field in workflow, field
    assert '"Microsoft\\Windows\\Start Menu\\Programs\\ezur\\ezur.lnk"' in workflow
    assert '"Microsoft\\Windows\\Start Menu\\Programs\\ezur\\Uninstall ezur.lnk"' in workflow
    assert '-ArgumentList "--self-test"' in workflow
    assert "terminal.db" in workflow
    assert "uninstall left ezur.exe behind" in workflow
    assert "uninstall removed the user data" in workflow


def test_release_workflow_registry_key_matches_the_installer_app_id() -> None:
    script = _text(INSTALLER)
    guid = re.search(r"^AppId=\{\{([0-9A-F-]{36})\}$", script, re.MULTILINE).group(1)
    workflow = _text(WORKFLOW)

    assert f"Uninstall\\{{{guid}}}_is1" in workflow


def test_release_workflow_checksums_and_uploads_every_asset() -> None:
    workflow = _text(WORKFLOW)

    checksum_block = workflow.split("$hashes = foreach ($file in @(", 1)[1].split("))", 1)[0]
    checksummed = {
        item.removeprefix("dist/")
        for item in re.findall(r'"([^"]+)"', checksum_block)
    }
    assert checksummed == {"ezur.exe", "ezur-setup-$version.exe", "LICENSE", "RELEASE_NOTES.txt"}

    upload_block = workflow.split("$files = @(", 1)[1].split("\n          )", 1)[0]
    uploaded = {
        item.removeprefix("dist/")
        for item in re.findall(r'"([^"]+)"', upload_block)
    }
    assert uploaded == checksummed | {"SHA256SUMS.txt", "SHA256SUMS.txt.sig"}
    assert "gh release upload $tag $files --clobber" in workflow
    assert "Where-Object { $_ -like \"*.zip\" }" in workflow
    assert "gh release delete-asset $tag $asset --yes" in workflow


def test_release_notes_state_paper_only_and_unsigned() -> None:
    workflow = _text(WORKFLOW)

    assert "The app is paper-only" in workflow
    assert "Windows SmartScreen may warn because the binary is unsigned" in workflow
    assert "Verify the download against SHA256SUMS.txt" in workflow
