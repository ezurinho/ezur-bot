; Instalador de ezur (Inno Setup 6).
;
; Se compila con (winget lo instala por usuario, no en Program Files):
;   "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\ezur.iss
; y deja dist_installer\ezur-setup-0.1.7.exe
;
; Per-user install in %LOCALAPPDATA%\ezur, with no administrator rights. The
; single-file exe also keeps settings, logs and the paper database in that
; same per-user folder, so installing under Program Files would leave it
; without write access.

#define AppName "ezur"
#define AppVersion "0.1.7"
#define AppExe "ezur.exe"
#define AppUrl "https://github.com/ezurinho"

[Setup]
AppId={{6F1C2B54-7E3A-4E0B-9E4C-2F5A1D8C4B70}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=ezur
AppPublisherURL={#AppUrl}
DefaultDirName={localappdata}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
OutputDir=..\dist_installer
OutputBaseFilename=ezur-setup-{#AppVersion}
SetupIconFile=ezur.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ExtraDiskSpaceRequired=0

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
; The release is one file. It unpacks the UI and default configs into this
; per-user folder on first start; the uninstaller leaves user data behind.
Source: "..\dist_exe\ezur.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir {#AppName}"; Flags: nowait postinstall skipifsilent

; Sin [UninstallDelete]: desinstalar quita el programa, no el historial. La base
; de datos (`data\terminal.db`) y la configuración son del usuario y se quedan
; donde están, así que volver a instalar retoma el estado anterior. Para
; borrarlo todo hay que eliminar la carpeta a mano.
