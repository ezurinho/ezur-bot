param(
    [Parameter(Mandatory = $true)][string]$Exe,
    [string]$Arguments = "",
    [string]$WindowTitle = "",
    [string]$Out = "window-smoke.png",
    [int]$TimeoutSeconds = 90,
    [switch]$SelfTest,
    [string]$SelfTestArguments = "--self-test",
    [int]$SettleSeconds = 6,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public class SmokeWin {
    public delegate bool EnumProc(IntPtr hwnd, IntPtr lparam);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lparam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int count);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hwnd, StringBuilder text, int count);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr hwnd, int cmd);

    public static List<IntPtr> Windows() {
        var list = new List<IntPtr>();
        EnumWindows((hwnd, lparam) => { list.Add(hwnd); return true; }, IntPtr.Zero);
        return list;
    }
}
"@

function Stop-Tree([int]$ProcessId) {
    if ($ProcessId -le 0) { return }
    & taskkill.exe /T /F /PID $ProcessId 2>$null | Out-Null
}

function Get-WindowInfo {
    $items = @()
    foreach ($hwnd in [SmokeWin]::Windows()) {
        if (-not [SmokeWin]::IsWindowVisible($hwnd)) { continue }
        $rect = New-Object SmokeWin+RECT
        if (-not [SmokeWin]::GetWindowRect($hwnd, [ref]$rect)) { continue }
        $width = $rect.Right - $rect.Left
        $height = $rect.Bottom - $rect.Top
        if ($width -lt 120 -or $height -lt 80) { continue }
        $text = New-Object System.Text.StringBuilder 512
        [void][SmokeWin]::GetWindowText($hwnd, $text, $text.Capacity)
        $class = New-Object System.Text.StringBuilder 256
        [void][SmokeWin]::GetClassName($hwnd, $class, $class.Capacity)
        $owner = 0
        [void][SmokeWin]::GetWindowThreadProcessId($hwnd, [ref]$owner)
        $items += [pscustomobject]@{
            Hwnd = $hwnd
            Title = $text.ToString()
            Class = $class.ToString()
            ProcessId = [int]$owner
            Width = $width
            Height = $height
            Left = $rect.Left
            Top = $rect.Top
        }
    }
    return $items
}

if ($SelfTest) {
    Write-Output "self-test: $Exe $SelfTestArguments"
    $test = Start-Process -FilePath $Exe -ArgumentList $SelfTestArguments -Wait -PassThru -NoNewWindow -WindowStyle Hidden
    if ($test.ExitCode -ne 0) { throw "self-test failed with exit code $($test.ExitCode)" }
    Write-Output "self-test: pass"
}

