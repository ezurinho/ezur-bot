# Hidden keepalive for the shared paper engine.
#
# Task Scheduler runs it every 5 minutes (task ezur-paper-keepalive). It always
# starts the installed ezur.exe --no-window hidden; never a worktree checkout
# and never pythonw run.py. The engine counts as alive only when all three
# agree:
#   * the lock pid in terminal.lock.instance.json (or terminal.lock.owner) is
#     a live process,
#   * GET <url>/api/health answers 200 with status ok,
#   * health.json updated_at is fresh (not older than EZUR_KEEPALIVE_MAX_AGE_S,
#     default 300 s).
# A dead pid, a missing instance file, a dead health endpoint or a stalled
# health.json is a down engine. A stale lock (dead pid) is ignored: the lock is
# an OS lock, so a new process can take it. A live engine that stopped
# answering is stopped (ezur or python processes only) and ezur.exe is started
# again. A process younger than EZUR_KEEPALIVE_START_GRACE_S (default 90 s) is
# still starting and is left alone.
#
# scripts\tarea_programada.ps1 copies this file to %LOCALAPPDATA%\ezur\keepalive.ps1.
# Run it from the repo with -DryRun to see the decision without changing anything.
param([switch]$DryRun)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$profileDir = Join-Path $env:LOCALAPPDATA 'ezur\profiles\okx'
if ($env:EZUR_KEEPALIVE_PROFILE) { $profileDir = $env:EZUR_KEEPALIVE_PROFILE }
$exe = Join-Path $env:LOCALAPPDATA 'Programs\ezur\ezur.exe'
if ($env:EZUR_KEEPALIVE_EXE) { $exe = $env:EZUR_KEEPALIVE_EXE }
$maxAge = 300
if ($env:EZUR_KEEPALIVE_MAX_AGE_S -match '^\d+$') { $maxAge = [int]$env:EZUR_KEEPALIVE_MAX_AGE_S }
$grace = 90
if ($env:EZUR_KEEPALIVE_START_GRACE_S -match '^\d+$') { $grace = [int]$env:EZUR_KEEPALIVE_START_GRACE_S }

# One keepalive at a time: a named mutex stops two runs from starting two engines.
$mutex = $null
$got = $true
try {
    $mutex = New-Object System.Threading.Mutex($false, 'Global\ezur-paper-keepalive')
    $got = $mutex.WaitOne(0)
} catch {
    $got = $true
}
if (-not $got) {
    exit 0
}

