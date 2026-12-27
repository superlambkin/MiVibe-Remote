# Stop every MiVibe Remote process (POC_027A).
#
# The virtual environment launcher re-executes the base interpreter, so the
# real process carries neither the path nor the name.  The children of a
# matching process are stopped as well.
#
# Run without administrator rights: a process that was started elevated
# cannot be stopped from a normal shell.

param(
  [string] $LogPath = ""
)

$ErrorActionPreference = "Continue"
$lines = @()

$all = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
$roots = @(
    $all | Where-Object {
        $_.CommandLine -like '*MiVibeRemote*' -or $_.ExecutablePath -like '*MiVibeRemote*'
    }
)
$rootIds = @($roots | ForEach-Object { $_.ProcessId })
$children = @(
    $all | Where-Object { $rootIds -contains $_.ParentProcessId -and $rootIds -notcontains $_.ProcessId }
)
$targets = @($roots + $children)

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
$remaining = @(
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object {
            $_.CommandLine -like '*MiVibeRemote*' -or $_.ExecutablePath -like '*MiVibeRemote*'
        }
)
$lines += "remaining=" + $remaining.Count

$listener = Get-NetTCPConnection -LocalPort 47321 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $lines += "port 47321 is still taken by pid " + $listener.OwningProcess
    $lines += "run this script as administrator if that process was started elevated"
}
else {
    $lines += "port 47321 is free"
}

if ($LogPath) {
    $lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
}
else {
    $lines | ForEach-Object { Write-Output $_ }
}
