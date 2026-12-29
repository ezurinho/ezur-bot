@echo off
rem Starts the bot on the account profile it trades: real OKX data, paper execution.
rem No window: pythonw keeps the server in the background and writes to
rem data\run\engine.log. The account is shared with the exe under
rem %LOCALAPPDATA%\ezur\profiles\okx (see server\paths.py).
setlocal
cd /d "%~dp0"

if not exist "data\run" mkdir "data\run"

if not exist ".venv\Scripts\pythonw.exe" (
  echo Missing .venv: run start.bat once to create it.
  exit /b 1
)

rem If the dashboard already answers, do not start a second engine.
set "HTTP_CODE="
for /f %%c in ('curl -s -o nul -w "%%{http_code}" --max-time 2 http://127.0.0.1:8765/health 2^>nul') do set "HTTP_CODE=%%c"
if "%HTTP_CODE%"=="200" (
  echo ezur is already answering at http://127.0.0.1:8765.
  exit /b 0
)

if not exist "frontend\dist\index.html" (
  echo The dashboard is not built; building it with npm.
  pushd frontend
  call npm install
  call npm run build
  popd
  if not exist "frontend\dist\index.html" (
    echo Warning: no frontend\dist; the dashboard will be empty.
  )
)

echo [%date% %time%] engine start >> "data\run\start_paper.log"
rem The launcher writes the log and rotates it: pythonw has no console to capture.
start "" /b ".venv\Scripts\pythonw.exe" start_paper.py
endlocal
