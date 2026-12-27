# Elevated cleanup for the MiVibe Remote POC_027A E2E session.
# Writes its result to a log file so a non-elevated caller can verify it.
param(
  [string] $LogPath = "D:\AI-Agent\MiVibeRemote\platforms\windows\.cleanup_log.txt"
)

$ErrorActionPreference = "Continue"
$lines = @()

$targets = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*MiVibeRemote*' -or $_.ExecutablePath -like '*MiVibeRemote*' }

$lines += "found=" + $targets.Count
foreach ($process in $targets) {
    $lines += "kill target pid=" + $process.ProcessId
    try {
        Stop-Process -Id $process.ProcessId -Force -ErrorAction Stop
        $lines += "  stopped pid=" + $process.ProcessId
    }
    catch {
        $lines += "  FAILED pid=" + $process.ProcessId + " " + $_.Exception.Message
    }
}

Start-Sleep -Seconds 2
$remaining = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*MiVibeRemote*' -or $_.ExecutablePath -like '*MiVibeRemote*' }
$lines += "remaining=" + $remaining.Count
$lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
