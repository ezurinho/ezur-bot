' Double-click entry for the paper bot: no console window, no browser window.
' The server runs in the background and writes data\run\engine.log.
Option Explicit
Dim shell, fso, folder, pythonw
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = folder
pythonw = folder & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pythonw) Then
  ' There is no console to explain it, so leave a note the owner can open.
  If Not fso.FolderExists(folder & "\data\run") Then
    shell.Run "cmd /c mkdir """ & folder & "\data\run""", 0, True
  End If
  fso.CreateTextFile(folder & "\data\run\missing-venv.txt", True).WriteLine _
    "Falta .venv: ejecuta start.bat una vez para crearlo."
  WScript.Quit 1
End If
shell.Run """" & pythonw & """ """ & folder & "\start_paper.py""", 0, False
