[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$stateDir = Join-Path $root 'data\afk\night-agent'
New-Item -ItemType Directory -Force -Path $stateDir | Out-Null

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logPath = Join-Path $stateDir "run-$stamp.log"
$promptPath = Join-Path $root 'scripts\afk_night_agent_prompt.md'
$lockPath = Join-Path $stateDir 'runner.lock'
$failPath = Join-Path $stateDir 'consecutive-failures.txt'

function Write-RunLog {
    param([string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format o), $Message
    Add-Content -Path $logPath -Value $line -Encoding UTF8
}

$lock = $null
try {
    $cutoff = (Get-Date).Date.AddHours(8)
    if ((Get-Date) -ge $cutoff) {
        Write-RunLog 'Outside the night window; is not executed.'
        exit 0
    }

    if (-not (Test-Path $promptPath)) {
        Write-RunLog "Falta el prompt: $promptPath"
        exit 1
    }

    try {
        $lock = [System.IO.File]::Open(
            $lockPath,
            [System.IO.FileMode]::OpenOrCreate,
            [System.IO.FileAccess]::ReadWrite,
            [System.IO.FileShare]::None
        )
    }
    catch {
        Write-RunLog 'Another bullfight is still active; This window is skipped.'
        exit 0
    }

    $copilot = Join-Path $env:LOCALAPPDATA 'GitHub CLI\copilot\copilot.exe'
    if (-not (Test-Path $copilot)) {
        $copilot = (Get-Command copilot -ErrorAction SilentlyContinue).Source
    }
    if (-not $copilot -or -not (Test-Path $copilot)) {
        Write-RunLog 'GitHub Copilot CLI executable not found.'
        exit 1
    }

    $prompt = Get-Content -Path $promptPath -Raw
    if ([string]::IsNullOrWhiteSpace($prompt)) {
        Write-RunLog 'The prompt is empty; is aborted.'
        exit 1
    }

    Write-RunLog "Start of shift. Copilot: $copilot"
    if ($DryRun) {
        Write-RunLog 'Dry run correcto; no se invoca a Copilot.'
        exit 0
    }

    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & $copilot `
            -p $prompt `
            --allow-all `
            --no-ask-user `
            --silent `
            --no-auto-update `
            --log-dir $stateDir 2>&1 | ForEach-Object {
                Add-Content -Path $logPath -Value $_ -Encoding UTF8
                Write-Output $_
            }
        $exitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    $fails = 0
    if (Test-Path $failPath) {
        $rawFails = (Get-Content -Path $failPath -Raw).Trim()
        if ($rawFails -match '^\d+$') {
            $fails = [int]$rawFails
        }
    }

    if ($exitCode -eq 0) {
        Set-Content -Path $failPath -Value '0' -Encoding ASCII
    }
    else {
        $fails++
        Set-Content -Path $failPath -Value "$fails" -Encoding ASCII
        Write-RunLog "Copilot failed with code $exitCode; consecutive failures: $fails."
        if ($fails -ge 3) {
            try {
                Disable-ScheduledTask -TaskName 'ezur-night-agent' -ErrorAction Stop | Out-Null
                Write-RunLog 'Tres fallos consecutivos: tarea ezur-night-agent deshabilitada.'
            }
            catch {
                Write-RunLog "No se pudo deshabilitar la tarea: $($_.Exception.Message)"
            }
        }
    }

    $lastText = ($output | Select-Object -Last 160) -join "`n"
    if ([string]::IsNullOrWhiteSpace($lastText)) {
        $lastText = '(The agent did not leave a final message.)'
    }

    $summary = @"
# Turno nocturno — $stamp

- Código de salida: $exitCode
- Fallos consecutivos: $fails
- Log: $logPath
- Prompt: $promptPath

## Mensaje final del agente

$lastText
"@
    Set-Content -Path (Join-Path $stateDir 'latest.md') -Value $summary -Encoding UTF8
    Add-Content -Path (Join-Path $stateDir 'history.md') -Value $summary -Encoding UTF8

    Write-RunLog "End of shift with code $exitCode."
    exit $exitCode
}
catch {
    Write-RunLog "Unhandled error: $($_.Exception.Message)"
    exit 1
}
finally {
    if ($lock) {
        $lock.Dispose()
    }
}
