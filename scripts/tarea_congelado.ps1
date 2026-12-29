<#
.SYNOPSIS
Registers the monthly task "ezur-freeze-btc-5m": updates data\btc_5m.pkl
from the research cache and checks gaps and duplicates.

.DESCRIPTION
The task lives outside the repo (Windows Task Scheduler). This script
recreates it with the paths of the current copy. It runs on day 1 of each month
at 03:00 and calls research_engine\research\freeze_btc_5m.py --quiet.

The freezer fills missing days from the Binance Vision daily files
(monthly files only exist when the month has ended), fills gaps
from the daily file and does not write if duplicates, gaps or invalid OHLC
remain. The summary goes to data\freeze_btc_5m.log and the manifest to
data\btc_5m.freeze.json.

.PARAMETER Borrar
Removes the task instead of creating it.

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_congelado.ps1

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_congelado.ps1 -Borrar
#>

param([switch]$Borrar)

$ErrorActionPreference = 'Stop'

$raiz = Split-Path $PSScriptRoot -Parent
$python = Join-Path $raiz '.venv\Scripts\python.exe'
$freeze = Join-Path $raiz 'research_engine\research\freeze_btc_5m.py'
$nombre = 'ezur-freeze-btc-5m'

if (-not (Test-Path $python)) {
    throw "I can't find $python; create the environment with start.bat."
}
if (-not (Test-Path $freeze)) {
    throw "I can't find $freeze."
}

if ($Borrar) {
    schtasks.exe /Query /TN $nombre *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Task '$nombre' does not exist."
        return
    }
    schtasks.exe /Delete /TN $nombre /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks could not delete task '$name' (code $LASTEXITCODE)."
    }
    Write-Host "Task '$nombre' deleted."
    return
}

$accion = "`"$python`" `"$freeze`" --quiet"
schtasks.exe /Create /TN $nombre /TR $accion /SC MONTHLY /D 1 /ST 03:00 /RL LIMITED /F | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "schtasks could not create task '$nombre' (code $LASTEXITCODE)."
}

# Read back the registered task and compare it: a task that points to another
# file is worse than no task at all, because it looks like it exists.
$xml = schtasks.exe /Query /TN $nombre /XML
if ($LASTEXITCODE -ne 0) {
    throw "Could not read task '$name' for verification (code $LASTEXITCODE)."
}
$texto = ($xml -join "`n") -replace '^\s*<\?xml[^>]*\?>', ''
$tarea = [xml]$texto
$exec = $tarea.Task.Actions.Exec
if ($null -eq $exec) {
    throw "task '$name' does not have an Exec action to check."
}
$comando = "$($exec.Command)".Trim().Trim('"')
$argumentos = "$($exec.Arguments)".Trim()
if ($comando -ne $python) {
    throw "task '$name' points to '$command' and not '$python'; Don't take it for granted."
}
if ($argumentos -notlike "*$freeze*") {
    throw "task '$nombre' does not pass '$freeze' (arguments: '$argumentos')."
}

$calendario = $tarea.Task.Triggers.CalendarTrigger
if ($null -eq $calendario) {
    throw "task '$name' does not have a monthly trigger."
}
$dia = "$($calendario.ScheduleByMonth.DaysOfMonth.Day)".Trim()
$inicio = "$($calendario.StartBoundary)".Trim()
if ($dia -ne '1') {
    throw "The task '$name' is triggered on day '$day' and not the 1st."
}
if ($inicio -notlike '*T03:00:00') {
    throw "task '$name' starts at '$start' and not at 03:00."
}

Write-Host "Task '$nombre' created and verified: $comando $argumentos"
Write-Host "Trigger: 1st day of each month, 03:00; log: data\freeze_btc_5m.log"
Write-Host ""
schtasks.exe /Query /TN $nombre /V /FO LIST
