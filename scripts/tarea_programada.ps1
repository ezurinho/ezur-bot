<#
.SYNOPSIS
Registers the scheduled tasks "ezur-paper", "ezur-watchdog",
"ezur-watchdog-keepalive" and "ezur-paper-keepalive": they start the engine,
its watchdog, a watchdog relauncher and a single-instance engine keepalive.

.DESCRIPTION
The tasks live outside the repo (in Windows Task Scheduler), so moving the
folder or reinstalling the system loses them. This script recreates them with
the paths of the current copy, without hardcoded paths.

"ezur-paper" runs start_paper.bat (the engine, without a window via pythonw).
"ezur-watchdog" runs scripts\watchdog.py: if the engine stops responding, it
kills only the process listening on 8765 and relaunches it.
"ezur-watchdog-keepalive" relaunches it every 5 minutes: if the watchdog itself
died, the lock lets the new copy start and simultaneous copies exit without
doing anything.
"ezur-paper-keepalive" runs %LOCALAPPDATA%\ezur\keepalive.ps1 every 5 minutes.
That file is a copy of scripts\keepalive.ps1: it checks the lock pid, the
/api/health answer and the age of health.json, and starts the installed
ezur.exe --no-window hidden when the engine is down or stalled. A stale lock is
ignored and a stalled engine is stopped before the exe starts, so no second
engine and no worktree pythonw process ever pile up.

The script uses the Register-ScheduledTask cmdlets instead of `schtasks /TR`:
the full repo path can exceed the 261-character limit of that option.

.PARAMETER Borrar
Removes the three tasks instead of creating them.

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1 -Borrar
#>

param([switch]$Borrar)

$ErrorActionPreference = 'Stop'

# Repo root: this script lives in scripts\.
$raiz = Split-Path $PSScriptRoot -Parent
$bat = Join-Path $raiz 'start_paper.bat'
$pythonw = Join-Path $raiz '.venv\Scripts\pythonw.exe'
$watchdog = Join-Path $raiz 'scripts\watchdog.py'
$usuario = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

if (-not (Test-Path $bat)) {
    throw "I can't find $bat; run the script from the repo."
}
if (-not (Test-Path $pythonw)) {
    throw "I can't find $pythonw; create the environment with start.bat."
}
if (-not (Test-Path $watchdog)) {
    throw "I cannot find $watchdog."
}
$keepalivePlantilla = Join-Path $PSScriptRoot 'keepalive.ps1'
if (-not (Test-Path $keepalivePlantilla)) {
    throw "I cannot find $keepalivePlantilla."
}

