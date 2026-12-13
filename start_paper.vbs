' Double-click entry for the paper bot: no console window, no browser window.
' The server runs in the background and writes data\run\engine.log.
Option Explicit
Dim shell, fso, folder, pythonw, command
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = folder
pythonw = folder & "\.venv\Scripts\pythonw.exe"
If fso.FileExists(pythonw) Then
  command = """" & pythonw & """ """ & folder & "\start_paper.py"""
Else
  ' A fresh checkout has no .venv yet: a pythonw on PATH can still start it.
  If shell.Run("cmd /c where pythonw.exe >nul 2>&1", 0, True) = 0 Then
    command = "pythonw.exe """ & folder & "\start_paper.py"""
  Else
    ' There is no console to explain it, so leave a note the owner can open.
    If Not fso.FolderExists(folder & "\data\run") Then
      shell.Run "cmd /c mkdir """ & folder & "\data\run""", 0, True
    End If
    fso.CreateTextFile(folder & "\data\run\missing-venv.txt", True).WriteLine _
      "No .venv and no pythonw on PATH. Run start.bat once to set it up."
    WScript.Quit 1
  End If
End If
shell.Run command, 0, False
