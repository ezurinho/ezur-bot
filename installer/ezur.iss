; ezur installer (Inno Setup 6).
;
; Built with (winget installs it per user, not in Program Files):
;   "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\ezur.iss
; and writes dist_installer\ezur-setup-<version>.exe
;
; Per-user install in %LOCALAPPDATA%\Programs\ezur, with no administrator
; rights. It appears in Start Menu, Windows search and Apps & Features
; (DisplayName, Publisher, DisplayVersion, UninstallString, InstallLocation).
; Settings, logs and the paper database stay in %LOCALAPPDATA%\ezur, a
; different folder, so uninstalling removes the program and never the history:
; reinstalling and updating resume the previous state.

#define AppName "ezur"
#define AppVersion "0.2.05"
#define AppExe "ezur.exe"
#define AppUrl "https://github.com/ezurinho/ezur-bot"

[Setup]
AppId={{6F1C2B54-7E3A-4E0B-9E4C-2F5A1D8C4B70}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=ezur
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases/latest
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} setup
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
OutputDir=..\dist_installer
OutputBaseFilename=ezur-setup-{#AppVersion}
SetupIconFile=ezur.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} {#AppVersion}
CloseApplications=yes
RestartApplications=no
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ExtraDiskSpaceRequired=0

[Languages]
; English only: every wizard page, button and message ships in English.
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
; The release is one file. It unpacks the UI and default configs into
; %LOCALAPPDATA%\ezur on first start; the uninstaller leaves user data behind.
Source: "..\dist_exe\ezur.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName}"; Flags: nowait postinstall skipifsilent

; No [UninstallDelete]: uninstalling removes the program, not the history. The
; database (`data\terminal.db`) and the settings belong to the user and stay
; where they are, so reinstalling resumes the previous state. To remove
; everything, delete %LOCALAPPDATA%\ezur by hand.