# The keepalive lives in %LOCALAPPDATA%\ezur\keepalive.ps1 (copied below
# from scripts\keepalive.ps1). It runs hidden: through wscript and the hidden
# launcher when it exists, else with a hidden PowerShell window.
$localEzur = Join-Path $env:LOCALAPPDATA 'ezur'
$keepalive = Join-Path $localEzur 'keepalive.ps1'
$hiddenPs = Join-Path $env:USERPROFILE '.capy\work\run-hidden-ps.vbs'
if (Test-Path $hiddenPs) {
    $keepaliveExe = 'wscript.exe'
    $keepaliveArgs = "//B //Nologo `"$hiddenPs`" `"$keepalive`""
} else {
    $keepaliveExe = 'powershell.exe'
    $keepaliveArgs = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$keepalive`""
}

# The engine first; the watchdog one minute later. The keepalive does not
# depend on the watchdog clock: it relaunches it every 5 minutes and the
# watchdog's own lock decides whether the new instance runs or exits.
$tareas = @(
    @{ Nombre = 'ezur-paper';              Ejecutable = $bat;          Argumentos = '';             Retraso = 'PT30S'; CadaMinutos = 0; Descripcion = 'ezur engine in paper mode, without a window' },
    @{ Nombre = 'ezur-watchdog';           Ejecutable = $pythonw;      Argumentos = $watchdog;      Retraso = 'PT1M';  CadaMinutos = 0; Descripcion = 'Monitor /api/ready and restart the server if the engine is running and not responding' },
    @{ Nombre = 'ezur-watchdog-keepalive'; Ejecutable = $pythonw;      Argumentos = $watchdog;      Retraso = $null;   CadaMinutos = 5; Descripcion = 'Relaunch the watchdog every 5 minutes; the lock prevents duplicates' },
    @{ Nombre = 'ezur-paper-keepalive';    Ejecutable = $keepaliveExe; Argumentos = $keepaliveArgs; Retraso = $null;   CadaMinutos = 5; Descripcion = 'Start the installed ezur.exe only when the engine is down or stalled; single instance' }
)

if ($Borrar) {
    foreach ($t in $tareas) {
        $existente = Get-ScheduledTask -TaskName $t.Nombre -ErrorAction SilentlyContinue
        if (-not $existente) {
            Write-Host "Task '$($t.Nombre)' does not exist."
            continue
        }
        Unregister-ScheduledTask -TaskName $t.Nombre -Confirm:$false
        Write-Host "Task '$($t.Nombre)' deleted."
    }
    return
}

# Copy the keepalive as is: it has no repo path, it always starts the
# installed ezur.exe. Task Scheduler reads this copy every 5 minutes.
New-Item -ItemType Directory -Force -Path $localEzur | Out-Null
Copy-Item -Path $keepalivePlantilla -Destination $keepalive -Force
if (-not (Test-Path $keepalive)) {
    throw "I could not write $keepalive."
}

$principal = New-ScheduledTaskPrincipal -UserId $usuario -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -Hidden

foreach ($t in $tareas) {
    $parametrosAccion = @{
        Execute          = $t.Ejecutable
        WorkingDirectory = $raiz
    }
    if ($t.Argumentos) {
        $parametrosAccion.Argument = $t.Argumentos
    }
    $accion = New-ScheduledTaskAction @parametrosAccion

    if ($t.CadaMinutos -gt 0) {
        $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
            -RepetitionInterval (New-TimeSpan -Minutes $t.CadaMinutos)
    } else {
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User $usuario
        if ($t.Retraso) {
            $trigger.Delay = $t.Retraso
        }
    }

    Register-ScheduledTask `
        -TaskName $t.Nombre `
        -Action $accion `
        -Trigger $trigger `
        -Principal $principal `
        -Settings $settings `
        -Description $t.Descripcion `
        -Force | Out-Null
}

# A successful Register-ScheduledTask call is not enough: read the task back
# and compare its action and trigger with this copy. A task that starts another
# file, or that was created but does not repeat, is worse than no task at all.
foreach ($t in $tareas) {
    $registrada = Get-ScheduledTask -TaskName $t.Nombre -ErrorAction Stop
    $accionRegistrada = @($registrada.Actions)[0]
    $comando = "$($accionRegistrada.Execute)".Trim()
    $argumentos = "$($accionRegistrada.Arguments)".Trim()
    if ($comando -ne $t.Ejecutable) {
        throw "task '$($t.Nombre)' points to '$comando' and not '$($t.Ejecutable)'; check the registration."
    }
    if ($t.Argumentos -and $argumentos -notlike "*$($t.Argumentos)*") {
        throw "task '$($t.Nombre)' does not pass '$($t.Argumentos)' (arguments: '$argumentos')."
    }

    if ($t.CadaMinutos -gt 0) {
        $intervalo = "PT$($t.CadaMinutos)M"
        $repite = @($registrada.Triggers | Where-Object {
            $_.Repetition -and "$($_.Repetition.Interval)" -eq $intervalo
        })
        if (-not $repite) {
            throw "task '$($t.Nombre)' was created without repetition $intervalo; check the registration."
        }
    } elseif ($t.Retraso) {
        $logon = @($registrada.Triggers)[0]
        if ("$($logon.Delay)" -ne $t.Retraso) {
            throw "task '$($t.Nombre)' does not preserve delay $($t.Retraso); check the registration."
        }
    }

    Write-Host "Task '$($t.Nombre)' created and verified: $comando $argumentos"
}

Write-Host ""
Write-Host "engine: $bat (30 s after login; runs without window)"
Write-Host "  watchdog:  $pythonw $watchdog (60 s after login)"
Write-Host "keepalive: $pythonw $watchdog (every 5 min; lock prevents duplicates)"
Write-Host "engine keepalive: $keepalive (every 5 min; starts installed ezur.exe --no-window when the engine is down or stalled)"
Write-Host "  logs:      data\run\start_paper.log, data\run\engine.log, data\watchdog.log"
Write-Host ""
foreach ($t in $tareas) {
    Get-ScheduledTask -TaskName $t.Nombre | Get-ScheduledTaskInfo |
        Select-Object TaskName, LastRunTime, NextRunTime, LastTaskResult
}