$sidecar = Split-Path $Out -Parent
if ($sidecar -and -not (Test-Path $sidecar)) { New-Item -ItemType Directory -Force $sidecar | Out-Null }
$stdout = Join-Path $sidecar "window-smoke.out.txt"
$stderr = Join-Path $sidecar "window-smoke.err.txt"
$started = Start-Process -FilePath $Exe -ArgumentList $Arguments -PassThru `
    -RedirectStandardOutput $stdout -RedirectStandardError $stderr
Write-Output "started: pid $($started.Id)"

try {
    $window = $null
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $all = Get-WindowInfo
        if ($WindowTitle) {
            $window = $all | Where-Object { $_.Title -match $WindowTitle } | Select-Object -First 1
        } else {
            $window = $all | Where-Object { $_.ProcessId -eq $started.Id } | Select-Object -First 1
        }
        if ($window) { break }
        if ($started.HasExited) {
            $out = if (Test-Path $stdout) { (Get-Content $stdout -Raw) } else { "" }
            $err = if (Test-Path $stderr) { (Get-Content $stderr -Raw) } else { "" }
            throw "the process exited with code $($started.ExitCode) before it showed a window`n$out`n$err"
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $window) {
        throw "no window matched within $TimeoutSeconds seconds (title pattern: '$WindowTitle', pid $($started.Id))"
    }
    Write-Output "window: '$($window.Title)' class '$($window.Class)' $($window.Width)x$($window.Height)"

    Start-Sleep -Seconds $SettleSeconds
    [void][SmokeWin]::ShowWindowAsync($window.Hwnd, 9)
    [void][SmokeWin]::SetForegroundWindow($window.Hwnd)
    Start-Sleep -Milliseconds 800

    function Get-Stats($image) {
        $rect = New-Object System.Drawing.Rectangle 0, 0, $image.Width, $image.Height
        $data = $image.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly,
            [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $bytes = New-Object byte[] ($data.Stride * $data.Height)
        [System.Runtime.InteropServices.Marshal]::Copy($data.Scan0, $bytes, 0, $bytes.Length)
        $image.UnlockBits($data)
        $colors = New-Object 'System.Collections.Generic.Dictionary[int,int]'
        for ($y = 0; $y -lt $image.Height; $y += 4) {
            for ($x = 0; $x -lt $image.Width; $x += 4) {
                $at = $y * $data.Stride + $x * 4
                $rgb = ($bytes[$at] -shl 16) -bor ($bytes[$at + 1] -shl 8) -bor $bytes[$at + 2]
                if ($colors.ContainsKey($rgb)) { $colors[$rgb]++ } else { $colors[$rgb] = 1 }
            }
        }
        $samples = 0
        foreach ($count in $colors.Values) { $samples += $count }
        $top = ($colors.Values | Measure-Object -Maximum).Maximum
        $share = if ($samples -gt 0) { $top / $samples } else { 1.0 }
        return [pscustomobject]@{ Colours = $colors.Count; Share = $share }
    }

    $bitmap = New-Object System.Drawing.Bitmap($window.Width, $window.Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $hdc = $graphics.GetHdc()
    $printed = [SmokeWin]::PrintWindow($window.Hwnd, $hdc, 2)
    $graphics.ReleaseHdc($hdc)
    $graphics.Dispose()
    $printStats = Get-Stats $bitmap

    $screen = New-Object System.Drawing.Bitmap($window.Width, $window.Height)
    $screenGraphics = [System.Drawing.Graphics]::FromImage($screen)
    $screenGraphics.CopyFromScreen($window.Left, $window.Top, 0, 0,
        (New-Object System.Drawing.Size $window.Width, $window.Height))
    $screenGraphics.Dispose()
    $screenStats = Get-Stats $screen

    $bitmap.Save((Join-Path $PWD ($Out -replace '\.png$', '-print.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $screen.Save((Join-Path $PWD ($Out -replace '\.png$', '-screen.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    if ($printStats.Colours -ge 8 -and $printStats.Share -le 0.995) {
        $bitmap.Save((Join-Path $PWD $Out), [System.Drawing.Imaging.ImageFormat]::Png)
        $chosen = $printStats
        $method = "printwindow"
    } else {
        $screen.Save((Join-Path $PWD $Out), [System.Drawing.Imaging.ImageFormat]::Png)
        $chosen = $screenStats
        $method = "screen"
    }
    $bitmap.Dispose()
    $screen.Dispose()
    $colors = @{ Count = $chosen.Colours }
    $share = $chosen.Share

    $report = [pscustomobject]@{
        title = $window.Title
        class = $window.Class
        width = $window.Width
        height = $window.Height
        unique_colours = $colors.Count
        top_colour_share = [math]::Round($share, 4)
        capture = $method
        screenshot = $Out
    }
    $report | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $sidecar "window-smoke.json")
    Write-Output ($report | ConvertTo-Json -Compress)

    if ($colors.Count -lt 8) { throw "screenshot has only $($colors.Count) colours; the window did not draw" }
    if ($share -gt 0.995) { throw "one colour covers $([math]::Round($share * 100, 2))% of the screenshot" }
    Write-Output "window smoke: pass"
} finally {
    if (-not $KeepRunning) {
        if ($window -and $window.ProcessId) { Stop-Tree $window.ProcessId }
        Stop-Tree $started.Id
    }
}