try {
    $instance = Join-Path $profileDir 'terminal.lock.instance.json'
    $ownerFile = Join-Path $profileDir 'terminal.lock.owner'
    $healthFile = Join-Path $profileDir 'health.json'

    # The running server writes its pid and address beside the account lock.
    $instancePid = 0
    $url = ''
    if (Test-Path $instance) {
        $rec = $null
        try { $rec = Get-Content $instance -Raw | ConvertFrom-Json } catch { $rec = $null }
        if ($rec) {
            if ($rec.pid -match '^\d+$') { $instancePid = [int]$rec.pid }
            if ($rec.url) { $url = [string]$rec.url }
        }
    }
    $ownerPid = 0
    if (Test-Path $ownerFile) {
        $first = Get-Content $ownerFile -TotalCount 1
        if ($first -match '^\d+$') { $ownerPid = [int]$first }
    }

    # The lock pid: the instance file first, the owner file when it is missing.
    $lockPid = $instancePid
    if ($lockPid -le 0) { $lockPid = $ownerPid }
    $lockProc = $null
    if ($lockPid -gt 0) {
        $lockProc = Get-Process -Id $lockPid -ErrorAction SilentlyContinue
    }

    # The dashboard has to answer, not just have a listener on the port.
    $healthOk = $false
    if ($url) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri ($url.TrimEnd('/') + '/api/health') -TimeoutSec 5
            if ($r.StatusCode -eq 200) {
                $body = $null
                try { $body = $r.Content | ConvertFrom-Json } catch { $body = $null }
                if ($body -and $body.status -eq 'ok') { $healthOk = $true }
            }
        } catch {}
    }

    # health.json is written by the engine loop on every poll: an old stamp
    # means the loop is not running even when the HTTP server still answers.
    $ageS = $null
    if (Test-Path $healthFile) {
        try {
            $h = Get-Content $healthFile -Raw | ConvertFrom-Json
            if ($h.updated_at) {
                $stamp = [datetimeoffset]::Parse([string]$h.updated_at, [System.Globalization.CultureInfo]::InvariantCulture).UtcDateTime
                $ageS = [int][math]::Floor(([datetime]::UtcNow - $stamp).TotalSeconds)
            }
        } catch {}
    }
    $fresh = ($null -ne $ageS -and $ageS -le $maxAge)

    if ($lockProc -and $healthOk -and $fresh) {
        Write-Output "keepalive: engine alive (pid $lockPid, health ok, health.json ${ageS}s old)"
        exit 0
    }

    $problems = @()
    if (-not $lockProc) {
        if ($lockPid -gt 0) { $problems += "stale lock: pid $lockPid is not running" }
        else { $problems += 'no instance record' }
    }
    if (-not $healthOk) {
        if ($url) { $problems += "no health answer at $url" } else { $problems += 'no instance url' }
    }
    if (-not $fresh) {
        if ($null -ne $ageS) { $problems += "health.json is ${ageS}s old" } else { $problems += 'health.json missing or unreadable' }
    }
    $reason = $problems -join '; '

    # Only ezur or python processes are engine candidates: a pid reused by some
    # other program is a stale lock, not an engine to stop.
    $candidates = @()
    foreach ($cand in @($instancePid, $ownerPid)) {
        if ($cand -gt 0 -and ($candidates -notcontains $cand)) {
            $p = Get-Process -Id $cand -ErrorAction SilentlyContinue
            if ($p -and ([string]$p.ProcessName -match '^(ezur|python|pythonw)$')) { $candidates += $cand }
        }
    }

    # A process that just started is still binding and polling: leave it alone.
    $starting = @()
    foreach ($cand in $candidates) {
        $p = Get-Process -Id $cand -ErrorAction SilentlyContinue
        $startedS = -1
        try { $startedS = [int](([datetime]::Now - $p.StartTime).TotalSeconds) } catch { $startedS = -1 }
        if ($grace -gt 0 -and $startedS -ge 0 -and $startedS -lt $grace) {
            $starting += "pid $cand started ${startedS}s ago"
        }
    }
    if ($starting.Count -gt 0) {
        Write-Output "keepalive: engine is starting ($($starting -join ', '); $reason)"
        exit 0
    }

    $action = "start $exe --no-window"
    if ($candidates.Count -gt 0) {
        $action = "stop pid $($candidates -join ', ') and $action"
    }

    if ($DryRun) {
        Write-Output "keepalive: engine is down ($reason); would $action"
        exit 0
    }

    if (-not (Test-Path $exe)) {
        Write-Output "keepalive: engine is down ($reason); ezur.exe not found at $exe"
        exit 1
    }

    if ($candidates.Count -gt 0) {
        foreach ($cand in $candidates) {
            Stop-Process -Id $cand -Force -ErrorAction SilentlyContinue
        }
        # Wait for the old engine to exit before starting the new one: a dying
        # process still answers /api/health and the new exe would hand over to
        # it and exit, leaving no engine at all.
        $deadline = (Get-Date).AddSeconds(10)
        while ((Get-Date) -lt $deadline) {
            $aliveLeft = $false
            foreach ($cand in $candidates) {
                if (Get-Process -Id $cand -ErrorAction SilentlyContinue) { $aliveLeft = $true }
            }
            if (-not $aliveLeft) { break }
            Start-Sleep -Milliseconds 300
        }
        $aliveLeft = $false
        foreach ($cand in $candidates) {
            if (Get-Process -Id $cand -ErrorAction SilentlyContinue) { $aliveLeft = $true }
        }
        if ($aliveLeft) {
            Write-Output "keepalive: could not stop pid $($candidates -join ', '); not starting a second engine"
            exit 1
        }
        Write-Output "keepalive: stopped stalled pid $($candidates -join ', ')"
    }

    Start-Process -FilePath $exe -ArgumentList '--no-window' -WindowStyle Hidden
    Write-Output "keepalive: engine is down ($reason); started $exe --no-window"
    exit 0
} finally {
    if ($mutex) {
        try { if ($got) { $mutex.ReleaseMutex() } } catch {}
        try { $mutex.Dispose() } catch {}
    }
}
